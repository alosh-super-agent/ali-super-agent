"""YouTube Data API read-only integration — public API of this package."""

from .client import (
    FORBIDDEN_OPS,
    READONLY_SCOPE,
    ReadOnlyViolationError,
    YouTubeReadOnly,
    build_service,
    extract_titles,
)

__all__ = [
    "FORBIDDEN_OPS",
    "READONLY_SCOPE",
    "ReadOnlyViolationError",
    "YouTubeReadOnly",
    "build_service",
    "extract_titles",
]
