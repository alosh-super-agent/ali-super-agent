"""Google Photos read-only integration — public API of this package."""

from .client import (
    FORBIDDEN_OPS,
    READONLY_SCOPE,
    PhotosReadOnly,
    ReadOnlyViolationError,
    build_service,
)

__all__ = [
    "FORBIDDEN_OPS",
    "READONLY_SCOPE",
    "PhotosReadOnly",
    "ReadOnlyViolationError",
    "build_service",
]
