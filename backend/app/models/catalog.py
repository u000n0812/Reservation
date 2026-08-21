"""Catalog models: Area -> Cafe -> Program -> Session (REQUIREMENTS.md 2)."""

from datetime import date, time

from sqlalchemy import Date, ForeignKey, String, Time, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base import Base, TimestampMixin
from app.db.types import enum_column
from app.models.enums import AreaCode


class Area(Base, TimestampMixin):
    """A supported area: 강남 or 홍대."""

    __tablename__ = "area"

    id: Mapped[int] = mapped_column(primary_key=True)
    code: Mapped[AreaCode] = mapped_column(enum_column(AreaCode), nullable=False, unique=True)
    name: Mapped[str] = mapped_column(String(50), nullable=False)

    cafes: Mapped[list["Cafe"]] = relationship(back_populates="area", cascade="all, delete-orphan")


class Cafe(Base, TimestampMixin):
    """An escape room cafe. ``adapter_key`` maps it to a source adapter."""

    __tablename__ = "cafe"
    __table_args__ = (UniqueConstraint("area_id", "name", name="uq_cafe_area_name"),)

    id: Mapped[int] = mapped_column(primary_key=True)
    area_id: Mapped[int] = mapped_column(ForeignKey("area.id", ondelete="CASCADE"), nullable=False)
    name: Mapped[str] = mapped_column(String(200), nullable=False)
    adapter_key: Mapped[str] = mapped_column(String(100), nullable=False, unique=True)
    reservation_url: Mapped[str | None] = mapped_column(String(500), nullable=True)

    area: Mapped[Area] = relationship(back_populates="cafes")
    programs: Mapped[list["Program"]] = relationship(
        back_populates="cafe", cascade="all, delete-orphan"
    )


class Program(Base, TimestampMixin):
    """A theme/program offered by a cafe."""

    __tablename__ = "program"
    __table_args__ = (UniqueConstraint("cafe_id", "name", name="uq_program_cafe_name"),)

    id: Mapped[int] = mapped_column(primary_key=True)
    cafe_id: Mapped[int] = mapped_column(ForeignKey("cafe.id", ondelete="CASCADE"), nullable=False)
    name: Mapped[str] = mapped_column(String(200), nullable=False)
    external_id: Mapped[str | None] = mapped_column(String(200), nullable=True)
    booking_url: Mapped[str | None] = mapped_column(String(500), nullable=True)

    cafe: Mapped[Cafe] = relationship(back_populates="programs")
    sessions: Mapped[list["Session"]] = relationship(
        back_populates="program", cascade="all, delete-orphan"
    )


class Session(Base, TimestampMixin):
    """A single bookable slot: a program on a given date at a given start time.

    Dates and times are stored as Asia/Seoul wall-clock values, matching how the
    cafes publish their timetables.
    """

    __tablename__ = "session"
    __table_args__ = (
        UniqueConstraint(
            "program_id", "session_date", "start_time", name="uq_session_program_date_time"
        ),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    program_id: Mapped[int] = mapped_column(
        ForeignKey("program.id", ondelete="CASCADE"), nullable=False
    )
    session_date: Mapped[date] = mapped_column(Date, nullable=False)
    start_time: Mapped[time] = mapped_column(Time, nullable=False)
    external_id: Mapped[str | None] = mapped_column(String(200), nullable=True)

    program: Mapped[Program] = relationship(back_populates="sessions")
