"""Watch creation: multiple dates, multiple sessions, priority, notification settings."""

from datetime import date

import pytest
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session as SASession

from app.models import (
    NotificationChannel,
    Session,
    WatchPriority,
    WatchRule,
    WatchStatus,
    WatchTarget,
)
from app.models.watch import DEFAULT_REPEAT_INTERVAL_SECONDS


def make_rule(catalog: dict, **overrides: object) -> WatchRule:
    defaults: dict = {"cafe": catalog["cafe"], "program": catalog["program"]}
    defaults.update(overrides)
    return WatchRule(**defaults)


def test_create_watch_rule_with_defaults(catalog: dict, db: SASession) -> None:
    rule = make_rule(catalog, name="주말 취소표")
    db.add(rule)
    db.commit()

    stored = db.get(WatchRule, rule.id)
    assert stored.priority is WatchPriority.P2
    assert stored.status is WatchStatus.ACTIVE
    assert stored.notify_browser is True
    assert stored.notify_sound is False
    assert stored.notify_discord is False
    assert stored.repeat_while_available is False
    assert stored.repeat_interval_seconds == DEFAULT_REPEAT_INTERVAL_SECONDS
    assert stored.alert_on_initial_available is True
    assert stored.created_at is not None
    assert stored.updated_at is not None


def test_one_rule_watches_multiple_dates_and_sessions(catalog: dict, db: SASession) -> None:
    sessions: list[Session] = catalog["sessions"]
    rule = make_rule(catalog)
    rule.targets = [WatchTarget(session=item) for item in sessions]
    db.add(rule)
    db.commit()

    stored = db.get(WatchRule, rule.id)
    assert len(stored.targets) == 3
    # Three slots spanning two distinct dates.
    assert stored.watched_dates == [date(2026, 9, 1), date(2026, 9, 2)]
    # Two different time slots on the first date.
    first_date_times = sorted(
        target.session.start_time
        for target in stored.targets
        if target.session.session_date == date(2026, 9, 1)
    )
    assert len(first_date_times) == 2
    assert first_date_times[0] != first_date_times[1]


def test_same_session_cannot_be_targeted_twice_by_one_rule(catalog: dict, db: SASession) -> None:
    session = catalog["sessions"][0]
    rule = make_rule(catalog)
    rule.targets = [WatchTarget(session=session)]
    db.add(rule)
    db.commit()

    db.add(WatchTarget(watch_rule_id=rule.id, session_id=session.id))
    with pytest.raises(IntegrityError):
        db.commit()
    db.rollback()


def test_two_rules_may_watch_the_same_session(catalog: dict, db: SASession) -> None:
    session = catalog["sessions"][0]
    first = make_rule(catalog, name="rule-1")
    first.targets = [WatchTarget(session=session)]
    second = make_rule(catalog, name="rule-2")
    second.targets = [WatchTarget(session=session)]
    db.add_all([first, second])
    db.commit()

    targets = db.scalars(select(WatchTarget).where(WatchTarget.session_id == session.id)).all()
    assert len(targets) == 2


@pytest.mark.parametrize("priority", list(WatchPriority))
def test_priority_round_trips(catalog: dict, db: SASession, priority: WatchPriority) -> None:
    rule = make_rule(catalog, priority=priority)
    db.add(rule)
    db.commit()

    assert db.get(WatchRule, rule.id).priority is priority


def test_notification_settings_round_trip(catalog: dict, db: SASession) -> None:
    rule = make_rule(
        catalog,
        notify_browser=True,
        notify_sound=True,
        notify_discord=True,
        repeat_while_available=True,
        repeat_interval_seconds=60,
        alert_on_initial_available=False,
    )
    db.add(rule)
    db.commit()

    stored = db.get(WatchRule, rule.id)
    assert stored.enabled_channels == [
        NotificationChannel.BROWSER,
        NotificationChannel.SOUND,
        NotificationChannel.DISCORD,
    ]
    assert stored.repeat_while_available is True
    assert stored.repeat_interval_seconds == 60
    assert stored.alert_on_initial_available is False


def test_channels_can_be_selected_independently(catalog: dict, db: SASession) -> None:
    rule = make_rule(catalog, notify_browser=False, notify_sound=False, notify_discord=True)
    db.add(rule)
    db.commit()

    assert db.get(WatchRule, rule.id).enabled_channels == [NotificationChannel.DISCORD]


def test_pause_and_resume(catalog: dict, db: SASession) -> None:
    rule = make_rule(catalog)
    db.add(rule)
    db.commit()

    rule.pause()
    db.commit()
    assert db.get(WatchRule, rule.id).status is WatchStatus.PAUSED
    assert db.get(WatchRule, rule.id).is_active is False

    rule.resume()
    db.commit()
    assert db.get(WatchRule, rule.id).status is WatchStatus.ACTIVE
    assert db.get(WatchRule, rule.id).is_active is True


def test_deleting_rule_removes_targets_but_keeps_sessions(catalog: dict, db: SASession) -> None:
    rule = make_rule(catalog)
    rule.targets = [WatchTarget(session=item) for item in catalog["sessions"]]
    db.add(rule)
    db.commit()

    db.delete(rule)
    db.commit()

    assert db.scalars(select(WatchTarget)).all() == []
    assert len(db.scalars(select(Session)).all()) == 3
