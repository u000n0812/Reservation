"""Core-side safety wrappers around adapter calls.

Two guarantees, both required by REQUIREMENTS.md and enforced here rather than
trusted to each adapter:

1. A failed lookup becomes ``ERROR`` — never ``SOLD_OUT`` (3.1). Any exception an
   adapter raises, including a bug rather than a ``SourceError``, is contained.
2. One failing source never disturbs another (7). Calls are gathered so that an
   exception in one adapter cannot cancel or fail its siblings.

This module is site-agnostic: it knows the adapter contract and nothing else.
"""

import asyncio
import logging
from collections.abc import Sequence

from app.adapters.base import (
    AvailabilityResult,
    CafeAdapter,
    HealthCheckResult,
    SessionInfo,
)
from app.core.time import now_utc
from app.models.enums import AvailabilityStatus

logger = logging.getLogger(__name__)


def _describe(exc: BaseException) -> str:
    """Short, safe description of a failure. Never includes adapter internals."""
    return f"{type(exc).__name__}: {exc}"


async def safe_get_availability(
    adapter: CafeAdapter, session: SessionInfo
) -> AvailabilityResult:
    """``adapter.get_availability`` that reports failures as ERROR instead of raising."""
    try:
        result = await adapter.get_availability(session)
    except asyncio.CancelledError:
        raise
    except Exception as exc:
        logger.warning(
            "availability lookup failed for source %s: %s", adapter.adapter_key, _describe(exc)
        )
        return AvailabilityResult.error(detail=_describe(exc))

    if not isinstance(result, AvailabilityResult):
        logger.error(
            "source %s returned %s instead of AvailabilityResult",
            adapter.adapter_key,
            type(result).__name__,
        )
        return AvailabilityResult.error(detail="adapter returned a non-conforming result")
    return result


async def safe_verify_bookable(adapter: CafeAdapter, session: SessionInfo) -> bool | None:
    """Re-check bookability. Returns ``None`` when the check itself failed."""
    try:
        return bool(await adapter.verify_bookable(session))
    except asyncio.CancelledError:
        raise
    except Exception as exc:
        logger.warning(
            "bookability check failed for source %s: %s", adapter.adapter_key, _describe(exc)
        )
        return None


async def resolve_availability(adapter: CafeAdapter, session: SessionInfo) -> AvailabilityResult:
    """The status core acts on, after the mandatory re-verification step.

    A listing claiming a free slot is only promoted to ``AVAILABLE`` once
    ``verify_bookable`` confirms it (REQUIREMENTS.md 3.2). If verification says no,
    the result is ``UNKNOWN``, not ``SOLD_OUT`` — a contradicted listing is not
    evidence that the slot is full, and ``UNKNOWN`` leaves any open episode intact.
    If verification itself fails, the result is ``ERROR``.
    """
    observed = await safe_get_availability(adapter, session)
    if observed.status is not AvailabilityStatus.AVAILABLE:
        return observed

    verified = await safe_verify_bookable(adapter, session)
    if verified is True:
        return observed
    if verified is None:
        return AvailabilityResult(
            status=AvailabilityStatus.ERROR,
            observed_at=observed.observed_at,
            detail="availability reported AVAILABLE but verification failed",
        )
    return AvailabilityResult(
        status=AvailabilityStatus.UNKNOWN,
        observed_at=observed.observed_at,
        detail="availability reported AVAILABLE but the slot was not bookable",
    )


async def safe_health_check(adapter: CafeAdapter) -> HealthCheckResult:
    """``adapter.health_check`` that reports failures as unhealthy instead of raising."""
    try:
        result = await adapter.health_check()
    except asyncio.CancelledError:
        raise
    except Exception as exc:
        logger.warning("health check failed for source %s: %s", adapter.adapter_key, _describe(exc))
        return HealthCheckResult(healthy=False, checked_at=now_utc(), detail=_describe(exc))

    if not isinstance(result, HealthCheckResult):
        return HealthCheckResult(
            healthy=False,
            checked_at=now_utc(),
            detail="adapter returned a non-conforming health result",
        )
    return result


async def gather_availability(
    calls: Sequence[tuple[CafeAdapter, SessionInfo]],
) -> list[AvailabilityResult]:
    """Resolve many (adapter, session) pairs concurrently, isolated from each other.

    Results are returned in the order the calls were given. One source failing —
    or hanging up with an unexpected exception — leaves the others untouched.
    """
    results = await asyncio.gather(
        *(resolve_availability(adapter, session) for adapter, session in calls),
        return_exceptions=True,
    )

    resolved: list[AvailabilityResult] = []
    for (adapter, _session), result in zip(calls, results, strict=True):
        if isinstance(result, AvailabilityResult):
            resolved.append(result)
            continue
        # Defensive: resolve_availability already contains adapter failures, so
        # reaching here means the framework itself misbehaved.
        logger.error("isolation failure for source %s: %s", adapter.adapter_key, result)
        resolved.append(AvailabilityResult.error(detail=_describe(result)))
    return resolved


async def gather_health(adapters: Sequence[CafeAdapter]) -> list[HealthCheckResult]:
    """Health-check many sources concurrently, isolated from each other."""
    results = await asyncio.gather(
        *(safe_health_check(adapter) for adapter in adapters), return_exceptions=True
    )

    resolved: list[HealthCheckResult] = []
    for adapter, result in zip(adapters, results, strict=True):
        if isinstance(result, HealthCheckResult):
            resolved.append(result)
            continue
        logger.error("isolation failure for source %s: %s", adapter.adapter_key, result)
        resolved.append(
            HealthCheckResult(healthy=False, checked_at=now_utc(), detail=_describe(result))
        )
    return resolved
