"""
Database engine/session setup for the flag service.
Reads connection info from environment variables so it works both
locally (docker-compose) and in CI.
"""
import os
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker, declarative_base

DATABASE_URL = os.getenv(
    "DATABASE_URL",
    "postgresql+psycopg2://flags:flags@localhost:5432/flags",
)

engine = create_engine(DATABASE_URL, pool_pre_ping=True)
SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)
Base = declarative_base()


def get_db():
    """FastAPI dependency: yields a DB session and guarantees close()."""
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()
