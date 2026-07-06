from __future__ import annotations

from collections.abc import Generator

from sqlalchemy import create_engine
from sqlalchemy.orm import DeclarativeBase, Session, sessionmaker

from app.config import get_settings


class Base(DeclarativeBase):
    pass


def get_engine():
    return create_engine(get_settings().database_url, pool_pre_ping=True)


SessionLocal = sessionmaker(autocommit=False, autoflush=False)


def configure_session() -> None:
    SessionLocal.configure(bind=get_engine())


def get_session() -> Generator[Session, None, None]:
    if SessionLocal.kw.get("bind") is None:
        configure_session()
    session = SessionLocal()
    try:
        yield session
    finally:
        session.close()
