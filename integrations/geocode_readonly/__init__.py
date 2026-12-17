"""OpenStreetMap Nominatim read-only integration — public API of this package."""

from .client import (
    BASE_URL,
    DEFAULT_USER_AGENT,
    FORBIDDEN_ENDPOINTS,
    FORBIDDEN_METHODS,
    MIN_INTERVAL_SECONDS,
    GeocodeReadOnly,
    ReadOnlyViolationError,
    build_client,
    extract_coordinates,
    extract_display_name,
)

__all__ = [
    "BASE_URL",
    "DEFAULT_USER_AGENT",
    "FORBIDDEN_ENDPOINTS",
    "FORBIDDEN_METHODS",
    "MIN_INTERVAL_SECONDS",
    "GeocodeReadOnly",
    "ReadOnlyViolationError",
    "build_client",
    "extract_coordinates",
    "extract_display_name",
]
