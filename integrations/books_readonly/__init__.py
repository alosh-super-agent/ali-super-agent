"""Google Books read-only integration — public API of this package."""

from .client import (
    FORBIDDEN_OPS,
    FORBIDDEN_RESOURCES,
    BooksReadOnly,
    ReadOnlyViolationError,
    build_service,
    extract_volume_info,
    volume_titles,
)

__all__ = [
    "FORBIDDEN_OPS",
    "FORBIDDEN_RESOURCES",
    "BooksReadOnly",
    "ReadOnlyViolationError",
    "build_service",
    "extract_volume_info",
    "volume_titles",
]
