from sqlalchemy import create_engine
import pandas as pd
import os

url=os.environ["DATABASE_URL"]
engine = create_engine(url)
print(pd.read_sql('select email, is_admin, is_faculty, full_name, is_dean, password_hash from "user"', engine))
