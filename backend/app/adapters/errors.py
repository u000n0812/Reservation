"""Errors raised by source adapters.

Every one of these means "this lookup did not succeed", never "there are no seats".
Core maps them to ``AvailabilityStatus.ERROR`` — never to ``SOLD_OUT``
(REQUIREMENTS.md 3.1).
"""


class SourceError(Exception):
    """Base class for any failure originating inside a source adapter."""


class SourceUnavailableError(SourceError):
    """The source could not be reached: connection failure, timeout, 5xx."""


class SourceParseError(SourceError):
    """The source responded, but its payload could not be interpreted."""


class SourceRateLimitedError(SourceError):
    """The source asked us to slow down. Never worked around, only respected."""

    def __init__(self, message: str = "rate limited", retry_after_seconds: float | None = None):
        super().__init__(message)
        self.retry_after_seconds = retry_after_seconds
