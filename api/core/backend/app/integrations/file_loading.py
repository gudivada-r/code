"""Read a college's CSV file and turn its text into values Aura's tables accept."""
import csv
import io
import json
import re
import uuid
from datetime import datetime
from typing import Dict, List, Tuple

from .column_matching import Field

BLANKS = {"", "na", "n/a", "nan", "null", "none", "-"}
CHOICE_WORDS = {
    "s": "student", "stu": "student", "instructor": "faculty", "teacher": "faculty",
    "enrolled": "active", "registered": "active", "in progress": "active",
    "w": "withdrawn", "withdrew": "withdrawn", "complete": "completed",
}
DATE_FORMATS = ("%Y-%m-%d", "%m/%d/%Y", "%m/%d/%y", "%Y%m%d", "%d-%b-%Y", "%d-%b-%y")


def read_csv(raw: bytes) -> Tuple[List[str], List[Tuple[int, dict]]]:
    """Return the column names and (line number, row) pairs. Blank rows are skipped."""
    try:
        content = raw.decode("utf-8-sig")
    except UnicodeDecodeError:
        content = raw.decode("windows-1252", errors="replace")
    header_line = content.split("\n", 1)[0]
    delimiter = max(",;\t|", key=header_line.count)
    reader = csv.reader(io.StringIO(content, newline=""), delimiter=delimiter)

    columns = []
    for i, name in enumerate(next(reader, []), start=1):
        base = name.strip() or f"Column {i}"
        unique, n = base, 2
        while unique in columns:
            unique, n = f"{base} ({n})", n + 1
        columns.append(unique)

    rows = []
    for cells in reader:
        if any(c.strip() for c in cells):
            cells = cells + [""] * (len(columns) - len(cells))
            rows.append((reader.line_num, dict(zip(columns, cells))))
    return columns, rows


def stable_id(schema: str, kind: str, value: str) -> str:
    """Aura's ID for a college's ID. The same college ID gives the same result in every file."""
    try:
        return str(uuid.UUID(value))
    except ValueError:
        return str(uuid.uuid5(uuid.NAMESPACE_URL, f"aura:{schema}:{kind}:{value.lower()}"))


def convert(field: Field, value: str, schema: str):
    """Convert one value. Raises ValueError with a plain reason if it does not fit."""
    value = value.strip()
    if value.lower() in BLANKS:
        return None
    if field.kind.startswith("id:"):
        return stable_id(schema, field.kind[3:], value)
    if field.kind == "number":
        text = re.sub(r"[$,\s]", "", value)
        if text.startswith("(") and text.endswith(")"):  # accounting style negative
            text = "-" + text[1:-1]
        if not re.fullmatch(r"[+-]?(\d+\.?\d*|\.\d+)", text):
            raise ValueError("is not a number")
        if field.limit and abs(round(float(text), 2)) >= field.limit:
            raise ValueError("is too large")
        return text
    if field.kind == "date":
        for fmt in DATE_FORMATS:
            try:
                return datetime.strptime(value, fmt).date().isoformat()
            except ValueError:
                pass
        try:
            return datetime.fromisoformat(value).isoformat()
        except ValueError:
            raise ValueError("is not a date such as 2027-05-15 or 05/15/2027") from None
    if field.kind == "choice":
        word = CHOICE_WORDS.get(value.lower(), value.lower())
        if word not in field.choices:
            raise ValueError(f"is not one of: {', '.join(field.choices)}")
        return word
    return value


def convert_rows(rows, mapping: Dict[str, Field], schema: str, key: str) -> Tuple[List[dict], List[str]]:
    """Convert every row. Returns the records and a plain list of problems."""
    records, problems, seen = [], [], {}
    for line, row in rows:
        record, originals = {}, {}
        for source, field in mapping.items():
            try:
                record[field.name] = convert(field, row[source], schema)
            except ValueError as e:
                problems.append(f"Line {line}: {source} {e}")
                continue
            if record[field.name] is None and field.required:
                problems.append(f"Line {line}: {source} is empty, and {field.label} is required")
            elif field.kind.startswith("id:") and record[field.name]:
                originals[field.name] = row[source].strip()
        if record.get(key):
            if record[key] in seen:
                problems.append(f"Line {line}: repeats the ID on line {seen[record[key]]}")
            else:
                seen[record[key]] = line
        record["metadata"] = json.dumps({"source_ids": originals}) if originals else None
        records.append(record)
    return records, problems
