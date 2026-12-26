from functools import lru_cache

from sqlalchemy import MetaData, create_engine
from sqlalchemy.engine import make_url
from sqlalchemy.orm import DeclarativeBase, sessionmaker

from app.core.config import get_settings


class Base(DeclarativeBase):
    metadata = MetaData(schema="saferoute")


def get_database_url():
    settings = get_settings()

    if not settings.database_url:
        raise RuntimeError("Database URL is not configured.")

    value = settings.database_url.get_secret_value()

    if not value.strip():
        raise RuntimeError("Database URL is empty.")

    url = make_url(value)

    if url.drivername != "postgresql+psycopg":
        raise RuntimeError(
            "PostgreSQL with Psycopg 3 is required."
        )

    return url


@lru_cache(maxsize=1)
def get_engine():
    return create_engine(
        get_database_url(),
        pool_pre_ping=True,
        pool_size=5,
        max_overflow=5,
        pool_timeout=10,
        pool_recycle=1800,
        connect_args={"connect_timeout": 5},
        hide_parameters=True,
        echo=False
    )


@lru_cache(maxsize=1)
def get_session_factory():
    return sessionmaker(
        bind=get_engine(),
        autoflush=False,
        expire_on_commit=False
    )


def get_db():
    session = get_session_factory()()

    try:
        yield session
    finally:
        session.close()
