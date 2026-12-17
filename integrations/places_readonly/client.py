"""Google Places read-only client.

Only two Google Places API (New) operations are ever used:
- ``places.searchText`` — search for places by a text query
- ``places.get`` — read one place's details by id

The client never creates, updates or deletes anything: the Places API
(New) has no write operations for places data at all, but the boundary
is still enforced in one place: ``_call`` rejects any (resource,
operation) pair that is not in ``_ALLOWED_OPS`` — including other
*read* operations such as ``searchNearby`` and ``autocomplete``, which
this client deliberately does not use.

The client talks to the Places API through a *service object* that the
caller injects: an object shaped like a googleapiclient service
(``service.places().searchText(...).execute()``), or the stdlib-only
service built by ``build_service``. The API key is supplied at runtime
only — it never lives in this repository.

Reading a place's *summary* (``get_place_summary``) is pure local
parsing of the place returned by ``places.get`` — it makes no extra
API call.

No credentials, tokens or passwords live in this repository. The caller
supplies the API key at runtime (see ``build_service``).
"""

from __future__ import annotations

import json
import os
import urllib.error
import urllib.request

# Google Places API (New) base URL.
PLACES_API_BASE_URL = "https://places.googleapis.com/v1"

# Environment variable the API key is read from when it is not passed
# explicitly. The key is never stored in a file in this repository.
API_KEY_ENV_VAR = "GOOGLE_PLACES_API_KEY"

# Default field mask for searchText responses.
SEARCH_FIELD_MASK = (
    "places.displayName,places.formattedAddress,places.id,"
    "places.rating,places.userRatingCount,places.location"
)

# Default field mask for get responses.
GET_FIELD_MASK = (
    "displayName,formattedAddress,id,rating,userRatingCount,"
    "location,types,websiteUri,internationalPhoneNumber"
)

# The only (resource, operation) pairs this module is allowed to use.
_ALLOWED_OPS = frozenset({
    ("places", "searchText"),
    ("places", "get"),
})

# Operations that must never be called. Listed explicitly so a review can
# see the boundary, and so tests can assert the client never reaches them.
# Note: searchNearby and autocomplete are read operations of the Places API,
# but this client does not use them — they are outside the allowed set.
FORBIDDEN_OPS = frozenset({
    "create", "update", "delete", "patch", "insert", "move", "remove",
    "watch", "searchNearby", "autocomplete", "batchUpdate",
})


class ReadOnlyViolationError(RuntimeError):
    """Raised when code tries to use a Places operation outside the read-only set."""


class PlacesReadOnly:
    """Read-only view over Google Places.

    ``service`` is an object shaped like a googleapiclient Places
    service: ``service.places().searchText(body=...)`` and
    ``service.places().get(name=...)`` must exist and return objects
    with an ``execute()`` method. Anything else the service offers is
    ignored — this class never calls it.
    """

    def __init__(self, service):
        self._service = service

    def _call(self, resource, operation, **kwargs):
        if (resource, operation) not in _ALLOWED_OPS:
            raise ReadOnlyViolationError(
                "operation %r.%r is not allowed: this client is read-only"
                % (resource, operation)
            )
        resource_obj = getattr(self._service, resource)()
        method = getattr(resource_obj, operation)
        return method(**kwargs).execute()

    def search_places(self, text_query, page_size=10, language_code=None,
                      region_code=None, included_type=None):
        """Search for places matching a text query.

        Returns a list of place dicts (id, displayName, formattedAddress,
        rating, location by default). ``text_query`` is the free-text
        query, e.g. ``"coffee shop in Damascus"``.
        """
        if not text_query:
            raise ValueError("text_query must not be empty")
        if page_size < 1:
            raise ValueError("page_size must be at least 1")
        body = {"textQuery": text_query, "pageSize": page_size}
        if language_code is not None:
            body["languageCode"] = language_code
        if region_code is not None:
            body["regionCode"] = region_code
        if included_type is not None:
            body["includedType"] = included_type
        result = self._call("places", "searchText", body=body)
        return list((result or {}).get("places", []))

    def get_place(self, place_id, fields=None):
        """Return one place by id, as the Places API returns it.

        ``place_id`` may be a bare place id (``"ChIJ..."``) or a full
        resource name (``"places/ChIJ..."``); it is normalised to the
        full resource name before the call.
        """
        if not place_id:
            raise ValueError("place_id must not be empty")
        name = place_id if place_id.startswith("places/") else "places/" + place_id
        kwargs = {"name": name}
        if fields is not None:
            kwargs["fields"] = fields
        return self._call("places", "get", **kwargs)

    def get_place_summary(self, place_id):
        """Return a short summary of one place (local parsing, one call).

        Fetches the place once (``places.get``) and extracts its name,
        address, rating, review count and coordinates locally — no extra
        API call. Returns a dict with keys ``id``, ``name``,
        ``formatted_address``, ``rating``, ``user_rating_count`` and
        ``location`` (``{"latitude": ..., "longitude": ...}`` or None).
        """
        place = self.get_place(place_id)
        return extract_place_summary(place)


