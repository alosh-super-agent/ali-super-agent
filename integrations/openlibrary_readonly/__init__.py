"""Open Library read-only integration — public API of this package."""

from .client import (
    BASE_URL,
    DEFAULT_USER_AGENT,
    FORBIDDEN_ENDPOINTS,
    FORBIDDEN_METHODS,
    OpenLibraryReadOnly,
    ReadOnlyViolationError,
    build_client,
    extract_author_name,
    extract_book_keys,
    extract_titles,
    extract_work_author_names,
    extract_work_title,
)

__all__ = [
    "BASE_URL",
    "DEFAULT_USER_AGENT",
    "FORBIDDEN_ENDPOINTS",
    "FORBIDDEN_METHODS",
    "OpenLibraryReadOnly",
    "ReadOnlyViolationError",
    "build_client",
    "extract_author_name",
    "extract_book_keys",
    "extract_titles",
    "extract_work_author_names",
    "extract_work_title",
]
