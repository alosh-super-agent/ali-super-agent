"""Google Calendar read-only integration — public API of this package."""

from .client import (
    FORBIDDEN_OPS,
    READONLY_SCOPE,
    CalendarReadOnly,
    ReadOnlyViolationError,
    build_service,
)

__all__ = [
    "FORBIDDEN_OPS",
    "READONLY_SCOPE",
    "CalendarReadOnly",
    "ReadOnlyViolationError",
    "build_service",
]
