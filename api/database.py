"""SQLite + SQLAlchemy; tables created on startup. Default: sqlite:///consultation.db"""

import os

from sqlalchemy import create_engine
from sqlalchemy.orm import DeclarativeBase, sessionmaker

DEFAULT_DATABASE_URL = "sqlite:///consultation.db"

_engine = None
_session_factory = None


class Base(DeclarativeBase):
    pass


def init_db() -> None:
    global _engine, _session_factory
    if _engine is not None:
        return

    url = os.getenv("DATABASE_URL", DEFAULT_DATABASE_URL)
    if not url.startswith("sqlite"):
        raise RuntimeError("Only DATABASE_URL starting with sqlite:/// is supported.")

    _engine = create_engine(
        url,
        pool_pre_ping=True,
        connect_args={"check_same_thread": False},
    )
    _session_factory = sessionmaker(autocommit=False, autoflush=False, bind=_engine)

    import api.models  # noqa: F401

    Base.metadata.create_all(bind=_engine)


def SessionLocal():
    init_db()
    assert _session_factory is not None
    return _session_factory()
