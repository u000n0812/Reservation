"""핵심 도메인 모델.

이 모듈은 사이트·네트워크·저장소를 전혀 모른다.
모든 어댑터는 사이트 구조가 어떻든 결국 여기 정의된 `Slot` 으로 정규화한다.
"""

from __future__ import annotations

from datetime import date, datetime, time
from enum import StrEnum

from pydantic import BaseModel, ConfigDict, Field, HttpUrl, field_validator, model_validator


class Region(StrEnum):
    """카페가 속한 지역."""

    GANGNAM = "gangnam"
    HONGDAE = "hongdae"
    OTHER = "other"


class SlotStatus(StrEnum):
    """예약 슬롯의 상태.

    취소 감지는 오직 ``SOLD_OUT -> AVAILABLE`` 전이만 이벤트로 승격한다.
    ``UNKNOWN`` 은 "읽지 못했다"는 뜻이며, 절대 알림 근거가 되어서는 안 된다.
    """

    AVAILABLE = "available"
    SOLD_OUT = "sold_out"
    CLOSED = "closed"
    UNKNOWN = "unknown"


class _Frozen(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid")


class ThemeRef(_Frozen):
    """설정 파일에 적어 두는 테마 참조.

    어떤 사이트는 테마를 **요청 파라미터로 지정**해야 해서(응답에 테마명이 없다),
    테마 목록을 설정에서 알고 있어야 한다.
    """

    id: str = Field(min_length=1)
    name: str = Field(min_length=1)
    branch: str = ""


class Cafe(_Frozen):
    """방탈출 카페 한 곳.

    ``options`` 는 어댑터가 해석하는 사이트별 파라미터다.
    같은 예약 솔루션을 쓰는 카페들이 어댑터 하나를 공유하되,
    경로·파라미터명·지점번호만 카페마다 달리 줄 수 있게 한다.
    """

    id: str = Field(min_length=1)
    name: str = Field(min_length=1)
    region: Region
    base_url: HttpUrl
    adapter_id: str = Field(min_length=1)
    enabled: bool = True
    options: tuple[tuple[str, tuple[str, ...]], ...] = ()
    themes: tuple[ThemeRef, ...] = ()

    @field_validator("options", mode="before")
    @classmethod
    def _normalize_options(cls, v: object) -> object:
        if not isinstance(v, dict):
            return v
        out: list[tuple[str, tuple[str, ...]]] = []
        for key, value in v.items():
            values = value if isinstance(value, (list, tuple)) else [value]
            out.append((str(key), tuple(str(item) for item in values)))
        return tuple(out)

    @field_validator("themes", mode="before")
    @classmethod
    def _themes_to_tuple(cls, v: object) -> object:
        return tuple(v) if isinstance(v, list) else v

    def option(self, name: str, default: str = "") -> str:
        """단일 값 옵션. 없으면 default."""
        for key, values in self.options:
            if key == name:
                return values[0] if values else default
        return default

    def option_list(self, name: str, default: tuple[str, ...] = ()) -> tuple[str, ...]:
        """다중 값 옵션(지점 목록 등). 없으면 default."""
        for key, values in self.options:
            if key == name:
                return values
        return default

    def themes_for_branch(self, branch: str) -> tuple[ThemeRef, ...]:
        return tuple(t for t in self.themes if not t.branch or t.branch == branch)


class Theme(_Frozen):
    """카페 안의 테마(방) 하나."""

    id: str = Field(min_length=1)
    cafe_id: str = Field(min_length=1)
    name: str = Field(min_length=1)
    booking_url: HttpUrl | None = None


class SlotKey(_Frozen):
    """슬롯의 안정적 식별자.

    스냅샷 비교(Stage 3)의 조인 키이므로 **사이트가 개편돼도 동일하게 재현**되어야 한다.
    그래서 화면 순서·행 인덱스 같은 휘발성 값은 절대 포함하지 않는다.
    """

    cafe_id: str = Field(min_length=1)
    theme_id: str = Field(min_length=1)
    date: date
    start_time: time

    def starts_at(self) -> datetime:
        return datetime.combine(self.date, self.start_time)

    def __str__(self) -> str:
        return f"{self.cafe_id}/{self.theme_id}@{self.date.isoformat()}T{self.start_time:%H:%M}"


class Slot(_Frozen):
    """특정 시점에 관측된 슬롯 하나의 상태."""

    key: SlotKey
    status: SlotStatus
    raw_label: str = ""
    booking_url: HttpUrl | None = None
    price: int | None = Field(default=None, ge=0)

    @property
    def is_available(self) -> bool:
        return self.status is SlotStatus.AVAILABLE


class RawResponse(_Frozen):
    """수집기가 가져온 원문 한 건. 파서의 입력."""

    url: str = Field(min_length=1)
    status_code: int
    text: str
    encoding: str = "utf-8"
    fetched_at: datetime
    label: str = ""

    @property
    def ok(self) -> bool:
        return 200 <= self.status_code < 300


class ParseResult(_Frozen):
    """어댑터 파싱 결과.

    슬롯 키 중복은 곧 이중 알림이므로 **모델 단계에서 거부**한다.
    파싱 실패는 예외가 아니라 ``slots=[] + warnings`` 로 표현한다.
    """

    cafe_id: str = Field(min_length=1)
    slots: tuple[Slot, ...] = ()
    warnings: tuple[str, ...] = ()

    @field_validator("slots", mode="before")
    @classmethod
    def _to_tuple(cls, v: object) -> object:
        return tuple(v) if isinstance(v, list) else v

    @field_validator("warnings", mode="before")
    @classmethod
    def _warnings_to_tuple(cls, v: object) -> object:
        return tuple(v) if isinstance(v, list) else v

    @model_validator(mode="after")
    def _reject_duplicate_keys(self) -> ParseResult:
        seen: set[SlotKey] = set()
        for slot in self.slots:
            if slot.key in seen:
                raise ValueError(f"duplicate slot key: {slot.key}")
            seen.add(slot.key)
        return self

    @model_validator(mode="after")
    def _slots_belong_to_cafe(self) -> ParseResult:
        wrong = [s.key for s in self.slots if s.key.cafe_id != self.cafe_id]
        if wrong:
            raise ValueError(f"slots do not belong to cafe {self.cafe_id!r}: {wrong[0]}")
        return self

    def by_status(self, status: SlotStatus) -> tuple[Slot, ...]:
        return tuple(s for s in self.slots if s.status is status)

    @property
    def is_empty(self) -> bool:
        return not self.slots
