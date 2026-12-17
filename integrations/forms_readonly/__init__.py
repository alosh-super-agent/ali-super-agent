"""Google Forms read-only integration — public API of this package."""

from .client import (
    FORBIDDEN_OPS,
    READONLY_SCOPE,
    RESPONSES_READONLY_SCOPE,
    FormsReadOnly,
    ReadOnlyViolationError,
    build_service,
)

__all__ = [
    "FORBIDDEN_OPS",
    "READONLY_SCOPE",
    "RESPONSES_READONLY_SCOPE",
    "FormsReadOnly",
    "ReadOnlyViolationError",
    "build_service",
]
