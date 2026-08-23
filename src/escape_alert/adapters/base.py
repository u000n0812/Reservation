"""사이트 어댑터 인터페이스.

핵심 설계: **수집(I/O)과 파싱(순수 함수)을 분리한다.**

- ``target_requests()`` 는 "무엇을 요청해야 하는지"만 기술한다. 네트워크를 타지 않는다.
- ``parse()`` 는 받아온 원문을 정규화된 ``Slot`` 으로 바꾸는 순수 함수다.

이 분리 덕분에 파서는 저장된 fixture만으로 완전한 회귀 테스트가 가능하고,
사이트 개편 시 회귀 원인을 파서 하나로 좁힐 수 있다.
"""

from __future__ import annotations

from collections.abc import Sequence
from datetime import date
from typing import Protocol, runtime_checkable

from pydantic import BaseModel, ConfigDict, Field

from escape_alert.domain.models import Cafe, ParseResult, RawResponse


class RequestSpec(BaseModel):
    """한 번의 수집 요청 명세. Stage 2 수집기가 이대로 실행한다."""

    model_config = ConfigDict(frozen=True, extra="forbid")

    url: str = Field(min_length=1)
    method: str = "GET"
    params: tuple[tuple[str, str], ...] = ()
    headers: tuple[tuple[str, str], ...] = ()
    data: tuple[tuple[str, str], ...] = ()
    requires_js: bool = False
    label: str = ""

    def params_dict(self) -> dict[str, str]:
        return dict(self.params)


@runtime_checkable
class SiteAdapter(Protocol):
    """사이트 하나(또는 동일 예약 솔루션 계열)를 다루는 어댑터."""

    site_id: str

    def target_requests(self, cafe: Cafe, target_date: date) -> Sequence[RequestSpec]:
        """``target_date`` 의 예약 현황을 얻기 위해 필요한 요청 목록."""
        ...

    def parse(self, cafe: Cafe, responses: Sequence[RawResponse], target_date: date) -> ParseResult:
        """원문 → 정규화된 슬롯. 실패해도 예외 대신 warnings 를 채운 결과를 돌려준다."""
        ...
