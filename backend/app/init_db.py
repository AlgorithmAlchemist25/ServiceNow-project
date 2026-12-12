
from app.database import Base, engine

# Import models so SQLAlchemy registers their tables.
from app.models import User, Department, StaffProfile


def create_tables():
    print("Creating UniGuide database tables...")

    Base.metadata.create_all(bind=engine)

    print("Database tables created successfully!")


if __name__ == "__main__":
    create_tables()
