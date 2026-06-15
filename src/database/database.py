"""Database engine, session factory, and initialisation helpers."""

from __future__ import annotations

from pathlib import Path
from typing import Generator

from sqlalchemy import create_engine
from sqlalchemy.orm import Session, sessionmaker

from src.database.models import Base
from src.runtime import get_settings

_DATABASE_URL: str | None = None
_engine = None
SessionLocal: sessionmaker[Session] | None = None  # type: ignore[type-arg]


def _get_database_url() -> str:
    global _DATABASE_URL
    if _DATABASE_URL is not None:
        return _DATABASE_URL
    _DATABASE_URL = get_settings().database_url
    return _DATABASE_URL


def _get_engine():
    global _engine
    if _engine is not None:
        return _engine
    url = _get_database_url()
    # Ensure the parent directory exists.
    if url.startswith("sqlite:///"):
        db_file = Path(url.replace("sqlite:///", ""))
        db_file.parent.mkdir(parents=True, exist_ok=True)
    _engine = create_engine(url, connect_args={"check_same_thread": False}, echo=False)
    return _engine


def _get_session_factory() -> sessionmaker[Session]:
    global SessionLocal
    if SessionLocal is not None:
        return SessionLocal
    engine = _get_engine()
    SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)
    return SessionLocal


def init_db() -> None:
    """Create all tables (idempotent)."""
    engine = _get_engine()
    Base.metadata.create_all(bind=engine)


def run_migrations(database_url: str | None = None) -> None:
    """Upgrade the configured database to the latest recorded schema."""
    from alembic import command
    from alembic.config import Config

    project_root = Path(__file__).resolve().parents[2]
    config = Config(str(project_root / "alembic.ini"))
    config.set_main_option("script_location", str(project_root / "migrations"))
    config.set_main_option("sqlalchemy.url", database_url or _get_database_url())
    command.upgrade(config, "head")


def get_db() -> Generator[Session, None, None]:
    """FastAPI dependency that yields a database session."""
    factory = _get_session_factory()
    db = factory()
    try:
        yield db
    finally:
        db.close()


def reset_for_testing(database_url: str = "sqlite:///:memory:") -> None:
    """Reset engine/session for unit tests (in-memory DB)."""
    global _DATABASE_URL, _engine, SessionLocal
    _DATABASE_URL = database_url
    _engine = None
    SessionLocal = None
    init_db()


__all__ = ["get_db", "init_db", "run_migrations", "SessionLocal", "reset_for_testing"]
