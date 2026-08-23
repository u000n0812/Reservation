"""설정된 카페 전체가 실제로 동작 가능한 상태인지 확인한다.

카페를 추가할 때 가장 흔한 실수는 어댑터 이름 오타와 필수 옵션 누락이다.
둘 다 여기서 잡힌다.
"""

from __future__ import annotations

from datetime import date

import pytest

from escape_alert.adapters import registry
from escape_alert.config.loader import AppConfig, load_config
from escape_alert.domain.models import Cafe

REQUIRED = ("jigubyeol", "doomescape")
TARGET = date(2026, 8, 24)
CONFIG: AppConfig = load_config()


def test_config_lists_every_required_cafe() -> None:
    assert set(REQUIRED) <= {c.id for c in CONFIG.enabled_cafes}


@pytest.mark.parametrize("cafe", CONFIG.cafes, ids=lambda c: c.id)
def test_every_configured_cafe_has_a_registered_adapter(cafe: Cafe) -> None:
    assert cafe.adapter_id in registry, f"{cafe.id}: unknown adapter {cafe.adapter_id!r}"


@pytest.mark.parametrize("cafe", CONFIG.cafes, ids=lambda c: c.id)
def test_every_configured_cafe_passes_its_adapter_validation(cafe: Cafe) -> None:
    adapter = registry.get(cafe.adapter_id)
    validate = getattr(adapter, "validate", None)
    problems = validate(cafe) if validate else []
    assert not problems, "; ".join(problems)


@pytest.mark.parametrize("cafe", CONFIG.cafes, ids=lambda c: c.id)
def test_every_configured_cafe_produces_reservation_requests(cafe: Cafe) -> None:
    specs = registry.get(cafe.adapter_id).target_requests(cafe, TARGET)
    assert specs, f"{cafe.id} produced no request"
    for spec in specs:
        assert str(cafe.base_url).rstrip("/") in spec.url
        assert "2026-08-24" in "".join(v for _, v in spec.params)


def test_all_base_urls_are_https() -> None:
    # 허용 목록이 HTTPS 기준이라 http:// 로 두면 403 이 돌아온다.
    for cafe in CONFIG.cafes:
        assert str(cafe.base_url).startswith("https://"), cafe.id
