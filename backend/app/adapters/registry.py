"""Explicit adapter registry.

Sources are registered by hand, never discovered by scanning: the supported set is
the one written down in SOURCE_CATALOG.md (PROJECT_RULES.md 5).
"""

from app.adapters.base import CafeAdapter


class AdapterRegistry:
    """Maps ``adapter_key`` to the adapter instance serving that cafe."""

    def __init__(self) -> None:
        self._adapters: dict[str, CafeAdapter] = {}

    def register(self, adapter: CafeAdapter) -> None:
        key = adapter.adapter_key
        if not key:
            raise ValueError("adapter_key must be a non-empty string")
        if key in self._adapters:
            raise ValueError(f"adapter_key is already registered: {key}")
        self._adapters[key] = adapter

    def get(self, adapter_key: str) -> CafeAdapter:
        try:
            return self._adapters[adapter_key]
        except KeyError:
            raise KeyError(
                f"no adapter registered for {adapter_key!r}; "
                "sources must be declared in SOURCE_CATALOG.md and registered explicitly"
            ) from None

    def __contains__(self, adapter_key: object) -> bool:
        return adapter_key in self._adapters

    def __len__(self) -> int:
        return len(self._adapters)

    @property
    def keys(self) -> list[str]:
        return sorted(self._adapters)

    def all(self) -> list[CafeAdapter]:
        return [self._adapters[key] for key in self.keys]


#: Process-wide registry. Still empty: no real source has been onboarded yet
#: (SOURCE_CATALOG.md lists only RESEARCH entries).
registry = AdapterRegistry()
