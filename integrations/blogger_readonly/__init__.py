"""Blogger read-only integration — public API of this package."""

from .client import (
    FORBIDDEN_OPS,
    READONLY_SCOPE,
    BloggerReadOnly,
    ReadOnlyViolationError,
    build_service,
    extract_text,
)

__all__ = [
    "FORBIDDEN_OPS",
    "READONLY_SCOPE",
    "BloggerReadOnly",
    "ReadOnlyViolationError",
    "build_service",
    "extract_text",
]
