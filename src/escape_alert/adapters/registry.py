"""어댑터 레지스트리.

카페를 늘릴 때 기존 카페에 영향을 주지 않도록, 사이트별 로직은 어댑터 하나로 격리하고
조회는 ``site_id`` 문자열로만 한다.
"""

from __future__ import annotations

from escape_alert.adapters.base import SiteAdapter


class DuplicateAdapterError(ValueError):
    """같은 site_id 로 두 번 등록한 경우."""


class UnknownAdapterError(KeyError):
    """등록되지 않은 site_id 를 조회한 경우."""

    def __init__(self, site_id: str, known: list[str]) -> None:
        super().__init__(site_id)
        self.site_id = site_id
        self.known = known

    def __str__(self) -> str:
        return f"unknown adapter {self.site_id!r}; registered: {sorted(self.known)}"


class AdapterRegistry:
    def __init__(self) -> None:
        self._adapters: dict[str, SiteAdapter] = {}

    def register(self, adapter: SiteAdapter) -> SiteAdapter:
        site_id = adapter.site_id
        if not site_id:
            raise ValueError("adapter.site_id must not be empty")
        if site_id in self._adapters:
            raise DuplicateAdapterError(f"adapter already registered: {site_id!r}")
        self._adapters[site_id] = adapter
        return adapter

    def get(self, site_id: str) -> SiteAdapter:
        try:
            return self._adapters[site_id]
        except KeyError:
            raise UnknownAdapterError(site_id, list(self._adapters)) from None

    def ids(self) -> list[str]:
        return sorted(self._adapters)

    def all(self) -> list[SiteAdapter]:
        return [self._adapters[k] for k in self.ids()]

    def __contains__(self, site_id: object) -> bool:
        return site_id in self._adapters

    def __len__(self) -> int:
        return len(self._adapters)


registry = AdapterRegistry()
"""프로세스 전역 기본 레지스트리."""
