
import os
from pathlib import Path

from dotenv import load_dotenv
from sqlalchemy import create_engine
from sqlalchemy.orm import declarative_base, sessionmaker

# Locate backend/.env regardless of the terminal's working directory.
BACKEND_DIR = Path(__file__).resolve().parents[1]
load_dotenv(BACKEND_DIR / ".env")

DATABASE_URL = os.getenv("DATABASE_URL")

if not DATABASE_URL:
    raise RuntimeError("DATABASE_URL is missing from backend/.env")

# Connect to Supabase PostgreSQL using the psycopg driver.
engine = create_engine(
    DATABASE_URL,
    pool_pre_ping=True,
)

# Create database sessions for API requests.
SessionLocal = sessionmaker(
    autocommit=False,
    autoflush=False,
    bind=engine,
)

# Base class for our database models.
Base = declarative_base()


# FastAPI dependency: provides a database session per request.
def get_db():
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()
