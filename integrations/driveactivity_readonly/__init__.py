"""Google Drive Activity read-only integration — public API of this package."""

from .client import (
    FORBIDDEN_OPS,
    READONLY_SCOPE,
    DriveActivityReadOnly,
    ReadOnlyViolationError,
    build_service,
    extract_activities,
)

__all__ = [
    "FORBIDDEN_OPS",
    "READONLY_SCOPE",
    "DriveActivityReadOnly",
    "ReadOnlyViolationError",
    "build_service",
    "extract_activities",
]
