"""Alembic migrations must run from scratch on an empty database."""

from pathlib import Path

import pytest
from alembic import command
from alembic.config import Config
from sqlalchemy import inspect

from app.db.session import create_db_engine

BACKEND_ROOT = Path(__file__).resolve().parent.parent

EXPECTED_TABLES = {
    "area",
    "cafe",
    "program",
    "session",
    "watch_rule",
    "watch_target",
    "availability_state",
    "availability_episode",
    "notification_event",
    "source_health",
}


@pytest.fixture
def alembic_config(db_url: str) -> Config:
    config = Config(str(BACKEND_ROOT / "alembic.ini"))
    config.set_main_option("script_location", str(BACKEND_ROOT / "migrations"))
    config.set_main_option("sqlalchemy.url", db_url)
    return config


def test_upgrade_head_creates_every_table_on_an_empty_db(
    alembic_config: Config, db_path: Path, db_url: str
) -> None:
    assert not db_path.exists()

    command.upgrade(alembic_config, "head")

    engine = create_db_engine(db_url)
    try:
        tables = set(inspect(engine).get_table_names())
    finally:
        engine.dispose()

    assert EXPECTED_TABLES.issubset(tables)
    assert "alembic_version" in tables


def test_migrated_schema_accepts_a_full_watch(alembic_config: Config, db_url: str) -> None:
    """The migrated schema — not just create_all — supports the real object graph."""
    from datetime import date, time

    from sqlalchemy.orm import sessionmaker

    from app.models import Area, AreaCode, Cafe, Program, Session, WatchRule, WatchTarget

    command.upgrade(alembic_config, "head")

    engine = create_db_engine(db_url)
    db = sessionmaker(bind=engine, expire_on_commit=False)()
    try:
        area = Area(code=AreaCode.HONGDAE, name="홍대")
        cafe = Cafe(area=area, name="테스트 방탈출 홍대점", adapter_key="test-hongdae")
        program = Program(cafe=cafe, name="테스트 테마 B")
        sessions = [
            Session(program=program, session_date=date(2026, 9, 5), start_time=time(19, 0)),
            Session(program=program, session_date=date(2026, 9, 6), start_time=time(19, 0)),
        ]
        rule = WatchRule(cafe=cafe, program=program)
        rule.targets = [WatchTarget(session=item) for item in sessions]
        db.add_all([area, cafe, program, *sessions, rule])
        db.commit()

        assert db.get(WatchRule, rule.id).watched_dates == [date(2026, 9, 5), date(2026, 9, 6)]
    finally:
        db.close()
        engine.dispose()


def test_downgrade_removes_every_table(alembic_config: Config, db_url: str) -> None:
    command.upgrade(alembic_config, "head")
    command.downgrade(alembic_config, "base")

    engine = create_db_engine(db_url)
    try:
        tables = set(inspect(engine).get_table_names())
    finally:
        engine.dispose()

    assert EXPECTED_TABLES.isdisjoint(tables)
