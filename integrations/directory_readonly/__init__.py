"""Google Admin SDK Directory read-only integration — public API of this package."""

from .client import (
    GROUP_READONLY_SCOPE,
    FORBIDDEN_OPS,
    READONLY_SCOPES,
    USER_READONLY_SCOPE,
    DirectoryReadOnly,
    ReadOnlyViolationError,
    build_service,
)

__all__ = [
    "GROUP_READONLY_SCOPE",
    "FORBIDDEN_OPS",
    "READONLY_SCOPES",
    "USER_READONLY_SCOPE",
    "DirectoryReadOnly",
    "ReadOnlyViolationError",
    "build_service",
]
