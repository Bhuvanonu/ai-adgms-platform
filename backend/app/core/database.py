"""SQLAlchemy database engine, session factory, and declarative base."""

from typing import Generator

from sqlalchemy import create_engine, text
from sqlalchemy.orm import DeclarativeBase, Session, sessionmaker

from app.core.config import settings


class Base(DeclarativeBase):
    """Declarative base for all SQLAlchemy ORM models."""


def _build_engine():
    db_url = settings.sqlalchemy_database_uri
    connect_args = {}
    engine_kwargs = {
        "pool_pre_ping": True,
        "echo": settings.DEBUG and settings.ENVIRONMENT == "development",
    }
    if db_url.startswith("sqlite"):
        connect_args["check_same_thread"] = False
    else:
        engine_kwargs["pool_size"] = 10
        engine_kwargs["max_overflow"] = 20

    return create_engine(db_url, connect_args=connect_args, **engine_kwargs)


engine = _build_engine()

SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)


def get_db() -> Generator[Session, None, None]:
    """FastAPI dependency yielding a scoped database session."""
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()


def check_database_connection() -> bool:
    """Verify PostgreSQL/database connectivity."""
    with engine.connect() as conn:
        conn.execute(text("SELECT 1"))
    return True
