"""Shared test fixtures.

Each test gets its own on-disk SQLite file rather than an in-memory database, so a
"service restart" can be simulated by disposing the engine and opening a new one
against the same file.
"""

from collections.abc import Iterator
from datetime import date, time
from pathlib import Path

import pytest
from sqlalchemy import Engine
from sqlalchemy.orm import Session as SASession
from sqlalchemy.orm import sessionmaker

from app.db.session import create_db_engine
from app.models import Area, AreaCode, Base, Cafe, Program, Session


@pytest.fixture
def db_path(tmp_path: Path) -> Path:
    return tmp_path / "escapewatch_test.db"


@pytest.fixture
def db_url(db_path: Path) -> str:
    return f"sqlite:///{db_path}"


@pytest.fixture
def engine(db_url: str) -> Iterator[Engine]:
    test_engine = create_db_engine(db_url)
    Base.metadata.create_all(test_engine)
    yield test_engine
    test_engine.dispose()


@pytest.fixture
def db(engine: Engine) -> Iterator[SASession]:
    factory = sessionmaker(bind=engine, autoflush=False, expire_on_commit=False)
    db_session = factory()
    yield db_session
    db_session.close()


@pytest.fixture
def catalog(db: SASession) -> dict[str, object]:
    """A minimal Area -> Cafe -> Program -> Session tree covering two dates."""
    area = Area(code=AreaCode.GANGNAM, name="강남")
    cafe = Cafe(area=area, name="테스트 방탈출 강남점", adapter_key="test-gangnam")
    program = Program(cafe=cafe, name="테스트 테마 A")
    sessions = [
        Session(program=program, session_date=date(2026, 9, 1), start_time=time(14, 0)),
        Session(program=program, session_date=date(2026, 9, 1), start_time=time(16, 0)),
        Session(program=program, session_date=date(2026, 9, 2), start_time=time(14, 0)),
    ]
    db.add_all([area, cafe, program, *sessions])
    db.commit()
    return {"area": area, "cafe": cafe, "program": program, "sessions": sessions}
