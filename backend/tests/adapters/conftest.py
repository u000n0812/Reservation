"""Fixtures for the adapter suite.

``adapter_under_test`` is the seam that makes the contract suite reusable: when a
real source is onboarded, it is added to this parametrisation and must pass the
same tests unchanged.
"""

from collections.abc import Callable
from datetime import date, time

import pytest

from app.adapters.base import CafeAdapter
from app.adapters.fake import FakeCafeAdapter, build_fake_source

#: Factories for every adapter the contract suite covers. Real adapters join this
#: list as they are implemented; none exist yet (SOURCE_CATALOG.md has no ACTIVE row).
ADAPTER_FACTORIES: dict[str, Callable[[], CafeAdapter]] = {
    "fake-default": lambda: build_fake_source("fake-default"),
    "fake-single-slot": lambda: build_fake_source(
        "fake-single-slot",
        dates=[date(2026, 10, 10)],
        start_times=[time(11, 0)],
    ),
}


@pytest.fixture(params=sorted(ADAPTER_FACTORIES), ids=sorted(ADAPTER_FACTORIES))
def adapter_under_test(request: pytest.FixtureRequest) -> CafeAdapter:
    return ADAPTER_FACTORIES[request.param]()


@pytest.fixture
def fake_source() -> FakeCafeAdapter:
    return build_fake_source("fake-cafe")


@pytest.fixture
def second_fake_source() -> FakeCafeAdapter:
    return build_fake_source("fake-cafe-2", base_url="https://fake-two.example.com")
