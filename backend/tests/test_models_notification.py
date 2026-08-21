"""Notification event and source health persistence."""

from sqlalchemy import select
from sqlalchemy.orm import Session as SASession

from app.core.time import now_utc
from app.models import (
    AvailabilityEpisode,
    NotificationChannel,
    NotificationEvent,
    NotificationEventType,
    NotificationStatus,
    SourceHealth,
    SourceHealthStatus,
    WatchRule,
)


def _rule(catalog: dict) -> WatchRule:
    return WatchRule(cafe=catalog["cafe"], program=catalog["program"])


def test_notification_event_records_delivery(catalog: dict, db: SASession) -> None:
    rule = _rule(catalog)
    episode = AvailabilityEpisode(session=catalog["sessions"][0], opened_at=now_utc())
    db.add_all([rule, episode])
    db.commit()

    event = NotificationEvent(
        watch_rule=rule,
        episode=episode,
        channel=NotificationChannel.DISCORD,
        event_type=NotificationEventType.CANCELLATION_DETECTED,
    )
    db.add(event)
    db.commit()

    stored = db.get(NotificationEvent, event.id)
    assert stored.status is NotificationStatus.PENDING
    assert stored.sent_at is None

    sent_at = now_utc()
    event.status = NotificationStatus.SENT
    event.sent_at = sent_at
    db.commit()

    stored = db.get(NotificationEvent, event.id)
    assert stored.status is NotificationStatus.SENT
    assert stored.sent_at is not None


def test_one_episode_can_have_events_on_several_channels(catalog: dict, db: SASession) -> None:
    rule = _rule(catalog)
    episode = AvailabilityEpisode(session=catalog["sessions"][0], opened_at=now_utc())
    db.add_all([rule, episode])
    db.commit()

    db.add_all(
        [
            NotificationEvent(
                watch_rule=rule,
                episode=episode,
                channel=channel,
                event_type=NotificationEventType.CANCELLATION_DETECTED,
            )
            for channel in NotificationChannel
        ]
    )
    db.commit()

    events = db.scalars(
        select(NotificationEvent).where(NotificationEvent.availability_episode_id == episode.id)
    ).all()
    assert {event.channel for event in events} == set(NotificationChannel)


def test_failed_delivery_records_a_reason(catalog: dict, db: SASession) -> None:
    rule = _rule(catalog)
    db.add(rule)
    db.commit()

    event = NotificationEvent(
        watch_rule=rule,
        channel=NotificationChannel.DISCORD,
        event_type=NotificationEventType.TEST,
        status=NotificationStatus.FAILED,
        error_message="HTTP 429 from webhook endpoint",
    )
    db.add(event)
    db.commit()

    stored = db.get(NotificationEvent, event.id)
    assert stored.status is NotificationStatus.FAILED
    assert stored.error_message == "HTTP 429 from webhook endpoint"
    # A test notification is not tied to any episode.
    assert stored.availability_episode_id is None


def test_notification_event_has_no_secret_columns() -> None:
    column_names = set(NotificationEvent.__table__.columns.keys())
    for forbidden in ("webhook_url", "discord_webhook_url", "token", "secret"):
        assert forbidden not in column_names


def test_source_health_round_trips(catalog: dict, db: SASession) -> None:
    health = SourceHealth(cafe=catalog["cafe"], status=SourceHealthStatus.OK,
                          last_success_at=now_utc(), last_checked_at=now_utc())
    db.add(health)
    db.commit()

    stored = db.scalar(select(SourceHealth).where(SourceHealth.cafe_id == catalog["cafe"].id))
    assert stored.status is SourceHealthStatus.OK
    assert stored.consecutive_failure_count == 0

    health.status = SourceHealthStatus.ERROR
    health.last_error_at = now_utc()
    health.last_error_message = "connection timed out"
    health.consecutive_failure_count = 3
    db.commit()

    stored = db.get(SourceHealth, health.id)
    assert stored.status is SourceHealthStatus.ERROR
    assert stored.consecutive_failure_count == 3
    # A failing source keeps its last known success time.
    assert stored.last_success_at is not None
