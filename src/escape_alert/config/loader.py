"""카페 레지스트리(YAML) 로더."""

from __future__ import annotations

from datetime import date, timedelta
from pathlib import Path
from typing import Any

import yaml
from pydantic import BaseModel, ConfigDict, Field, model_validator

from escape_alert.domain.models import Cafe

DEFAULT_CONFIG_PATH = Path(__file__).resolve().parents[3] / "config" / "cafes.yaml"


class Settings(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid")

    lookahead_days: int = Field(default=30, ge=0, le=365)
    poll_interval_seconds: int = Field(default=30, ge=10)
    request_timeout_seconds: int = Field(default=15, ge=1, le=120)
    user_agent: str = Field(default="escape-alert/0.1", min_length=1)

    # 날짜 스윕: 임박한 날짜는 매 주기, 먼 날짜는 순환 조회한다.
    # 실측(2026-08) 기준 요청 한 건이 1.4~1.9초라, 한 주기에 담는 날짜 수가
    # 곧 주기 소요 시간을 정한다. 7일 기준 약 38초.
    hot_window_days: int = Field(default=3, ge=0, le=30)
    sweep_batch_size: int = Field(default=3, ge=1, le=30)
    # 같은 호스트에 이보다 자주 붙지 않는다. 폴링 주기와 별개인 하한선.
    min_host_interval_seconds: float = Field(default=1.0, ge=0.0)
    max_concurrency_per_host: int = Field(default=2, ge=1, le=8)

    def date_range(self, today: date) -> list[date]:
        """조회 대상 날짜 목록 (오늘 포함)."""
        return [today + timedelta(days=i) for i in range(self.lookahead_days + 1)]


class AppConfig(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid")

    settings: Settings = Settings()
    cafes: tuple[Cafe, ...] = ()

    @model_validator(mode="before")
    @classmethod
    def _coerce(cls, data: Any) -> Any:
        if isinstance(data, dict) and isinstance(data.get("cafes"), list):
            data = {**data, "cafes": tuple(data["cafes"])}
        return data

    @model_validator(mode="after")
    def _unique_cafe_ids(self) -> AppConfig:
        seen: set[str] = set()
        for cafe in self.cafes:
            if cafe.id in seen:
                raise ValueError(f"duplicate cafe id: {cafe.id!r}")
            seen.add(cafe.id)
        return self

    @property
    def enabled_cafes(self) -> tuple[Cafe, ...]:
        return tuple(c for c in self.cafes if c.enabled)

    def cafe(self, cafe_id: str) -> Cafe:
        for c in self.cafes:
            if c.id == cafe_id:
                return c
        raise KeyError(f"unknown cafe id: {cafe_id!r}")


def load_config(path: Path | str | None = None) -> AppConfig:
    config_path = Path(path) if path is not None else DEFAULT_CONFIG_PATH
    raw = yaml.safe_load(config_path.read_text(encoding="utf-8")) or {}
    if not isinstance(raw, dict):
        raise ValueError(f"config root must be a mapping: {config_path}")
    return AppConfig.model_validate(raw)
