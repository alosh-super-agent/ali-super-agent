"""OpenStreetMap Nominatim read-only client.

Only two Nominatim endpoints are ever used, both with HTTP GET:
- ``/search`` — forward geocoding (place name -> coordinates)
- ``/reverse`` — reverse geocoding (coordinates -> place)

The client never writes anything: Nominatim is a read-only service
anyway, but the boundary is enforced here in one place: ``_call``
rejects any (endpoint, method) pair that is not in ``_ALLOWED`` before
anything reaches the network.

Usage policy (https://operations.osmfoundation.org/policies/nominatim/):
- a descriptive ``User-Agent`` header is sent on every request
- at most 1 request per second (``MIN_INTERVAL_SECONDS``); the client
  sleeps between requests when they come too close together
- no API key is needed and none is used; no bulk / heavy usage

The client talks to Nominatim through a *transport* object that the
caller injects (an object with a ``get(url, headers)`` method returning
a response with ``.status`` and ``.read()``, or a plain callable with
the same signature). The default transport uses ``urllib`` from the
standard library only. Tests use a fake transport that records every
call — no network, no real service.

No credentials, tokens or passwords live in this repository. There is
nothing secret to supply: Nominatim needs no key at all.
"""

from __future__ import annotations

import json
import time
import urllib.parse
import urllib.request

BASE_URL = "https://nominatim.openstreetmap.org"

# Descriptive User-Agent, as the Nominatim usage policy requires.
DEFAULT_USER_AGENT = (
    "ali-super-agent/0.1 (read-only geocoding; "
    "contact: alosh-super-agent)"
)

# Nominatim usage policy: at most 1 request per second.
MIN_INTERVAL_SECONDS = 1.0

# The only (endpoint, method) pairs this module is allowed to use.
_ALLOWED = frozenset({
    ("search", "GET"),
    ("reverse", "GET"),
})

# HTTP methods and endpoints that must never be used. Listed explicitly
# so a review can see the boundary, and so tests can assert the client
# never reaches them.
FORBIDDEN_METHODS = frozenset({
    "POST", "PUT", "DELETE", "PATCH", "HEAD", "OPTIONS",
})

FORBIDDEN_ENDPOINTS = frozenset({
    "lookup", "details", "status", "search/add", "reverse/add",
})


class ReadOnlyViolationError(RuntimeError):
    """Raised when code tries to use a geocoding operation outside the read-only set."""


class _UrllibTransport:
    """Default transport: plain GET requests with urllib (stdlib only)."""

    def get(self, url, headers):
        request = urllib.request.Request(url, headers=headers, method="GET")
        with urllib.request.urlopen(request, timeout=30) as response:
            return response.status, response.read()


class GeocodeReadOnly:
    """Read-only view over OpenStreetMap Nominatim geocoding.

    ``transport`` is an object with a ``get(url, headers)`` method (or a
    plain callable with that signature) returning ``(status, body_bytes)``.
    Pass nothing for real use — the default urllib transport is used.
    In tests pass a fake that records every call.

    ``min_interval`` enforces the Nominatim rate limit (default 1s).
    ``clock`` and ``sleep`` are injectable only so tests can control
    time; production code leaves them at ``time.monotonic``/``time.sleep``.
    """

    def __init__(self, transport=None, user_agent=None,
                 min_interval=MIN_INTERVAL_SECONDS,
                 clock=None, sleep=None):
        self._transport = transport if transport is not None else _UrllibTransport()
        self._user_agent = user_agent or DEFAULT_USER_AGENT
        self._min_interval = float(min_interval)
        self._clock = clock or time.monotonic
        self._sleep = sleep or time.sleep
        self._last_call_at = None

    def _call(self, endpoint, method, params):
        if (endpoint, method) not in _ALLOWED:
            raise ReadOnlyViolationError(
                "operation %r %r is not allowed: this client is read-only "
                "(only GET /search and GET /reverse)" % (method, endpoint)
            )
        self._respect_rate_limit()
        query = urllib.parse.urlencode(params)
        url = "%s/%s?%s" % (BASE_URL, endpoint, query)
        headers = {"User-Agent": self._user_agent}
        if callable(getattr(self._transport, "get", None)):
            status, body = self._transport.get(url, headers)
        else:  # plain callable transport
            status, body = self._transport(url, headers)
        if status != 200:
            raise RuntimeError(
                "Nominatim %s request failed with HTTP %s" % (endpoint, status)
            )
        return json.loads(body.decode("utf-8"))

    def _respect_rate_limit(self):
        now = self._clock()
        if self._last_call_at is not None:
            elapsed = now - self._last_call_at
            if elapsed < self._min_interval:
                self._sleep(self._min_interval - elapsed)
        self._last_call_at = self._clock()

    def search(self, query, limit=5, addressdetails=False, extratags=False):
        """Forward geocode: place name -> list of matching places.

        Returns the Nominatim ``/search`` JSON list (each item has at
        least ``display_name``, ``lat`` and ``lon``). ``limit`` must be
        at least 1.
        """
        if not query or not str(query).strip():
            raise ValueError("query must not be empty")
        if limit < 1:
            raise ValueError("limit must be at least 1")
        params = {
            "q": str(query),
            "format": "jsonv2",
            "limit": str(limit),
        }
        if addressdetails:
            params["addressdetails"] = "1"
        if extratags:
            params["extratags"] = "1"
        return self._call("search", "GET", params)

    def reverse(self, lat, lon, zoom=18):
        """Reverse geocode: coordinates -> the place at that location.

        ``lat`` must be in [-90, 90] and ``lon`` in [-180, 180].
        Returns the Nominatim ``/reverse`` JSON dict.
        """
        try:
            lat_f = float(lat)
            lon_f = float(lon)
        except (TypeError, ValueError):
            raise ValueError("lat and lon must be numbers")
        if not -90.0 <= lat_f <= 90.0:
            raise ValueError("lat must be in [-90, 90]")
        if not -180.0 <= lon_f <= 180.0:
            raise ValueError("lon must be in [-180, 180]")
        params = {
            "lat": repr(lat_f),
            "lon": repr(lon_f),
            "format": "jsonv2",
            "zoom": str(zoom),
        }
        return self._call("reverse", "GET", params)


def extract_display_name(result):
    """Return the display name of one Nominatim result (local, no I/O)."""
    return (result or {}).get("display_name", "")


def extract_coordinates(result):
    """Return ``(lat, lon)`` floats of one Nominatim result (local, no I/O)."""
    result = result or {}
    try:
        return float(result["lat"]), float(result["lon"])
    except (KeyError, TypeError, ValueError):
        raise ValueError("result has no usable lat/lon")


def build_client(user_agent=None, min_interval=MIN_INTERVAL_SECONDS):
    """Build a real Nominatim client (stdlib urllib, no key needed).

    No credentials are involved at all: Nominatim is a free service
    that needs no API key. The only requirement is the usage policy
    (descriptive User-Agent, at most 1 request per second), which the
    client enforces itself.
    """
    return GeocodeReadOnly(
        user_agent=user_agent, min_interval=min_interval
    )
