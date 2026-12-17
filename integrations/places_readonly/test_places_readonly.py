"""Tests for the Google Places read-only client.

No network, no credentials, no real API key: every test uses a fake
service that records every (resource, operation) pair it is asked to
perform. The tests prove the read-only boundary in three ways:

1. Normal use only ever calls ``places.searchText`` and ``places.get``.
2. The client refuses any other operation (``_call`` raises
   ``ReadOnlyViolationError``), even if the fake service offers it —
   including other *read* operations such as ``searchNearby`` and
   ``autocomplete``, which this client deliberately does not use.
3. The recorded call log of a full session contains no forbidden
   operation at all.

Run: ``python3 -m unittest discover -s integrations/places_readonly -v``
from the repository root.
"""

import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent.parent))

from integrations.places_readonly import (
    API_KEY_ENV_VAR,
    FORBIDDEN_OPS,
    PlacesReadOnly,
    ReadOnlyViolationError,
    build_service,
)

_FAKE_PLACES = [
    {
        "id": "ChIJaaa111",
        "displayName": {"text": "Cafe A", "languageCode": "en"},
        "formattedAddress": "1 Main St, Damascus",
        "rating": 4.5,
        "userRatingCount": 120,
        "location": {"latitude": 33.5138, "longitude": 36.2765},
    },
    {
        "id": "ChIJbbb222",
        "displayName": {"text": "Restaurant B", "languageCode": "en"},
        "formattedAddress": "2 Old Rd, Damascus",
        "rating": 4.1,
        "userRatingCount": 87,
        "location": {"latitude": 33.5100, "longitude": 36.2800},
    },
]

_FAKE_PLACE = _FAKE_PLACES[0]


class _FakeMethod:
    """Records one call and returns a canned response."""

    def __init__(self, log, name, response):
        self._log = log
        self._name = name
        self._response = response
        self.kwargs = None

    def __call__(self, **kwargs):
        self.kwargs = kwargs
        return self

    def execute(self):
        self._log.append(self._name)
        return self._response


class _FakePlaces:
    """A places resource that offers read AND other operations."""

    def __init__(self, log):
        self._log = log
        self.last_search_kwargs = None
        self.last_get_kwargs = None
        self._search_response = {"places": _FAKE_PLACES}

    def _method(self, name, response):
        return _FakeMethod(self._log, "places." + name, response)

    def searchText(self, **kwargs):
        method = self._method("searchText", self._search_response)
        self.last_search_kwargs = kwargs
        return method(**kwargs)

    def get(self, **kwargs):
        method = self._method("get", _FAKE_PLACE)
        self.last_get_kwargs = kwargs
        return method(**kwargs)

    def searchNearby(self, **kwargs):
        return self._method("searchNearby", {"places": []})(**kwargs)

    def autocomplete(self, **kwargs):
        return self._method("autocomplete", {"suggestions": []})(**kwargs)

    def create(self, **kwargs):
        return self._method("create", {})(**kwargs)

    def update(self, **kwargs):
        return self._method("update", {})(**kwargs)

    def delete(self, **kwargs):
        return self._method("delete", {})(**kwargs)

    def patch(self, **kwargs):
        return self._method("patch", {})(**kwargs)


class _FakePhotos:
    """A photos resource — entirely out of the read-only set."""

    def __init__(self, log):
        self._log = log

    def _method(self, name, response):
        return _FakeMethod(self._log, "photos." + name, response)

    def list(self, **kwargs):
        return self._method("list", {"photos": []})(**kwargs)

    def get(self, **kwargs):
        return self._method("get", {})(**kwargs)


class _FakeService:
    def __init__(self):
        self.calls = []
        self._places = _FakePlaces(self.calls)

    def places(self):
        return self._places

    def photos(self):
        return _FakePhotos(self.calls)


