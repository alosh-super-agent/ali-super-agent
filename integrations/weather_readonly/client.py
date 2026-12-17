"""OpenWeather read-only client.

Only two OpenWeather API endpoints are ever used, both plain HTTP GET:
- ``/data/2.5/weather`` — current weather for a city or coordinates
- ``/data/2.5/forecast`` — 5-day forecast (3-hour steps)

The client never writes, never subscribes, never changes any account
setting — OpenWeather's weather endpoints are read-only by nature, and
this module additionally enforces the boundary in one place: ``_call``
rejects any endpoint outside the allowed set and any method other
than GET, before any HTTP is sent.

The API key comes ONLY from the ``OPENWEATHER_API_KEY`` environment
variable (or an explicit ``api_key=`` argument at runtime). It is
never hardcoded, never written to any file, and never logged. The key
is sent to OpenWeather as the ``appid`` query parameter, which is how
the OpenWeather API authenticates — it is not stored anywhere by this
module. Without a key the client refuses to make any request
(``WeatherConfigError``). A free OpenWeather key is enough for both
endpoints; no payment is involved.

The transport is a plain ``urllib`` GET by default; tests (and callers
that need a different transport) inject a fake transport that records
every request.

No network is used by the tests: they use a fake transport only.
"""

from __future__ import annotations

import json
import os
import urllib.error
import urllib.parse
import urllib.request

BASE_URL = "https://api.openweathermap.org/data/2.5"

CURRENT_WEATHER_PATH = "/weather"
FORECAST_PATH = "/forecast"

# The only endpoints this module is allowed to call. Both are GET-only.
_ALLOWED_ENDPOINTS = frozenset({
    CURRENT_WEATHER_PATH,
    FORECAST_PATH,
})

# Endpoints that must never be called. Listed explicitly so a review
# can see the boundary, and so tests can assert the client never
# reaches them.
FORBIDDEN_ENDPOINTS = frozenset({
    "/onecall",
    "/onecall/timemachine",
    "/air_pollution",
    "/air_pollution/forecast",
    "/air_pollution/history",
    "/forecast/hourly",
    "/forecast/daily",
    "/forecast/climate",
    "/stations",
    "/stations/measurements",
})

# Methods that must never be used. The client only ever sends GET.
FORBIDDEN_METHODS = frozenset({
    "POST", "PUT", "PATCH", "DELETE", "HEAD", "OPTIONS",
})

VALID_UNITS = frozenset({"standard", "metric", "imperial"})

_API_KEY_ENV = "OPENWEATHER_API_KEY"


class ReadOnlyViolationError(RuntimeError):
    """Raised when code tries to use an endpoint or method outside the read-only set."""


class WeatherConfigError(RuntimeError):
    """Raised when the client is misconfigured (missing API key)."""


class WeatherApiError(RuntimeError):
    """Raised when OpenWeather answers with an error or an unreadable response."""


def _default_transport(method, url, headers, body):
    """Send one HTTP request with urllib and return (status, body_bytes)."""
    request = urllib.request.Request(
        url, data=body, headers=headers, method=method
    )
    try:
        with urllib.request.urlopen(request, timeout=30) as response:
            return response.status, response.read()
    except urllib.error.HTTPError as exc:
        return exc.code, exc.read()


