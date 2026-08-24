"""핵심 도메인 모델.

이 모듈은 사이트·네트워크·저장소를 전혀 모른다.
모든 어댑터는 사이트 구조가 어떻든 결국 여기 정의된 `Slot` 으로 정규화한다.
"""

from __future__ import annotations

from collections.abc import Sequence
from datetime import date, datetime, time, timedelta, timezone
from enum import StrEnum

from pydantic import BaseModel, ConfigDict, Field, HttpUrl, field_validator, model_validator

#: 대상 카페가 모두 한국 사이트라 표시 시각은 KST 로 가정한다.
#: 여러 시간대를 다루게 되면 Cafe 에 timezone 필드를 추가해야 한다.
KST = timezone(timedelta(hours=9))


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
        """이 슬롯의 시작 시각. 카페가 표시하는 시각대로 KST 로 해석한다."""
        return datetime.combine(self.date, self.start_time, tzinfo=KST)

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
    page_recognized: bool = True
    """파서가 **페이지 자체는 알아봤는지**.

    슬롯 0건에는 두 가지 뜻이 있고, 둘을 구분하지 못하면 손해가 생긴다.

    - 예약 화면은 정상인데 그날 운영을 안 함 (`True`) → 정상적인 빈 결과다
    - 사이트가 바뀌어 구조를 못 읽음 (`False`) → 스냅샷을 덮어쓰면 안 된다.
      덮어쓰면 복구된 뒤 전부 콜드스타트가 되어 그 사이의 진짜 취소를 놓친다
    """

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


class FetchResult(_Frozen):
    """카페 하나의 특정 날짜를 수집한 결과.

    수집 실패를 **예외가 아닌 값**으로 표현한다. Stage 3 의 diff 엔진은
    ``ok=False`` 인 결과로는 비교를 하지 않는다. 그래야 사이트 장애나 개편이
    "모든 슬롯이 열렸다"는 허위 알림으로 번지지 않는다.
    """

    cafe_id: str = Field(min_length=1)
    target_date: date
    fetched_at: datetime
    ok: bool
    slots: tuple[Slot, ...] = ()
    warnings: tuple[str, ...] = ()
    error: str = ""

    @field_validator("slots", "warnings", mode="before")
    @classmethod
    def _seq_to_tuple(cls, v: object) -> object:
        return tuple(v) if isinstance(v, list) else v

    @model_validator(mode="after")
    def _failure_carries_no_slots(self) -> FetchResult:
        # 실패한 수집의 슬롯을 흘려보내면 스냅샷이 오염되고 결국 오탐이 된다.
        if not self.ok and self.slots:
            raise ValueError("a failed FetchResult must not carry slots")
        return self

    @classmethod
    def failure(
        cls,
        *,
        cafe_id: str,
        target_date: date,
        fetched_at: datetime,
        error: str,
        warnings: Sequence[str] = (),
    ) -> FetchResult:
        return cls(
            cafe_id=cafe_id,
            target_date=target_date,
            fetched_at=fetched_at,
            ok=False,
            warnings=tuple(warnings),
            error=error,
        )

    def by_status(self, status: SlotStatus) -> tuple[Slot, ...]:
        return tuple(s for s in self.slots if s.status is status)


class CancellationEvent(_Frozen):
    """`SOLD_OUT -> AVAILABLE` 전이 하나. DiffEngine 의 유일한 출력."""

    cafe_id: str = Field(min_length=1)
    slot_key: SlotKey
    detected_at: datetime
    previous_status: SlotStatus
    booking_url: HttpUrl | None = None

    @model_validator(mode="after")
    def _slot_belongs_to_cafe(self) -> CancellationEvent:
        if self.slot_key.cafe_id != self.cafe_id:
            raise ValueError(
                f"slot_key.cafe_id {self.slot_key.cafe_id!r} != cafe_id {self.cafe_id!r}"
            )
        return self

    @model_validator(mode="after")
    def _previous_status_must_be_sold_out(self) -> CancellationEvent:
        # 취소 감지 규칙 자체가 SOLD_OUT -> AVAILABLE 뿐이다. 다른 값이 들어오면
        # DiffEngine 이 규칙을 어긴 것이므로 모델 단계에서 막는다.
        if self.previous_status is not SlotStatus.SOLD_OUT:
            raise ValueError(f"previous_status must be SOLD_OUT, got {self.previous_status!r}")
        return self
