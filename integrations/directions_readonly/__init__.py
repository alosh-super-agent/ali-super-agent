"""Google Maps Directions read-only integration — public API of this package."""

from .client import (
    ALLOWED_AVOID,
    ALLOWED_MODES,
    DIRECTIONS_URL,
    DISTANCE_MATRIX_URL,
    FORBIDDEN_OPS,
    DirectionsReadOnly,
    ReadOnlyViolationError,
    build_service,
    extract_matrix_summary,
    extract_route_summary,
)

__all__ = [
    "ALLOWED_AVOID",
    "ALLOWED_MODES",
    "DIRECTIONS_URL",
    "DISTANCE_MATRIX_URL",
    "FORBIDDEN_OPS",
    "DirectionsReadOnly",
    "ReadOnlyViolationError",
    "build_service",
    "extract_matrix_summary",
    "extract_route_summary",
]
