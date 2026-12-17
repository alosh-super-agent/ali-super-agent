"""Google Maps Directions read-only client.

Only two Google Maps Platform endpoints are ever used, both by HTTP GET:
- ``directions/json`` — the Directions API (routes between places)
- ``distancematrix/json`` — the Distance Matrix API (distances and
  travel times between sets of origins and destinations)

The client never writes, creates, updates or deletes anything: these
two APIs are read-only by nature, and the client additionally enforces
the boundary in one place — ``_call`` rejects any (resource,
operation) pair that is not in ``_ALLOWED_OPS`` before any HTTP
request is made.

Transport is injected: by default the client uses the standard library
(``urllib``) to issue a GET; tests inject a fake that records every
call. The Google Maps API key is supplied at runtime only
(``build_service`` reads it from the ``GOOGLE_MAPS_API_KEY``
environment variable or from an explicit argument) — it never lives in
a file, is never logged, and never appears in ``repr`` of the client.

No credentials, tokens or passwords live in this repository.
"""

from __future__ import annotations

import json
import os
import urllib.parse
import urllib.request

# The only endpoints this module is allowed to call.
DIRECTIONS_URL = "https://maps.googleapis.com/maps/api/directions/json"
DISTANCE_MATRIX_URL = (
    "https://maps.googleapis.com/maps/api/distancematrix/json"
)

# The only (resource, operation) pairs this module is allowed to use.
_ALLOWED_OPS = frozenset({
    ("directions", "get"),
    ("distancematrix", "get"),
})

# Operations/endpoints that must never be called. Listed explicitly so
# a review can see the boundary, and so tests can assert the client
# never reaches them.
FORBIDDEN_OPS = frozenset({
    "post", "put", "patch", "delete", "create", "update",
    "geocode", "places", "nearbysearch", "elevation", "roads",
    "timezone", "staticmap", "embed", "snapToRoads",
})

# Travel modes accepted by both endpoints.
ALLOWED_MODES = frozenset({"driving", "walking", "bicycling", "transit"})

# Things a route may avoid (Directions API ``avoid`` parameter).
ALLOWED_AVOID = frozenset({"tolls", "highways", "ferries", "indoor"})


class ReadOnlyViolationError(RuntimeError):
    """Raised when code tries to use a Directions operation outside the
    read-only set."""


def _default_request(method, url, params):
    """Issue one HTTP request with the standard library (GET only).

    ``params`` is a dict of query parameters (the API key included).
    Returns the parsed JSON response. Only GET is ever issued; any
    other method raises ``ValueError`` without touching the network.
    Nothing is printed or logged here — the key stays out of logs.
    """
    if method != "GET":
        raise ValueError(
            "this client only issues GET requests, not %r" % (method,)
        )
    query = urllib.parse.urlencode(params, doseq=True)
    full_url = url + "?" + query
    request = urllib.request.Request(full_url, method="GET")
    with urllib.request.urlopen(request, timeout=30) as response:
        return json.loads(response.read().decode("utf-8"))


