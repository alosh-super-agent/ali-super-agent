"""Google Docs read-only integration — public API of this package."""

from .client import (
    DOCS_MIME_TYPE,
    DRIVE_READONLY_SCOPE,
    FORBIDDEN_OPS,
    READONLY_SCOPE,
    DocsReadOnly,
    ReadOnlyViolationError,
    build_drive_service,
    build_service,
    extract_text,
)

__all__ = [
    "DOCS_MIME_TYPE",
    "DRIVE_READONLY_SCOPE",
    "FORBIDDEN_OPS",
    "READONLY_SCOPE",
    "DocsReadOnly",
    "ReadOnlyViolationError",
    "build_drive_service",
    "build_service",
    "extract_text",
]
