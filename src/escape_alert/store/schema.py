"""SQLite 스키마.

**슬롯 키당 최신 상태만** 유지한다. 취소 감지는 직전 대비 현재 비교면 충분하고,
전체 이력을 남기면 Stage 6 에서 상시 구동할 때 테이블이 무한히 자란다.
이력이 필요해지면(예: 관측 통계) 그때 별도 테이블을 추가한다.
"""

from __future__ import annotations

from datetime import datetime

from sqlalchemy import DateTime, Index, Integer, String, Text
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column


class Base(DeclarativeBase):
    pass


class SlotSnapshotRow(Base):
    """슬롯 하나의 가장 최근 관측 상태."""

    __tablename__ = "slot_snapshot"

    cafe_id: Mapped[str] = mapped_column(String, primary_key=True)
    theme_id: Mapped[str] = mapped_column(String, primary_key=True)
    slot_date: Mapped[str] = mapped_column(String, primary_key=True)  # ISO YYYY-MM-DD
    start_time: Mapped[str] = mapped_column(String, primary_key=True)  # ISO HH:MM:SS
    status: Mapped[str] = mapped_column(String, nullable=False)
    raw_label: Mapped[str] = mapped_column(String, nullable=False, default="")
    booking_url: Mapped[str | None] = mapped_column(String, nullable=True)
    observed_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)

    __table_args__ = (Index("ix_slot_snapshot_cafe_date", "cafe_id", "slot_date"),)


class NotificationLogRow(Base):
    """발송 이력. 같은 취소 이벤트를 두 번 보내지 않기 위한 유일한 근거다.

    이벤트 식별자는 (카페, 슬롯 키, 감지 시각)이다. 감지 시각까지 포함하는 이유:
    같은 슬롯이 나중에 또 취소되면(Stage 3 쿨다운이 지난 뒤) 그건 별개의
    알림거리이지 중복이 아니다.
    """

    __tablename__ = "notification_log"

    cafe_id: Mapped[str] = mapped_column(String, primary_key=True)
    theme_id: Mapped[str] = mapped_column(String, primary_key=True)
    slot_date: Mapped[str] = mapped_column(String, primary_key=True)
    start_time: Mapped[str] = mapped_column(String, primary_key=True)
    detected_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), primary_key=True)
    sent_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    ok: Mapped[bool] = mapped_column(nullable=False)
    error: Mapped[str] = mapped_column(Text, nullable=False, default="")


class FetchLogRow(Base):
    """수집 성공/실패 이력. 운영 가시성·헬스체크용."""

    __tablename__ = "fetch_log"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    cafe_id: Mapped[str] = mapped_column(String, nullable=False, index=True)
    target_date: Mapped[str] = mapped_column(String, nullable=False)
    fetched_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    ok: Mapped[bool] = mapped_column(nullable=False)
    slot_count: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    error: Mapped[str] = mapped_column(Text, nullable=False, default="")
