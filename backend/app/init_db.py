"""Explicit database initializer that follows the Alembic migration graph."""

from pathlib import Path

from alembic import command
from alembic.config import Config

from app.database import DATABASE_URL

BACKEND_DIR = Path(__file__).resolve().parents[1]


def create_tables() -> None:
    """Apply reviewed Alembic upgrades; application startup never calls this."""
    config = Config(str(BACKEND_DIR / "alembic.ini"))
    config.set_main_option("sqlalchemy.url", DATABASE_URL.replace("%", "%%"))
    print("Applying UniGuide Alembic migrations...")
    command.upgrade(config, "head")
    print("UniGuide database is at the current Alembic head.")


if __name__ == "__main__":
    create_tables()
