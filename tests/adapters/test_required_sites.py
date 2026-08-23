"""필수 3개 카페의 어댑터 등록 및 요청 생성.

Stage 1 Gate 의 핵심 항목이다. 세 카페 모두 어댑터가 붙어 있고,
설정만으로 예약 현황 요청을 만들어 낼 수 있어야 한다.
"""

from __future__ import annotations

from datetime import date

import pytest

from escape_alert.adapters import registry
from escape_alert.config.loader import load_config

REQUIRED = ("jigubyeol", "doomescape", "roomlescape")
TARGET = date(2026, 8, 24)


def test_config_lists_every_required_cafe() -> None:
    configured = {c.id for c in load_config().enabled_cafes}
    assert set(REQUIRED) <= configured


@pytest.mark.parametrize("cafe_id", REQUIRED)
def test_required_cafe_has_registered_adapter(cafe_id: str) -> None:
    assert load_config().cafe(cafe_id).adapter_id in registry


@pytest.mark.parametrize("cafe_id", REQUIRED)
def test_required_cafe_produces_reservation_requests(cafe_id: str) -> None:
    cafe = load_config().cafe(cafe_id)
    specs = registry.get(cafe.adapter_id).target_requests(cafe, TARGET)
    assert specs, f"{cafe_id} produced no request"
    for spec in specs:
        assert str(cafe.base_url).rstrip("/") in spec.url
        assert "2026-08-24" in "".join(v for _, v in spec.params)


def test_two_required_cafes_share_one_adapter() -> None:
    # 같은 예약 솔루션을 쓰는 카페는 어댑터 하나로 처리된다. 확장성의 근거.
    config = load_config()
    assert config.cafe("doomescape").adapter_id == config.cafe("roomlescape").adapter_id
