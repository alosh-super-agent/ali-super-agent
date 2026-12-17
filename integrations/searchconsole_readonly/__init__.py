"""Google Search Console read-only integration — public API of this package."""

from .client import (
    FORBIDDEN_OPS,
    READONLY_SCOPE,
    ReadOnlyViolationError,
    SearchConsoleReadOnly,
    build_service,
    extract_top_queries,
)

__all__ = [
    "FORBIDDEN_OPS",
    "READONLY_SCOPE",
    "ReadOnlyViolationError",
    "SearchConsoleReadOnly",
    "build_service",
    "extract_top_queries",
]
