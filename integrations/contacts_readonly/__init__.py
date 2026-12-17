"""Google Contacts read-only integration — public API of this package."""

from .client import (
    FORBIDDEN_OPS,
    READONLY_SCOPE,
    ContactsReadOnly,
    ReadOnlyViolationError,
    build_service,
    person_display_name,
)

__all__ = [
    "FORBIDDEN_OPS",
    "READONLY_SCOPE",
    "ContactsReadOnly",
    "ReadOnlyViolationError",
    "build_service",
    "person_display_name",
]
