"""Hacker News read-only integration — public API of this package."""

from .client import (
    BASE_URL,
    DEFAULT_USER_AGENT,
    FORBIDDEN_ENDPOINTS,
    FORBIDDEN_METHODS,
    HackerNewsReadOnly,
    ReadOnlyViolationError,
    build_client,
    extract_title,
    extract_url,
    flatten_comments,
)

__all__ = [
    "BASE_URL",
    "DEFAULT_USER_AGENT",
    "FORBIDDEN_ENDPOINTS",
    "FORBIDDEN_METHODS",
    "HackerNewsReadOnly",
    "ReadOnlyViolationError",
    "build_client",
    "extract_title",
    "extract_url",
    "flatten_comments",
]
