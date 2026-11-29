import os

from dotenv import load_dotenv
from sqlalchemy import create_engine, text

from config import _normalize_database_url

load_dotenv()

raw_url = os.getenv("DATABASE_URL")
if not raw_url:
    raise ValueError("DATABASE_URL is missing from .env")
if "[YOUR-DATABASE-PASSWORD]" in raw_url:
    raise ValueError(
        "Replace [YOUR-DATABASE-PASSWORD] in backend/.env with your actual Supabase database password."
    )

database_url = _normalize_database_url(raw_url)
connect_args = {"prepare_threshold": None} if database_url.startswith("postgresql") else {}
engine = create_engine(database_url, connect_args=connect_args)

try:
    with engine.connect() as connection:
        result = connection.execute(text("SELECT version()"))
        print("Connected to Supabase successfully!")
        print(result.scalar())
except Exception as error:
    print("Database connection failed:")
    print(error)
finally:
    engine.dispose()
