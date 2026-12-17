"""Google Sheets read-only integration — public API of this package."""

from .client import (
    FORBIDDEN_OPS,
    READONLY_SCOPE,
    ReadOnlyViolationError,
    SheetsReadOnly,
    build_service,
    extract_sheet_names,
    values_to_records,
)

__all__ = [
    "FORBIDDEN_OPS",
    "READONLY_SCOPE",
    "ReadOnlyViolationError",
    "SheetsReadOnly",
    "build_service",
    "extract_sheet_names",
    "values_to_records",
]
