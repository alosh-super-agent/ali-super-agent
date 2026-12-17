"""OpenWeather read-only integration (TASK-026)."""

from .client import (
    BASE_URL,
    CURRENT_WEATHER_PATH,
    FORECAST_PATH,
    FORBIDDEN_ENDPOINTS,
    FORBIDDEN_METHODS,
    VALID_UNITS,
    ReadOnlyViolationError,
    WeatherApiError,
    WeatherConfigError,
    WeatherReadOnly,
    build_client,
    build_service,
    extract_forecast_summaries,
    extract_summary,
)

__all__ = [
    "BASE_URL",
    "CURRENT_WEATHER_PATH",
    "FORECAST_PATH",
    "FORBIDDEN_ENDPOINTS",
    "FORBIDDEN_METHODS",
    "VALID_UNITS",
    "ReadOnlyViolationError",
    "WeatherApiError",
    "WeatherConfigError",
    "WeatherReadOnly",
    "build_client",
    "build_service",
    "extract_forecast_summaries",
    "extract_summary",
]
