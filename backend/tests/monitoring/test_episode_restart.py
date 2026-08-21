"""A restart must not look like a cancellation (REQUIREMENTS.md 8).

The service is restarted for real here: the engine is disposed and a new one is
opened against the same SQLite file, so the state machine starts with nothing in
memory and has to recover everything from disk.
"""

from datetime import timedelta

from sqlalchemy import Engine, select
from sqlalchemy.orm import Session as SASession
from sqlalchemy.orm import sessionmaker

from app.adapters.base import AvailabilityResult
from app.core.time import now_utc
from app.db.session import create_db_engine
from app.models.availability import AvailabilityEpisode
from app.models.enums import AvailabilityStatus
from app.monitoring.episode import get_open_episode, get_state, record_observation

AVAILABLE = AvailabilityStatus.AVAILABLE
SOLD_OUT = AvailabilityStatus.SOLD_OUT
ERROR = AvailabilityStatus.ERROR


def restart(engine: Engine, db: SASession, db_url: str) -> tuple[Engine, SASession]:
    db.close()
    engine.dispose()
    new_engine = create_db_engine(db_url)
    return new_engine, sessionmaker(bind=new_engine, expire_on_commit=False)()


def observe_on(
    db: SASession, session_id: int, status: AvailabilityStatus, at
) -> object:
    transition = record_observation(
        db, session_id, AvailabilityResult(status=status, observed_at=at), at=at
    )
    db.commit()
    return transition


def test_restart_mid_episode_does_not_raise_a_second_cancellation(
    catalog: dict, db: SASession, engine: Engine, db_url: str
) -> None:
    session_id = catalog["sessions"][0].id
    clock = now_utc()

    observe_on(db, session_id, SOLD_OUT, clock)
    opened = observe_on(db, session_id, AVAILABLE, clock + timedelta(minutes=1))
    assert opened.is_cancellation is True

    new_engine, new_db = restart(engine, db, db_url)
    try:
        # Same slot, still open, first poll after the restart.
        after = observe_on(
            new_db, session_id, AVAILABLE, clock + timedelta(minutes=2)
        )

        assert after.episode_opened is False, "a restart must not open a new episode"
        assert after.is_cancellation is False, "a restart must not fake a cancellation"
        assert after.episode_continued is True
        assert after.episode_id == opened.episode_id

        assert len(new_db.scalars(select(AvailabilityEpisode)).all()) == 1
    finally:
        new_db.close()
        new_engine.dispose()


def test_restart_then_a_genuine_cancellation_still_alerts(
    catalog: dict, db: SASession, engine: Engine, db_url: str
) -> None:
    """Restart safety must not cost us a real cancellation afterwards."""
    session_id = catalog["sessions"][0].id
    clock = now_utc()

    observe_on(db, session_id, SOLD_OUT, clock)
    observe_on(db, session_id, AVAILABLE, clock + timedelta(minutes=1))
    observe_on(db, session_id, SOLD_OUT, clock + timedelta(minutes=2))

    new_engine, new_db = restart(engine, db, db_url)
    try:
        after = observe_on(
            new_db, session_id, AVAILABLE, clock + timedelta(minutes=3)
        )

        assert after.episode_opened is True
        assert after.is_cancellation is True
        assert len(new_db.scalars(select(AvailabilityEpisode)).all()) == 2
    finally:
        new_db.close()
        new_engine.dispose()


def test_restart_preserves_the_last_conclusive_status_across_an_error(
    catalog: dict, db: SASession, engine: Engine, db_url: str
) -> None:
    """SOLD_OUT -> restart -> ERROR -> AVAILABLE is still a cancellation."""
    session_id = catalog["sessions"][0].id
    clock = now_utc()

    observe_on(db, session_id, SOLD_OUT, clock)

    new_engine, new_db = restart(engine, db, db_url)
    try:
        observe_on(new_db, session_id, ERROR, clock + timedelta(minutes=1))
        after = observe_on(new_db, session_id, AVAILABLE, clock + timedelta(minutes=2))

        assert after.previous_status is SOLD_OUT
        assert after.is_cancellation is True
    finally:
        new_db.close()
        new_engine.dispose()


def test_restart_with_a_closed_episode_leaves_it_closed(
    catalog: dict, db: SASession, engine: Engine, db_url: str
) -> None:
    session_id = catalog["sessions"][0].id
    clock = now_utc()

    observe_on(db, session_id, SOLD_OUT, clock)
    observe_on(db, session_id, AVAILABLE, clock + timedelta(minutes=1))
    observe_on(db, session_id, SOLD_OUT, clock + timedelta(minutes=2))

    new_engine, new_db = restart(engine, db, db_url)
    try:
        assert get_open_episode(new_db, session_id) is None
        assert get_state(new_db, session_id).status is SOLD_OUT
    finally:
        new_db.close()
        new_engine.dispose()


def test_restart_during_an_outage_does_not_invent_a_status(
    catalog: dict, db: SASession, engine: Engine, db_url: str
) -> None:
    """Restarting while the source is down leaves us with nothing conclusive."""
    session_id = catalog["sessions"][0].id
    clock = now_utc()

    observe_on(db, session_id, ERROR, clock)

    new_engine, new_db = restart(engine, db, db_url)
    try:
        after = observe_on(new_db, session_id, AVAILABLE, clock + timedelta(minutes=1))

        assert after.previous_status is None
        assert after.is_initial_available is True
        assert after.is_cancellation is False
    finally:
        new_db.close()
        new_engine.dispose()
