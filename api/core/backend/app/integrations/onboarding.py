from fastapi import APIRouter, Depends, HTTPException, UploadFile, File, Form
from app.auth import get_current_user, engine
from app.models import User
from sqlalchemy import text, inspect
from sqlalchemy.exc import DBAPIError, IntegrityError
from sqlmodel import Session
from pydantic import BaseModel
from pathlib import Path
import json
import re
from typing import Dict, List
from app.config_utils import get_gemini_api_key
from .column_matching import TABLES, Field, suggest_mappings
from .file_loading import convert_rows, read_csv

router = APIRouter()

# The table definitions sit beside this file so that they are deployed with it.
DDL_DIR = Path(__file__).parent / "ednex_base"
HIDDEN_COLUMNS = {"created_at", "metadata", "ai_insight", "institution_id"}
SAMPLE_ROWS = 50
ROWS_PER_INSERT = 500

class OnboardRequest(BaseModel):
    institution_name: str

@router.get("/institutions")
def list_institutions(current_user: User = Depends(get_current_user)):
    if not current_user.is_admin:
        raise HTTPException(status_code=403, detail="Admin restricted")
    
    try:
        with engine.connect() as conn:
            # Look for all custom schemas following EdNex naming convention
            result = conn.execute(text("SELECT schema_name FROM information_schema.schemata WHERE schema_name LIKE '%_ednex'"))
            schemas = [row[0] for row in result]
            return {"schemas": schemas}
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))

@router.post("/onboard")
def onboard_institution(
    request: OnboardRequest,
    current_user: User = Depends(get_current_user)
):
    institution_name = request.institution_name.strip()
    if not current_user.is_admin:
        raise HTTPException(status_code=403, detail="Admin restricted")

    safe_name = re.sub(r'[^a-z0-9]+', '_', institution_name.lower()).strip('_')[:57]
    if not safe_name:
        raise HTTPException(status_code=400, detail="Enter a name with letters or numbers.")
    schema_name = f"{safe_name}_ednex"

    try:
        # One transaction: a failure part way leaves nothing behind.
        with engine.begin() as conn:
            conn.execute(text(f'CREATE SCHEMA IF NOT EXISTS "{schema_name}"'))
            # LOCAL, so the pooled connection does not keep this path for other requests.
            conn.execute(text(f'SET LOCAL search_path TO "{schema_name}", public'))
            for ddl_file in sorted(DDL_DIR.glob("*.sql")):
                conn.exec_driver_sql(ddl_file.read_text(encoding="utf-8"))
        return {
            "status": "success",
            "message": f"Institution {institution_name} onboarded.",
            "schema_name": schema_name
        }
    except Exception as e:
        import traceback
        traceback.print_exc()
        raise HTTPException(status_code=500, detail=str(e))


def check_target(schema_name: str, table_name: str):
    """Only institution schemas and the tables Aura knows may be read or written."""
    if not re.fullmatch(r"[a-z0-9_]{1,57}_ednex", schema_name):
        raise HTTPException(status_code=400, detail="Unknown institution.")
    if table_name not in TABLES:
        raise HTTPException(status_code=400, detail="Unknown data type.")


def table_columns(schema_name: str, table_name: str) -> List[str]:
    try:
        return [c["name"] for c in inspect(engine).get_columns(table_name, schema=schema_name)]
    except Exception as e:
        print(f"Could not read columns of {schema_name}.{table_name}: {e}")
        raise HTTPException(status_code=400, detail="This institution's tables were not found. Create the institution first.")


def fields_for(table_name: str, existing: List[str]) -> List[Field]:
    """Aura's fields for the table, plus any columns the college added earlier."""
    known = [f for f in TABLES[table_name] if f.name in existing]
    names = {f.name for f in known} | HIDDEN_COLUMNS
    return known + [Field(c, c, "column added by the college") for c in existing if c not in names]


def read_upload(csv_file: UploadFile):
    import csv
    try:
        columns, rows = read_csv(csv_file.file.read())
    except csv.Error as e:
        raise HTTPException(status_code=400, detail=f"Could not read this CSV file: {e}")
    if not columns or not rows:
        raise HTTPException(status_code=400, detail="This file has no data rows.")
    return columns, rows


@router.post("/map-columns")
def map_columns(
    schema_name: str = Form(...),
    table_name: str = Form(...),
    csv_file: UploadFile = File(...),
    current_user: User = Depends(get_current_user)
):
    """Suggest which Aura field each column of the file belongs to."""
    if not current_user.is_admin:
        raise HTTPException(status_code=403, detail="Admin restricted")
    check_target(schema_name, table_name)
    columns, rows = read_upload(csv_file)
    fields = fields_for(table_name, table_columns(schema_name, table_name))

    with Session(engine) as session:
        api_key = get_gemini_api_key(session)
    result = suggest_mappings(table_name, fields, columns, [r for _, r in rows[:SAMPLE_ROWS]], api_key)
    return {
        "status": "suggested",
        "targets": [{"name": f.name, "label": f.label, "required": f.required} for f in fields],
        **result,
    }


