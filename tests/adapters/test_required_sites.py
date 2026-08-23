"""필수 3개 카페의 어댑터 등록 여부.

Stage 1 Gate 의 핵심 항목이다. 세 사이트가 이 세션의 egress 정책으로 차단되어
원문 fixture 를 확보하지 못했고, 따라서 실제 파서를 작성·검증할 수 없다.
차단이 풀려 fixture 를 확보하면 어댑터를 등록하고 이 xfail 표시를 제거한다.
(strict=True 이므로 어댑터가 등록되는 순간 이 표시가 남아 있으면 테스트가 실패한다.)
"""

from __future__ import annotations

import pytest

from escape_alert.adapters.registry import registry
from escape_alert.config.loader import load_config

REQUIRED = ("jigubyeol", "doomescape", "roomlescape")


def test_config_lists_every_required_cafe() -> None:
    configured = {c.id for c in load_config().enabled_cafes}
    assert set(REQUIRED) <= configured


@pytest.mark.xfail(
    strict=True,
    reason="Stage 1 blocked: 세 사이트가 egress 정책으로 차단되어 fixture/파서 미확보",
)
@pytest.mark.parametrize("cafe_id", REQUIRED)
def test_required_cafe_has_registered_adapter(cafe_id: str) -> None:
    adapter_id = load_config().cafe(cafe_id).adapter_id
    assert adapter_id in registry
