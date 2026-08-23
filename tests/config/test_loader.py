"""카페 레지스트리 로딩."""

from __future__ import annotations

from datetime import date
from pathlib import Path

import pytest
from pydantic import ValidationError

from escape_alert.config.loader import DEFAULT_CONFIG_PATH, AppConfig, Settings, load_config
from escape_alert.domain.models import Region


def test_default_config_file_loads() -> None:
    config = load_config()
    assert {c.id for c in config.cafes} == {"jigubyeol", "doomescape", "roomlescape"}


def test_required_cafes_have_the_agreed_names_and_regions() -> None:
    config = load_config()
    assert config.cafe("jigubyeol").name == "지구별방탈출"
    assert config.cafe("doomescape").name == "둠이스케이프"
    assert config.cafe("roomlescape").name == "룸엘이스케이프"
    assert config.cafe("roomlescape").region is Region.HONGDAE


def test_agreed_settings() -> None:
    settings = load_config().settings
    assert settings.lookahead_days == 30
    assert settings.poll_interval_seconds == 30


def test_date_range_covers_today_through_one_month() -> None:
    settings = Settings(lookahead_days=30)
    days = settings.date_range(date(2026, 8, 23))
    assert days[0] == date(2026, 8, 23)
    assert days[-1] == date(2026, 9, 22)
    assert len(days) == 31


def test_enabled_cafes_filters_disabled() -> None:
    config = AppConfig.model_validate(
        {
            "cafes": [
                {
                    "id": "a",
                    "name": "A",
                    "region": "gangnam",
                    "base_url": "https://a.test/",
                    "adapter_id": "a",
                    "enabled": False,
                },
                {
                    "id": "b",
                    "name": "B",
                    "region": "hongdae",
                    "base_url": "https://b.test/",
                    "adapter_id": "b",
                },
            ]
        }
    )
    assert [c.id for c in config.enabled_cafes] == ["b"]


def test_duplicate_cafe_id_is_rejected() -> None:
    entry = {
        "id": "a",
        "name": "A",
        "region": "gangnam",
        "base_url": "https://a.test/",
        "adapter_id": "a",
    }
    with pytest.raises(ValidationError, match="duplicate cafe id"):
        AppConfig.model_validate({"cafes": [entry, entry]})


def test_unknown_cafe_lookup_raises() -> None:
    with pytest.raises(KeyError):
        load_config().cafe("nope")


def test_poll_interval_floor_is_enforced() -> None:
    with pytest.raises(ValidationError):
        Settings(poll_interval_seconds=1)


def test_unknown_settings_key_is_rejected() -> None:
    with pytest.raises(ValidationError):
        AppConfig.model_validate({"settings": {"oops": 1}})


def test_non_mapping_config_is_rejected(tmp_path: Path) -> None:
    bad = tmp_path / "bad.yaml"
    bad.write_text("- just\n- a list\n", encoding="utf-8")
    with pytest.raises(ValueError, match="must be a mapping"):
        load_config(bad)


def test_default_config_path_points_at_the_repo_file() -> None:
    assert DEFAULT_CONFIG_PATH.name == "cafes.yaml"
    assert DEFAULT_CONFIG_PATH.exists()
