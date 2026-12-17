"""RSS/Atom feed reader — read-only integration, public API of this package."""

from .client import (
    ALLOWED_METHOD,
    DEFAULT_TIMEOUT,
    DEFAULT_USER_AGENT,
    FORBIDDEN_METHODS,
    FeedParseError,
    FeedReadOnly,
    ReadOnlyViolationError,
    build_transport,
    parse_feed,
)

__all__ = [
    "ALLOWED_METHOD",
    "DEFAULT_TIMEOUT",
    "DEFAULT_USER_AGENT",
    "FORBIDDEN_METHODS",
    "FeedParseError",
    "FeedReadOnly",
    "ReadOnlyViolationError",
    "build_transport",
    "parse_feed",
]
