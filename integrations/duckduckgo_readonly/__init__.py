"""DuckDuckGo Instant Answer read-only integration — public API of this package."""

from .client import (
    BASE_URL,
    DEFAULT_USER_AGENT,
    FORBIDDEN_METHODS,
    DuckDuckGoReadOnly,
    ReadOnlyViolationError,
    build_client,
    extract_abstract,
    extract_answer,
    extract_related_topics,
)

__all__ = [
    "BASE_URL",
    "DEFAULT_USER_AGENT",
    "FORBIDDEN_METHODS",
    "DuckDuckGoReadOnly",
    "ReadOnlyViolationError",
    "build_client",
    "extract_abstract",
    "extract_answer",
    "extract_related_topics",
]
