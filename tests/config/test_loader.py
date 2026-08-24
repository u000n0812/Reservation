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
    assert {c.id for c in config.cafes} == {"jigubyeol", "doomescape"}


def test_required_cafes_have_the_agreed_names_and_regions() -> None:
    config = load_config()
    assert config.cafe("jigubyeol").name == "지구별방탈출"
    assert config.cafe("jigubyeol").region is Region.HONGDAE
    assert config.cafe("doomescape").name == "둠이스케이프"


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


def test_sweep_and_politeness_settings_are_configurable() -> None:
    settings = load_config().settings
    assert settings.hot_window_days == 3
    assert settings.sweep_batch_size == 3
    assert settings.min_host_interval_seconds == 1.0
    assert settings.max_concurrency_per_host == 2


def test_collector_planner_follows_the_configured_sweep() -> None:
    from escape_alert.adapters import registry
    from escape_alert.collect.collector import Collector

    config = load_config()
    collector = Collector(config=config, registry=registry, fetcher=None)  # type: ignore[arg-type]
    assert collector.planner is not None
    assert collector.planner.hot_window_days == config.settings.hot_window_days
    assert collector.planner.batch_size == config.settings.sweep_batch_size


def test_request_budget_for_the_real_config() -> None:
    from escape_alert.adapters import registry
    from escape_alert.collect.collector import Collector

    config = load_config()
    collector = Collector(config=config, registry=registry, fetcher=None)  # type: ignore[arg-type]
    budget = collector.requests_per_cycle(date(2026, 8, 26))
    # 카페 2곳 x 7날짜 x 2요청 = 28. 실측 약 38초/주기.
    assert budget == 28


def test_telegram_config_reads_from_environment() -> None:
    from escape_alert.config.loader import TelegramConfig

    config = TelegramConfig.from_env({"TELEGRAM_BOT_TOKEN": "123:abc", "TELEGRAM_CHAT_ID": "42"})
    assert config.configured is True
    assert config.bot_token == "123:abc"


def test_telegram_config_defaults_to_unconfigured() -> None:
    from escape_alert.config.loader import TelegramConfig

    assert TelegramConfig.from_env({}).configured is False


def test_telegram_config_partial_setup_is_not_configured() -> None:
    from escape_alert.config.loader import TelegramConfig

    assert TelegramConfig.from_env({"TELEGRAM_BOT_TOKEN": "x"}).configured is False


def test_load_config_picks_up_telegram_settings_from_env() -> None:
    config = load_config(env={"TELEGRAM_BOT_TOKEN": "123:abc", "TELEGRAM_CHAT_ID": "42"})
    assert config.telegram.configured is True
