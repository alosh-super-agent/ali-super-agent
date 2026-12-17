"""Google Analytics read-only integration — public API of this package."""

from .client import (
    FORBIDDEN_OPS,
    READONLY_SCOPE,
    AnalyticsReadOnly,
    ReadOnlyViolationError,
    build_admin_service,
    build_service,
)

__all__ = [
    "FORBIDDEN_OPS",
    "READONLY_SCOPE",
    "AnalyticsReadOnly",
    "ReadOnlyViolationError",
    "build_admin_service",
    "build_service",
]