class DirectionsReadOnly:
    """Read-only view over Google Maps Directions and Distance Matrix.

    ``api_key`` is a Google Maps Platform API key, supplied at runtime
    only (see ``build_service``). ``request`` is an injectable
    transport ``request(method, url, params) -> dict``; the default
    uses ``urllib`` and only ever issues GET.
    """

    def __init__(self, api_key, request=None):
        if not api_key or not str(api_key).strip():
            raise ValueError("api_key must not be empty")
        self._api_key = str(api_key)
        self._request = request if request is not None else _default_request

    def __repr__(self):  # pragma: no cover - never leaks the key
        return "DirectionsReadOnly(api_key='<redacted>')"

    def _call(self, resource, operation, params):
        if (resource, operation) not in _ALLOWED_OPS:
            raise ReadOnlyViolationError(
                "operation %r.%r is not allowed: this client is read-only"
                % (resource, operation)
            )
        if resource == "directions":
            url = DIRECTIONS_URL
        elif resource == "distancematrix":
            url = DISTANCE_MATRIX_URL
        else:  # pragma: no cover - _ALLOWED_OPS already excludes this
            raise ReadOnlyViolationError(
                "resource %r is not allowed" % (resource,)
            )
        query = dict(params)
        query["key"] = self._api_key
        return self._request("GET", url, query)

    def _validate_mode(self, mode):
        if mode not in ALLOWED_MODES:
            raise ValueError(
                "mode must be one of %s, not %r"
                % (sorted(ALLOWED_MODES), mode)
            )

    def _validate_avoid(self, avoid):
        if avoid is None:
            return None
        if isinstance(avoid, str):
            avoid = [avoid]
        for item in avoid:
            if item not in ALLOWED_AVOID:
                raise ValueError(
                    "avoid items must be among %s, not %r"
                    % (sorted(ALLOWED_AVOID), item)
                )
        return "|".join(avoid)

    def get_directions(self, origin, destination, mode="driving",
                       alternatives=False, language=None, avoid=None,
                       departure_time=None, arrival_time=None):
        """Return routes from ``origin`` to ``destination``.

        ``origin`` and ``destination`` are addresses or ``lat,lng``
        strings. Returns the Directions API response dict as returned.
        """
        if not origin or not str(origin).strip():
            raise ValueError("origin must not be empty")
        if not destination or not str(destination).strip():
            raise ValueError("destination must not be empty")
        self._validate_mode(mode)
        params = {
            "origin": str(origin),
            "destination": str(destination),
            "mode": mode,
        }
        if alternatives:
            params["alternatives"] = "true"
        if language is not None:
            params["language"] = language
        avoid_value = self._validate_avoid(avoid)
        if avoid_value is not None:
            params["avoid"] = avoid_value
        if departure_time is not None:
            params["departure_time"] = str(departure_time)
        if arrival_time is not None:
            params["arrival_time"] = str(arrival_time)
        return self._call("directions", "get", params)

    def get_route_summary(self, origin, destination, mode="driving",
                          **kwargs):
        """Return a short summary of the routes (one API call).

        Fetches the directions once and summarises them locally —
        no extra API call. Returns a list of route summaries.
        """
        response = self.get_directions(origin, destination, mode=mode,
                                       **kwargs)
        return extract_route_summary(response)

    def get_distance_matrix(self, origins, destinations, mode="driving",
                            units=None, language=None, avoid=None):
        """Return distances and travel times between origins and
        destinations.

        ``origins`` and ``destinations`` are each a single address
        (or ``lat,lng`` string) or a list of them. Returns the
        Distance Matrix API response dict as returned.
        """
        if isinstance(origins, str):
            origins = [origins]
        if isinstance(destinations, str):
            destinations = [destinations]
        origins = [o for o in origins if o and str(o).strip()]
        destinations = [d for d in destinations if d and str(d).strip()]
        if not origins:
            raise ValueError("origins must not be empty")
        if not destinations:
            raise ValueError("destinations must not be empty")
        self._validate_mode(mode)
        params = {
            "origins": "|".join(str(o) for o in origins),
            "destinations": "|".join(str(d) for d in destinations),
            "mode": mode,
        }
        if units is not None:
            params["units"] = units
        if language is not None:
            params["language"] = language
        avoid_value = self._validate_avoid(avoid)
        if avoid_value is not None:
            params["avoid"] = avoid_value
        return self._call("distancematrix", "get", params)

    def get_matrix_summary(self, origins, destinations, mode="driving",
                           **kwargs):
        """Return a short summary of the matrix (one API call).

        Fetches the distance matrix once and summarises it locally —
        no extra API call. Returns one row per origin/destination
        pair.
        """
        response = self.get_distance_matrix(origins, destinations,
                                            mode=mode, **kwargs)
        return extract_matrix_summary(response)


def extract_route_summary(response):
    """Summarise a Directions API response (local, no I/O).

    Returns one dict per route: its summary text, start/end
    addresses, total distance in metres, total duration in seconds,
    and number of steps. Routes with no legs are skipped.
    """
    summaries = []
    for route in (response or {}).get("routes", []) or []:
        legs = route.get("legs", []) or []
        if not legs:
            continue
        distance_m = sum(
            (leg.get("distance") or {}).get("value", 0) for leg in legs
        )
        duration_s = sum(
            (leg.get("duration") or {}).get("value", 0) for leg in legs
        )
        steps = sum(len(leg.get("steps", []) or []) for leg in legs)
        summaries.append({
            "summary": route.get("summary", ""),
            "start_address": legs[0].get("start_address", ""),
            "end_address": legs[-1].get("end_address", ""),
            "distance_m": distance_m,
            "duration_s": duration_s,
            "steps": steps,
        })
    return summaries


def extract_matrix_summary(response):
    """Summarise a Distance Matrix API response (local, no I/O).

    Returns one dict per origin/destination pair: the two addresses,
    distance in metres, duration in seconds, and the element status.
    """
    rows = []
    origins = (response or {}).get("origin_addresses", []) or []
    destinations = (response or {}).get("destination_addresses", []) or []
    for i, row in enumerate((response or {}).get("rows", []) or []):
        origin = origins[i] if i < len(origins) else ""
        for j, element in enumerate(row.get("elements", []) or []):
            destination = (
                destinations[j] if j < len(destinations) else ""
            )
            distance = element.get("distance") or {}
            duration = element.get("duration") or {}
            rows.append({
                "origin": origin,
                "destination": destination,
                "status": element.get("status", ""),
                "distance_m": distance.get("value"),
                "duration_s": duration.get("value"),
            })
    return rows


def build_service(api_key=None):
    """Build a Directions read-only client.

    The API key comes from the explicit ``api_key`` argument, or from
    the ``GOOGLE_MAPS_API_KEY`` environment variable. It is never read
    from a file, never stored, and never logged. Raises ``ValueError``
    if no key is available.
    """
    key = api_key if api_key is not None else os.environ.get(
        "GOOGLE_MAPS_API_KEY"
    )
    if not key or not str(key).strip():
        raise ValueError(
            "a Google Maps API key is required: pass api_key= or set "
            "the GOOGLE_MAPS_API_KEY environment variable"
        )
    return DirectionsReadOnly(api_key=key)
