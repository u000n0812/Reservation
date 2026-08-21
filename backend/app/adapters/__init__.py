"""Source adapter framework.

Site-specific code lives behind ``CafeAdapter``; core monitoring sees only the DTOs
and the six normalised statuses (ARCHITECTURE.md 3).
"""

from app.adapters.base import (
    AvailabilityResult,
    CafeAdapter,
    HealthCheckResult,
    ProgramInfo,
    ProviderAdapter,
    SessionInfo,
)
from app.adapters.errors import (
    SourceError,
    SourceParseError,
    SourceRateLimitedError,
    SourceUnavailableError,
)
from app.adapters.isolation import (
    gather_availability,
    gather_health,
    resolve_availability,
    safe_get_availability,
    safe_health_check,
    safe_verify_bookable,
)
from app.adapters.registry import AdapterRegistry, registry

__all__ = [
    "AdapterRegistry",
    "AvailabilityResult",
    "CafeAdapter",
    "HealthCheckResult",
    "ProgramInfo",
    "ProviderAdapter",
    "SessionInfo",
    "SourceError",
    "SourceParseError",
    "SourceRateLimitedError",
    "SourceUnavailableError",
    "gather_availability",
    "gather_health",
    "registry",
    "resolve_availability",
    "safe_get_availability",
    "safe_health_check",
    "safe_verify_bookable",
]
