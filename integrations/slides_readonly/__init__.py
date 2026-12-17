"""Google Slides read-only integration — public API of this package."""

from .client import (
    FORBIDDEN_OPS,
    READONLY_SCOPE,
    ReadOnlyViolationError,
    SlidesReadOnly,
    build_service,
    extract_text,
)

__all__ = [
    "FORBIDDEN_OPS",
    "READONLY_SCOPE",
    "ReadOnlyViolationError",
    "SlidesReadOnly",
    "build_service",
    "extract_text",
]
