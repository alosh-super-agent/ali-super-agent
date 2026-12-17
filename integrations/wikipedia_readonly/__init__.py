"""Wikipedia read-only integration — public API of this package."""

from .client import (
    DEFAULT_USER_AGENT,
    FORBIDDEN_OPS,
    ReadOnlyViolationError,
    WikipediaReadOnly,
    build_client,
    extract_langlinks,
    extract_search_titles,
    extract_text,
)

__all__ = [
    "DEFAULT_USER_AGENT",
    "FORBIDDEN_OPS",
    "ReadOnlyViolationError",
    "WikipediaReadOnly",
    "build_client",
    "extract_langlinks",
    "extract_search_titles",
    "extract_text",
]
