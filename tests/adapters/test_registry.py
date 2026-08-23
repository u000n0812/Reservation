"""T7 — 어댑터 레지스트리."""

from __future__ import annotations

import pytest
from tests.adapters.fake_site import FakeGridAdapter

from escape_alert.adapters.base import SiteAdapter
from escape_alert.adapters.registry import (
    AdapterRegistry,
    DuplicateAdapterError,
    UnknownAdapterError,
)


def test_register_and_get() -> None:
    registry = AdapterRegistry()
    adapter = registry.register(FakeGridAdapter())
    assert registry.get("fake_grid") is adapter
    assert "fake_grid" in registry
    assert registry.ids() == ["fake_grid"]
    assert len(registry) == 1


def test_duplicate_registration_is_rejected() -> None:
    registry = AdapterRegistry()
    registry.register(FakeGridAdapter())
    with pytest.raises(DuplicateAdapterError):
        registry.register(FakeGridAdapter())


def test_unknown_site_id_raises_with_helpful_message() -> None:
    registry = AdapterRegistry()
    registry.register(FakeGridAdapter())
    with pytest.raises(UnknownAdapterError) as excinfo:
        registry.get("nope")
    assert "nope" in str(excinfo.value)
    assert "fake_grid" in str(excinfo.value)


def test_empty_site_id_is_rejected() -> None:
    class Nameless(FakeGridAdapter):
        site_id = ""

    with pytest.raises(ValueError, match="site_id"):
        AdapterRegistry().register(Nameless())


def test_all_returns_adapters_sorted_by_id() -> None:
    class Other(FakeGridAdapter):
        site_id = "aaa"

    registry = AdapterRegistry()
    registry.register(FakeGridAdapter())
    registry.register(Other())
    assert [a.site_id for a in registry.all()] == ["aaa", "fake_grid"]


def test_fake_adapter_satisfies_the_protocol() -> None:
    assert isinstance(FakeGridAdapter(), SiteAdapter)
