"""Google Custom Search read-only integration — public API of this package."""

from .client import (
    API_KEY_ENV,
    CX_ENV,
    FORBIDDEN_OPS,
    CustomSearchReadOnly,
    ReadOnlyViolationError,
    build_service,
    extract_links,
    extract_results,
    extract_titles,
)

__all__ = [
    "API_KEY_ENV",
    "CX_ENV",
    "FORBIDDEN_OPS",
    "CustomSearchReadOnly",
    "ReadOnlyViolationError",
    "build_service",
    "extract_links",
    "extract_results",
    "extract_titles",
]