def explain_database_error(e: DBAPIError) -> str:
    code = getattr(e.orig, "pgcode", None)
    if code == "23503":
        return ("Some rows refer to a person, program, course or section that is not loaded yet. "
                "Load the earlier data types in the list first, then this file.")
    if code == "23505":
        return "Some of these records, or their email addresses, are already loaded or appear twice in the file."
    print(f"Import failed: {code} {type(e.orig).__name__}")
    return f"The database did not accept this file (code {code})."


@router.post("/ingest")
def ingest_data(
    schema_name: str = Form(...),
    table_name: str = Form(...),
    mappings_json: str = Form(...), # { csv_col: target_col }
    create_columns_json: str = Form("[]"),
    csv_file: UploadFile = File(...),
    current_user: User = Depends(get_current_user)
):
    """Load the file using the matches the admin confirmed. Loads every row or none."""
    if not current_user.is_admin:
        raise HTTPException(status_code=403, detail="Admin restricted")
    check_target(schema_name, table_name)
    try:
        mappings = {k: v for k, v in json.loads(mappings_json).items() if v}
        create_columns = set(json.loads(create_columns_json))
    except (ValueError, AttributeError, TypeError):
        raise HTTPException(status_code=400, detail="The column matches could not be read.")
    columns, rows = read_upload(csv_file)
    existing = table_columns(schema_name, table_name)
    fields = {f.name: f for f in fields_for(table_name, existing)}

    # 1. Work out the target of every matched column
    mapping: Dict[str, Field] = {}
    new_columns = []
    for source, target in mappings.items():
        if source not in columns:
            raise HTTPException(status_code=400, detail=f"The file has no column named {source}.")
        if source in create_columns:
            name = re.sub(r"[^a-z0-9]+", "_", source.lower()).strip("_")[:60]
            if not name or name in HIDDEN_COLUMNS or name in {f.name for f in TABLES[table_name]}:
                raise HTTPException(status_code=400, detail=f"A new column cannot be named {source}.")
            mapping[source] = Field(name, source, "column added by the college")
            if name not in existing:
                new_columns.append(name)
        elif target in fields:
            mapping[source] = fields[target]
        else:
            raise HTTPException(status_code=400, detail=f"{target} is not a field of this data type.")

    if not mapping:
        raise HTTPException(status_code=400, detail="No columns are matched.")
    used = [f.name for f in mapping.values()]
    if len(used) != len(set(used)):
        raise HTTPException(status_code=400, detail="Two columns are matched to the same field.")
    missing = [f.label for f in fields.values() if f.required and f.name not in used]
    if missing:
        raise HTTPException(status_code=400, detail=f"Match a column to: {', '.join(missing)}.")

    # 2. Convert the values
    records, problems = convert_rows(rows, mapping, schema_name, key=TABLES[table_name][0].name)
    if problems:
        shown = ". ".join(problems[:5])
        more = f". And {len(problems) - 5} more" if len(problems) > 5 else ""
        raise HTTPException(status_code=400, detail=f"Nothing was loaded. {shown}{more}.")

    # 3. Write everything in one transaction
    targets = used + (["metadata"] if "metadata" in existing else [])
    column_sql = ", ".join(f'"{c}"' for c in targets)
    try:
        with engine.begin() as conn:
            for name in new_columns:
                conn.execute(text(f'ALTER TABLE "{schema_name}"."{table_name}" ADD COLUMN IF NOT EXISTS "{name}" VARCHAR'))
            for start in range(0, len(records), ROWS_PER_INSERT):
                chunk = records[start:start + ROWS_PER_INSERT]
                values_sql = ", ".join(
                    "(" + ", ".join(f":v{r}_{c}" for c in range(len(targets))) + ")" for r in range(len(chunk))
                )
                params = {f"v{r}_{c}": record[name] for r, record in enumerate(chunk) for c, name in enumerate(targets)}
                conn.execute(text(f'INSERT INTO "{schema_name}"."{table_name}" ({column_sql}) VALUES {values_sql}'), params)
    except IntegrityError as e:
        raise HTTPException(status_code=400, detail=f"Nothing was loaded. {explain_database_error(e)}")
    except DBAPIError as e:
        raise HTTPException(status_code=500, detail=f"Nothing was loaded. {explain_database_error(e)}")

    return {
        "status": "success",
        "rows_ingested": len(records),
        "sample_data": [{k: v for k, v in r.items() if k != "metadata"} for r in records[:3]],
    }