class WeatherReadOnly:
    """Read-only view over OpenWeather current weather and forecasts.

    ``api_key`` defaults to the ``OPENWEATHER_API_KEY`` environment
    variable. Pass ``transport`` only to replace the HTTP layer
    (tests inject a fake that records requests); otherwise the client
    sends ``urllib`` GET requests to the OpenWeather API.
    """

    def __init__(self, api_key=None, transport=None):
        self._api_key = api_key if api_key is not None else os.environ.get(_API_KEY_ENV)
        self._transport = transport or _default_transport

    def _call(self, endpoint, params, method="GET"):
        """Validate and send one request to an allowed endpoint.

        The gate: the method must be GET, the endpoint must be in the
        allowed set, and an API key must be present — otherwise nothing
        is sent. Returns the parsed JSON response dict.
        """
        if method != "GET":
            raise ReadOnlyViolationError(
                "method %r is not allowed: this client only sends GET"
                % (method,)
            )
        if endpoint not in _ALLOWED_ENDPOINTS:
            raise ReadOnlyViolationError(
                "endpoint %r is not allowed: this client is read-only "
                "and only calls /weather and /forecast" % (endpoint,)
            )
        if not self._api_key:
            raise WeatherConfigError(
                "OPENWEATHER_API_KEY is not set. Create a free key at "
                "https://home.openweathermap.org/api_keys and export it as "
                "OPENWEATHER_API_KEY — never put it in a file."
            )
        query = dict(params or {})
        query["appid"] = self._api_key
        url = BASE_URL + endpoint + "?" + urllib.parse.urlencode(query)
        status, raw = self._transport("GET", url, {}, None)
        if status != 200:
            raise WeatherApiError(
                "OpenWeather request failed with HTTP %s: %s"
                % (status, raw.decode("utf-8", "replace")[:500])
            )
        try:
            return json.loads(raw.decode("utf-8"))
        except ValueError as exc:
            raise WeatherApiError("OpenWeather returned unreadable JSON") from exc

    def _location_params(self, city, lat, lon):
        if city:
            return {"q": city}
        if lat is not None and lon is not None:
            return {"lat": lat, "lon": lon}
        raise ValueError("pass city= or lat= and lon=")

    def _check_units(self, units):
        if units not in VALID_UNITS:
            raise ValueError(
                "units must be one of %s, got %r"
                % (sorted(VALID_UNITS), units)
            )

    def current_weather(self, city=None, lat=None, lon=None,
                        units="metric", lang=None):
        """Return the current weather for a city or coordinates.

        ``city`` is a name like ``"Damascus"`` (optionally
        ``"Damascus,SY"``); alternatively pass ``lat`` and ``lon``.
        ``units`` is ``"standard"`` (Kelvin), ``"metric"`` (Celsius,
        default) or ``"imperial"`` (Fahrenheit).
        """
        self._check_units(units)
        params = self._location_params(city, lat, lon)
        params["units"] = units
        if lang is not None:
            params["lang"] = lang
        return self._call(CURRENT_WEATHER_PATH, params)

    def current_summary(self, city=None, lat=None, lon=None,
                        units="metric", lang=None):
        """Return a short summary of the current weather.

        One ``/weather`` call, then local parsing — see
        ``extract_summary``. Returns a dict with city, temperature,
        feels-like temperature, description, humidity and wind speed.
        """
        payload = self.current_weather(
            city=city, lat=lat, lon=lon, units=units, lang=lang
        )
        return extract_summary(payload)

    def forecast(self, city=None, lat=None, lon=None,
                 units="metric", cnt=None, lang=None):
        """Return the 5-day forecast (3-hour steps) for a city or coordinates.

        ``cnt`` limits the number of forecast entries returned
        (OpenWeather allows 1..40). Same ``units`` as
        ``current_weather``.
        """
        self._check_units(units)
        if cnt is not None and not 1 <= cnt <= 40:
            raise ValueError("cnt must be between 1 and 40")
        params = self._location_params(city, lat, lon)
        params["units"] = units
        if cnt is not None:
            params["cnt"] = cnt
        if lang is not None:
            params["lang"] = lang
        return self._call(FORECAST_PATH, params)

    def forecast_summaries(self, city=None, lat=None, lon=None,
                           units="metric", cnt=None, lang=None):
        """Return short summaries of the forecast entries.

        One ``/forecast`` call, then local parsing — see
        ``extract_forecast_summaries``. Returns a list of dicts with
        time, temperature, description, humidity and wind speed.
        """
        payload = self.forecast(
            city=city, lat=lat, lon=lon, units=units, cnt=cnt, lang=lang
        )
        return extract_forecast_summaries(payload)


def extract_summary(payload):
    """Extract a short summary from a current-weather response.

    Pure local parsing of the response dict — no I/O. Returns a dict
    with city, temperature, feels-like temperature, description,
    humidity and wind speed (missing fields become ``None``).
    """
    payload = payload or {}
    main = payload.get("main") or {}
    weather = (payload.get("weather") or [{}])[0] or {}
    wind = payload.get("wind") or {}
    return {
        "city": payload.get("name"),
        "temperature": main.get("temp"),
        "feels_like": main.get("feels_like"),
        "description": weather.get("description"),
        "humidity": main.get("humidity"),
        "wind_speed": wind.get("speed"),
    }


def extract_forecast_summaries(payload):
    """Extract short summaries from a forecast response.

    Pure local parsing of the response dict — no I/O. Returns a list
    of dicts, one per forecast entry, with time, temperature,
    description, humidity and wind speed.
    """
    summaries = []
    for entry in (payload or {}).get("list", []) or []:
        main = entry.get("main") or {}
        weather = (entry.get("weather") or [{}])[0] or {}
        wind = entry.get("wind") or {}
        summaries.append({
            "time": entry.get("dt_txt"),
            "temperature": main.get("temp"),
            "feels_like": main.get("feels_like"),
            "description": weather.get("description"),
            "humidity": main.get("humidity"),
            "wind_speed": wind.get("speed"),
        })
    return summaries


def build_service(api_key=None):
    """Build a WeatherReadOnly client with the key from the environment by default.

    The key is read from ``OPENWEATHER_API_KEY`` at call time; pass
    ``api_key=`` explicitly only when the caller already holds it in
    memory (e.g. from a secure vault). The key is never stored
    anywhere by this module.
    """
    return WeatherReadOnly(api_key=api_key)


# Alias matching the Groq client naming, for callers that prefer it.
build_client = build_service