class TestReadOnlyBoundary(unittest.TestCase):
    def setUp(self):
        self.service = _FakeService()
        self.client = PlacesReadOnly(self.service)

    def test_search_places_only_calls_search_text(self):
        places = self.client.search_places("coffee shop in Damascus", page_size=5)
        self.assertEqual(len(places), 2)
        self.assertEqual(places[0]["id"], "ChIJaaa111")
        self.assertEqual(self.service.calls, ["places.searchText"])
        body = self.service._places.last_search_kwargs["body"]
        self.assertEqual(body["textQuery"], "coffee shop in Damascus")
        self.assertEqual(body["pageSize"], 5)

    def test_search_places_passes_optional_filters(self):
        self.client.search_places(
            "restaurant", language_code="ar", region_code="SY",
            included_type="restaurant",
        )
        body = self.service._places.last_search_kwargs["body"]
        self.assertEqual(body["languageCode"], "ar")
        self.assertEqual(body["regionCode"], "SY")
        self.assertEqual(body["includedType"], "restaurant")
        self.assertEqual(self.service.calls, ["places.searchText"])

    def test_get_place_only_calls_places_get(self):
        place = self.client.get_place("ChIJaaa111")
        self.assertEqual(place["displayName"]["text"], "Cafe A")
        self.assertEqual(self.service.calls, ["places.get"])
        self.assertEqual(
            self.service._places.last_get_kwargs,
            {"name": "places/ChIJaaa111"},
        )

    def test_get_place_accepts_full_resource_name(self):
        self.client.get_place("places/ChIJaaa111")
        self.assertEqual(
            self.service._places.last_get_kwargs,
            {"name": "places/ChIJaaa111"},
        )
        self.assertEqual(self.service.calls, ["places.get"])

    def test_get_place_summary_extracts_fields(self):
        summary = self.client.get_place_summary("ChIJaaa111")
        self.assertEqual(summary, {
            "id": "ChIJaaa111",
            "name": "Cafe A",
            "formatted_address": "1 Main St, Damascus",
            "rating": 4.5,
            "user_rating_count": 120,
            "location": {"latitude": 33.5138, "longitude": 36.2765},
        })
        # Summary extraction is local parsing: still exactly one API call.
        self.assertEqual(self.service.calls, ["places.get"])

    def test_no_forbidden_operation_is_ever_called(self):
        # A full session: search, search with filters, get a place,
        # get a summary.
        self.client.search_places("coffee shop in Damascus")
        self.client.search_places("restaurant", language_code="ar")
        self.client.get_place("ChIJaaa111")
        self.client.get_place_summary("ChIJbbb222")
        forbidden_called = {
            call.split(".", 1)[1] for call in self.service.calls
        } & set(FORBIDDEN_OPS)
        self.assertEqual(forbidden_called, set())
        self.assertTrue(set(self.service.calls) <= {
            "places.searchText", "places.get",
        })

    def test_call_rejects_other_operations(self):
        for resource, op in (("places", "searchNearby"),
                             ("places", "autocomplete"),
                             ("places", "create"),
                             ("places", "update"),
                             ("places", "delete"),
                             ("places", "patch"),
                             ("places", "batchUpdate"),
                             ("photos", "list"),
                             ("photos", "get")):
            with self.assertRaises(ReadOnlyViolationError, msg="%s.%s" % (resource, op)):
                self.client._call(resource, op, name="places/ChIJaaa111")
        self.assertEqual(self.service.calls, [])

    def test_empty_query_and_id_rejected(self):
        with self.assertRaises(ValueError):
            self.client.search_places("")
        with self.assertRaises(ValueError):
            self.client.get_place("")
        with self.assertRaises(ValueError):
            self.client.get_place_summary("")
        self.assertEqual(self.service.calls, [])

    def test_invalid_page_size_rejected(self):
        with self.assertRaises(ValueError):
            self.client.search_places("coffee", page_size=0)
        self.assertEqual(self.service.calls, [])

    def test_build_service_requires_api_key(self):
        import os

        old = os.environ.pop(API_KEY_ENV_VAR, None)
        try:
            with self.assertRaises(ValueError):
                build_service()
        finally:
            if old is not None:
                os.environ[API_KEY_ENV_VAR] = old

    def test_build_service_accepts_runtime_key(self):
        service = build_service(api_key="test-key-not-a-real-key")
        self.assertTrue(hasattr(service, "places"))
        resource = service.places()
        self.assertTrue(hasattr(resource, "searchText"))
        self.assertTrue(hasattr(resource, "get"))
        # The key is only held in memory for requests; build_service
        # never reads or writes it to any file.


if __name__ == "__main__":
    unittest.main()
