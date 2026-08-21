"""Entity CRUD tests for the Area -> Cafe -> Program -> Session catalog."""

from datetime import date, time

import pytest
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session as SASession

from app.models import Area, AreaCode, Cafe, Program, Session


def test_create_and_read_area(db: SASession) -> None:
    db.add(Area(code=AreaCode.HONGDAE, name="홍대"))
    db.commit()

    stored = db.scalar(select(Area).where(Area.code == AreaCode.HONGDAE))
    assert stored is not None
    assert stored.name == "홍대"
    assert stored.code is AreaCode.HONGDAE


def test_update_and_delete_area(db: SASession) -> None:
    area = Area(code=AreaCode.GANGNAM, name="강남")
    db.add(area)
    db.commit()

    area.name = "강남구"
    db.commit()
    assert db.get(Area, area.id).name == "강남구"

    db.delete(area)
    db.commit()
    assert db.get(Area, area.id) is None


def test_area_code_is_unique(db: SASession) -> None:
    db.add(Area(code=AreaCode.GANGNAM, name="강남"))
    db.commit()

    db.add(Area(code=AreaCode.GANGNAM, name="강남 중복"))
    with pytest.raises(IntegrityError):
        db.commit()
    db.rollback()


def test_full_hierarchy_is_navigable(catalog: dict, db: SASession) -> None:
    session: Session = catalog["sessions"][0]

    assert session.program.name == "테스트 테마 A"
    assert session.program.cafe.name == "테스트 방탈출 강남점"
    assert session.program.cafe.area.code is AreaCode.GANGNAM


def test_program_holds_multiple_sessions_across_dates(catalog: dict) -> None:
    program: Program = catalog["program"]

    dates = sorted({item.session_date for item in program.sessions})
    assert dates == [date(2026, 9, 1), date(2026, 9, 2)]
    assert len(program.sessions) == 3


def test_session_is_unique_per_program_date_and_time(catalog: dict, db: SASession) -> None:
    program: Program = catalog["program"]

    db.add(Session(program=program, session_date=date(2026, 9, 1), start_time=time(14, 0)))
    with pytest.raises(IntegrityError):
        db.commit()
    db.rollback()


def test_deleting_cafe_cascades_to_programs_and_sessions(catalog: dict, db: SASession) -> None:
    cafe: Cafe = catalog["cafe"]

    db.delete(cafe)
    db.commit()

    assert db.scalars(select(Program)).all() == []
    assert db.scalars(select(Session)).all() == []
