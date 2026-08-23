"""새 카페 추가 도우미 스크립트.

`scripts/add_cafe.py` 는 사용자가 카페를 늘릴 때 가장 먼저 쓰는 도구이므로,
"기존 어댑터를 알아본다"와 "모르는 사이트는 셀렉터를 추정한다"를 모두 검증한다.
"""

from __future__ import annotations

import importlib.util
import sys
from datetime import date
from pathlib import Path
from types import ModuleType

import pytest
from bs4 import BeautifulSoup
from tests.conftest import fixture_bytes, fixture_response

from escape_alert.domain.models import Cafe, Region

TARGET = date(2026, 8, 24)


def load_script() -> ModuleType:
    path = Path(__file__).resolve().parents[2] / "scripts" / "add_cafe.py"
    spec = importlib.util.spec_from_file_location("add_cafe", path)
    assert spec and spec.loader
    module = importlib.util.module_from_spec(spec)
    sys.modules["add_cafe"] = module
    spec.loader.exec_module(module)
    return module


add_cafe = load_script()


def probe_cafe(cafe_id: str = "probe") -> Cafe:
    return Cafe(
        id=cafe_id,
        name="probe",
        region=Region.OTHER,
        base_url="https://example.test/",
        adapter_id="probe",
    )


def soup_for(site: str, name: str) -> BeautifulSoup:
    return BeautifulSoup(fixture_bytes(site, name).decode("utf-8", "replace"), "lxml")


def test_recognises_a_site_served_by_an_existing_adapter() -> None:
    # 둠이스케이프 원문을 주면 revmake 를 골라야 한다. 그러면 설정만 추가하면 된다.
    found = add_cafe.probe_known_adapters(
        probe_cafe(), fixture_response("revmake", "doomescape-1-live", label="1"), TARGET
    )
    assert found == "revmake"


def test_recognises_the_earthstar_platform() -> None:
    found = add_cafe.probe_known_adapters(
        probe_cafe(), fixture_response("earthstar", "jigubyeol-2-live", label="2"), TARGET
    )
    assert found == "earthstar"


def test_unknown_site_is_not_matched_to_an_existing_adapter() -> None:
    found = add_cafe.probe_known_adapters(
        probe_cafe(), fixture_response("declarative", "generic", label="1"), TARGET
    )
    assert found is None


def test_guessed_selectors_actually_parse_the_unknown_site() -> None:
    # 추정이 그럴듯한 문자열을 내놓는 데 그치면 쓸모가 없다.
    # 추정한 셀렉터를 그대로 declarative 어댑터에 넣어 슬롯이 나오는지까지 확인한다.
    from escape_alert.adapters.declarative import DeclarativeAdapter
    from escape_alert.domain.models import SlotStatus

    guess = add_cafe.guess_selectors(soup_for("declarative", "generic"))
    assert guess["theme_selector"]
    assert guess["slot_selector"]

    cafe = Cafe.model_validate(
        {
            "id": "guessed",
            "name": "추정",
            "region": Region.OTHER,
            "base_url": "https://example.test/",
            "adapter_id": "declarative",
            "options": guess,
        }
    )
    result = DeclarativeAdapter().parse(
        cafe, [fixture_response("declarative", "generic", label="1")], TARGET
    )
    assert len(result.slots) == 5
    assert result.by_status(SlotStatus.AVAILABLE)
    assert result.by_status(SlotStatus.SOLD_OUT)


def test_guess_returns_empty_for_a_page_with_no_slots() -> None:
    assert add_cafe.guess_selectors(soup_for("declarative", "no-match")) == {}


def test_rendered_yaml_is_loadable_and_produces_requests() -> None:
    import yaml

    from escape_alert.adapters import registry

    guess = add_cafe.guess_selectors(soup_for("declarative", "generic"))
    block = add_cafe.render_yaml(
        cafe_id="somecafe",
        name="어떤방탈출",
        region="gangnam",
        base_url="https://example.test/",
        adapter_id="declarative",
        path="/reservation",
        params={"date": "2026-08-24"},
        guess=guess,
    )
    entry = yaml.safe_load(block)[0]
    entry["options"]["branches"] = ["1"]
    cafe = Cafe.model_validate(entry)
    specs = registry.get(cafe.adapter_id).target_requests(cafe, TARGET)
    assert specs[0].params_dict() == {"date": "2026-08-24"}


@pytest.mark.parametrize(
    ("value", "expected"),
    [("2026-08-24", True), ("20260824", True), ("2026.08.24", True), ("1", False), ("", False)],
)
def test_date_like_params_become_placeholders(value: str, expected: bool) -> None:
    assert add_cafe._looks_like_date(value) is expected
