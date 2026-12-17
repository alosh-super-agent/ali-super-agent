"""Google Cloud Storage read-only integration — public API of this package."""

from .client import (
    FORBIDDEN_OPS,
    READONLY_SCOPE,
    ReadOnlyViolationError,
    StorageReadOnly,
    build_service,
)

__all__ = [
    "FORBIDDEN_OPS",
    "READONLY_SCOPE",
    "ReadOnlyViolationError",
    "StorageReadOnly",
    "build_service",
]