def extract_place_summary(place):
    """Extract a short summary from a Places API place dict (local, no I/O).

    Returns a dict with the place's id, display name, formatted address,
    rating, user rating count and location. Missing fields become None
    (or an empty list for types, which are not included here).
    """
    place = place or {}
    display_name = place.get("displayName") or {}
    location = place.get("location") or {}
    return {
        "id": place.get("id"),
        "name": display_name.get("text"),
        "formatted_address": place.get("formattedAddress"),
        "rating": place.get("rating"),
        "user_rating_count": place.get("userRatingCount"),
        "location": {
            "latitude": location.get("latitude"),
            "longitude": location.get("longitude"),
        } if location else None,
    }


class _RealRequest:
    """One HTTP request to the Places API, executed with stdlib urllib."""

    def __init__(self, api_key, method, url, field_mask, body=None):
        self._api_key = api_key
        self._method = method
        self._url = url
        self._field_mask = field_mask
        self._body = body

    def execute(self):
        headers = {
            "X-Goog-Api-Key": self._api_key,
            "X-Goog-FieldMask": self._field_mask,
        }
        data = None
        if self._body is not None:
            headers["Content-Type"] = "application/json"
            data = json.dumps(self._body).encode("utf-8")
        request = urllib.request.Request(
            self._url, data=data, headers=headers, method=self._method
        )
        try:
            with urllib.request.urlopen(request) as response:
                return json.loads(response.read().decode("utf-8"))
        except urllib.error.HTTPError as exc:
            raise RuntimeError(
                "Places API request failed with HTTP %s" % exc.code
            ) from exc


class _RealPlacesResource:
    """The ``places`` resource of the real stdlib-only service."""

    def __init__(self, api_key):
        self._api_key = api_key

    def searchText(self, body=None):
        return _RealRequest(
            self._api_key,
            "POST",
            PLACES_API_BASE_URL + "/places:searchText",
            SEARCH_FIELD_MASK,
            body=body,
        )

    def get(self, name=None, fields=None):
        return _RealRequest(
            self._api_key,
            "GET",
            PLACES_API_BASE_URL + "/" + name,
            fields or GET_FIELD_MASK,
        )


class _RealService:
    """A stdlib-only service object shaped like a googleapiclient service."""

    def __init__(self, api_key):
        self._api_key = api_key

    def places(self):
        return _RealPlacesResource(self._api_key)


def build_service(api_key=None):
    """Build a real Google Places client with a runtime-supplied API key.

    Pass ``api_key`` explicitly, or set the ``GOOGLE_PLACES_API_KEY``
    environment variable. The key is never read from a file and never
    stored — it is only held in memory for the requests this client
    makes. Requires a Google Cloud project with the Places API (New)
    enabled; see the README for setup.
    """
    key = api_key or os.environ.get(API_KEY_ENV_VAR)
    if not key:
        raise ValueError(
            "a Places API key is required: pass api_key= or set the "
            "%s environment variable" % API_KEY_ENV_VAR
        )
    return _RealService(key)
