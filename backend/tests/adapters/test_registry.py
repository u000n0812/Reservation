"""The registry is explicit: sources are declared, never discovered."""

import pytest

from app.adapters.fake import build_fake_source
from app.adapters.registry import AdapterRegistry, registry


def test_register_and_get() -> None:
    local = AdapterRegistry()
    adapter = build_fake_source("fake-one")
    local.register(adapter)

    assert local.get("fake-one") is adapter
    assert "fake-one" in local
    assert len(local) == 1


def test_unknown_key_raises_with_guidance() -> None:
    local = AdapterRegistry()
    with pytest.raises(KeyError, match="SOURCE_CATALOG"):
        local.get("not-registered")


def test_duplicate_keys_are_rejected() -> None:
    local = AdapterRegistry()
    local.register(build_fake_source("fake-one"))

    with pytest.raises(ValueError, match="already registered"):
        local.register(build_fake_source("fake-one"))


def test_empty_key_is_rejected() -> None:
    local = AdapterRegistry()
    adapter = build_fake_source("")

    with pytest.raises(ValueError, match="non-empty"):
        local.register(adapter)


def test_all_returns_adapters_in_key_order() -> None:
    local = AdapterRegistry()
    local.register(build_fake_source("fake-b"))
    local.register(build_fake_source("fake-a"))

    assert [adapter.adapter_key for adapter in local.all()] == ["fake-a", "fake-b"]


def test_global_registry_has_no_real_source_yet() -> None:
    """No cafe has been onboarded, so nothing may be registered (SOURCE_CATALOG.md)."""
    assert registry.keys == []
