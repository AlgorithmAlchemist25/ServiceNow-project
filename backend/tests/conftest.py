"""Pytest fixtures providing an isolated SQLite database and TestClient."""

from __future__ import annotations

import os
import sys
from pathlib import Path

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

BACKEND_DIR = Path(__file__).resolve().parents[1]
if str(BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(BACKEND_DIR))

# Provide isolated test environment defaults before importing app modules
os.environ["DATABASE_URL"] = "sqlite://"
os.environ["JWT_SECRET_KEY"] = "test-only-secret-key-with-at-least-32-bytes-0123456789"
os.environ["JWT_ALGORITHM"] = "HS256"
os.environ["ACCESS_TOKEN_EXPIRE_MINUTES"] = "30"
os.environ["AUTH_SIGNUP_RATE_LIMIT"] = "3/minute"
os.environ["AUTH_LOGIN_RATE_LIMIT"] = "6/minute"
os.environ["AUTH_RATE_LIMIT_STORAGE_URI"] = "memory://"
os.environ["APP_ENV"] = "test"
os.environ["SUPABASE_URL"] = "https://test-project.supabase.co"
# Syntactically valid test-only JWT-shaped string (never a real credential)
os.environ["SUPABASE_SECRET_KEY"] = (
    "eyJhbGciOiJIUzI1NiIsInR5cCI6IkpXVCJ9."
    "eyJyb2xlIjoic2VydmljZV9yb2xlIn0."
    "test_signature_placeholder_only"
)

from app.database import Base, get_db  # noqa: E402
from app.main import app  # noqa: E402
from app.core.rate_limit import limiter  # noqa: E402
from app.models import ConcernCategory, Department, RoutingRule  # noqa: E402
from app.seed_data import CATEGORY_DATA  # noqa: E402


@pytest.fixture()
def db_session():
    """Create a fresh in-memory SQLite schema and seeded categories/departments per test."""
    engine = create_engine(
        "sqlite://",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
    )
    TestingSessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)
    Base.metadata.create_all(bind=engine)

    session = TestingSessionLocal()
    for item in CATEGORY_DATA:
        dept = session.query(Department).filter(Department.name == item["department"]).first()
        if not dept:
            dept = Department(name=item["department"], is_active=True)
            session.add(dept)
            session.flush()
        cat = ConcernCategory(
            code=item["code"],
            label=item["label"],
            description=item["description"],
            is_active=True,
        )
        session.add(cat)
        session.flush()
        rule = RoutingRule(
            category_id=cat.id,
            department_id=dept.id,
            priority_policy="HUMAN_REVIEW" if item["code"] == "WELLBEING_SUPPORT" else "NORMAL",
            is_active=True,
        )
        session.add(rule)
    session.commit()

    try:
        yield session
    finally:
        session.close()
        Base.metadata.drop_all(bind=engine)
        engine.dispose()


@pytest.fixture()
def client(db_session):
    """FastAPI TestClient wired to the isolated test DB session."""

    def _override_get_db():
        try:
            yield db_session
        finally:
            pass

    app.dependency_overrides[get_db] = _override_get_db
    limiter.reset()
    try:
        with TestClient(app) as c:
            yield c
    finally:
        app.dependency_overrides.clear()
        limiter.reset()
