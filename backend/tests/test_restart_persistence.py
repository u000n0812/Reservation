"""Restart persistence (REQUIREMENTS.md 8).

A restart is simulated by disposing the engine and opening a brand new one against
the same SQLite file, so nothing survives in memory between "runs".
"""

from datetime import date, timedelta

import pytest
from sqlalchemy import Engine, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session as SASession
from sqlalchemy.orm import sessionmaker

from app.core.time import now_utc
from app.db.session import create_db_engine
from app.models import (
    AvailabilityEpisode,
    AvailabilityState,
    AvailabilityStatus,
    Session,
    WatchPriority,
    WatchRule,
    WatchStatus,
    WatchTarget,
)


def restart(engine: Engine, db: SASession, db_url: str) -> tuple[Engine, SASession]:
    """Tear the process down and bring it back up against the same database file."""
    db.close()
    engine.dispose()

    new_engine = create_db_engine(db_url)
    new_session = sessionmaker(bind=new_engine, autoflush=False, expire_on_commit=False)()
    return new_engine, new_session


def test_watch_settings_survive_a_restart(
    catalog: dict, db: SASession, engine: Engine, db_url: str
) -> None:
    rule = WatchRule(
        cafe=catalog["cafe"],
        program=catalog["program"],
        name="주말 취소표",
        priority=WatchPriority.P1,
        party_size=4,
        notify_browser=True,
        notify_sound=True,
        notify_discord=True,
        repeat_while_available=True,
        repeat_interval_seconds=120,
        alert_on_initial_available=False,
    )
    rule.targets = [WatchTarget(session=item) for item in catalog["sessions"]]
    rule.pause()
    db.add(rule)
    db.commit()
    rule_id = rule.id

    new_engine, new_db = restart(engine, db, db_url)
    try:
        restored = new_db.get(WatchRule, rule_id)

        assert restored is not None
        assert restored.name == "주말 취소표"
        assert restored.priority is WatchPriority.P1
        assert restored.status is WatchStatus.PAUSED
        assert restored.party_size == 4
        assert (restored.notify_browser, restored.notify_sound, restored.notify_discord) == (
            True,
            True,
            True,
        )
        assert restored.repeat_while_available is True
        assert restored.repeat_interval_seconds == 120
        assert restored.alert_on_initial_available is False

        # Multiple dates and multiple sessions come back intact.
        assert len(restored.targets) == 3
        assert restored.watched_dates == [date(2026, 9, 1), date(2026, 9, 2)]
    finally:
        new_db.close()
        new_engine.dispose()


def test_open_episode_survives_and_is_not_re_raised_as_new(
    catalog: dict, db: SASession, engine: Engine, db_url: str
) -> None:
    """A restart must not turn a still-open AVAILABLE run into a fresh cancellation."""
    session: Session = catalog["sessions"][0]
    opened_at = now_utc() - timedelta(minutes=30)
    notified_at = opened_at + timedelta(seconds=5)

    db.add(
        AvailabilityEpisode(
            session=session,
            opened_at=opened_at,
            opened_from_status=AvailabilityStatus.SOLD_OUT,
            last_observed_status=AvailabilityStatus.AVAILABLE,
            last_notified_at=notified_at,
        )
    )
    db.add(
        AvailabilityState(
            session=session,
            status=AvailabilityStatus.AVAILABLE,
            observed_at=opened_at,
            last_available_at=opened_at,
        )
    )
    db.commit()

    new_engine, new_db = restart(engine, db, db_url)
    try:
        open_episode = new_db.scalar(
            select(AvailabilityEpisode).where(
                AvailabilityEpisode.session_id == session.id,
                AvailabilityEpisode.closed_at.is_(None),
            )
        )

        # The episode is still open, with its notification history intact — so the
        # next AVAILABLE observation continues it instead of opening a new one.
        assert open_episode is not None
        assert open_episode.is_open is True
        assert open_episode.opened_at == opened_at
        assert open_episode.last_notified_at == notified_at

        restored_state = new_db.scalar(
            select(AvailabilityState).where(AvailabilityState.session_id == session.id)
        )
        assert restored_state.status is AvailabilityStatus.AVAILABLE

        # Recording the same AVAILABLE again after the restart must not create a
        # second episode: the open-episode index actively forbids it.
        new_db.add(AvailabilityEpisode(session_id=session.id, opened_at=now_utc()))
        with pytest.raises(IntegrityError):
            new_db.commit()
        new_db.rollback()

        episodes_after = new_db.scalars(
            select(AvailabilityEpisode).where(AvailabilityEpisode.session_id == session.id)
        ).all()
        assert len(episodes_after) == 1
    finally:
        new_db.close()
        new_engine.dispose()


def test_closed_episode_history_survives_a_restart(
    catalog: dict, db: SASession, engine: Engine, db_url: str
) -> None:
    session: Session = catalog["sessions"][0]
    opened_at = now_utc() - timedelta(hours=3)
    closed_at = now_utc() - timedelta(hours=2)
    db.add(
        AvailabilityEpisode(
            session=session,
            opened_at=opened_at,
            closed_at=closed_at,
            closed_by_status=AvailabilityStatus.SOLD_OUT,
        )
    )
    db.commit()

    new_engine, new_db = restart(engine, db, db_url)
    try:
        stored = new_db.scalar(
            select(AvailabilityEpisode).where(AvailabilityEpisode.session_id == session.id)
        )
        assert stored.is_open is False
        assert stored.closed_at == closed_at
        assert stored.closed_by_status is AvailabilityStatus.SOLD_OUT

        # With no open episode left, a later AVAILABLE legitimately opens a new one.
        new_db.add(AvailabilityEpisode(session_id=session.id, opened_at=now_utc()))
        new_db.commit()
        assert (
            len(
                new_db.scalars(
                    select(AvailabilityEpisode).where(
                        AvailabilityEpisode.session_id == session.id
                    )
                ).all()
            )
            == 2
        )
    finally:
        new_db.close()
        new_engine.dispose()
