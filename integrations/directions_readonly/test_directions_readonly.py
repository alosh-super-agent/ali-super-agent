"""Tests for the Google Maps Directions read-only client.

No network, no real API key, no real Google account: every test uses
a fake transport that records every (method, URL, params) call it is
asked to perform. The tests prove the read-only boundary in three
ways:

1. Normal use only ever issues GET on ``directions/json`` and
   ``distancematrix/json``.
2. The client refuses any other operation (``_call`` raises
   ``ReadOnlyViolationError``), even if the fake transport offers it.
3. The recorded call log of a full session contains no forbidden
   operation — POST, geocode, places, elevation, roads, etc. — at all.

Run: ``python3 -m unittest discover -s integrations/directions_readonly -v``
from the repository root.
"""

import os
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent.parent))

from integrations.directions_readonly import (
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

_FAKE_DIRECTIONS = {
    "status": "OK",
    "routes": [
        {
            "summary": "Main St",
            "legs": [
                {
                    "start_address": "A Town",
                    "end_address": "B Town",
                    "distance": {"text": "5.0 km", "value": 5000},
                    "duration": {"text": "10 mins", "value": 600},
                    "steps": [{}, {}, {}],
                },
                {
                    "start_address": "B Town",
                    "end_address": "C Town",
                    "distance": {"text": "2.0 km", "value": 2000},
                    "duration": {"text": "4 mins", "value": 240},
                    "steps": [{}],
                },
            ],
        },
        {
            "summary": "Highway",
            "legs": [
                {
                    "start_address": "A Town",
                    "end_address": "C Town",
                    "distance": {"text": "8.0 km", "value": 8000},
                    "duration": {"text": "9 mins", "value": 540},
                    "steps": [{}, {}],
                },
            ],
        },
    ],
}

_FAKE_MATRIX = {
    "status": "OK",
    "origin_addresses": ["A Town", "B Town"],
    "destination_addresses": ["C Town", "D Town"],
    "rows": [
        {"elements": [
            {"status": "OK",
             "distance": {"text": "5.0 km", "value": 5000},
             "duration": {"text": "10 mins", "value": 600}},
            {"status": "OK",
             "distance": {"text": "7.0 km", "value": 7000},
             "duration": {"text": "12 mins", "value": 720}},
        ]},
        {"elements": [
            {"status": "OK",
             "distance": {"text": "3.0 km", "value": 3000},
             "duration": {"text": "6 mins", "value": 360}},
            {"status": "ZERO_RESULTS"},
        ]},
    ],
}


class _FakeRequest:
    """Records every call and returns a canned response by endpoint."""

    def __init__(self):
        self.calls = []

    def __call__(self, method, url, params):
        self.calls.append((method, url, dict(params)))
        if url == DIRECTIONS_URL:
            return _FAKE_DIRECTIONS
        if url == DISTANCE_MATRIX_URL:
            return _FAKE_MATRIX
        raise AssertionError("unexpected URL %r" % (url,))


class TestReadOnlyBoundary(unittest.TestCase):
    def setUp(self):
        self.request = _FakeRequest()
        self.client = DirectionsReadOnly(
            api_key="fake-test-key", request=self.request
        )

    def test_get_directions_only_calls_directions_get(self):
        result = self.client.get_directions("A Town", "C Town")
        self.assertEqual(result["status"], "OK")
        self.assertEqual(len(self.request.calls), 1)
        method, url, params = self.request.calls[0]
        self.assertEqual(method, "GET")
        self.assertEqual(url, DIRECTIONS_URL)
        self.assertEqual(params["origin"], "A Town")
        self.assertEqual(params["destination"], "C Town")
        self.assertEqual(params["mode"], "driving")
        self.assertEqual(params["key"], "fake-test-key")

    def test_get_directions_optional_params_passed_through(self):
        self.client.get_directions(
            "A Town", "C Town", mode="walking", alternatives=True,
            language="ar", avoid=["tolls", "highways"],
        )
        method, url, params = self.request.calls[0]
        self.assertEqual(params["mode"], "walking")
        self.assertEqual(params["alternatives"], "true")
        self.assertEqual(params["language"], "ar")
        self.assertEqual(params["avoid"], "tolls|highways")

    def test_get_distance_matrix_only_calls_matrix_get(self):
        result = self.client.get_distance_matrix(
            ["A Town", "B Town"], ["C Town", "D Town"], mode="transit"
        )
        self.assertEqual(result["status"], "OK")
        self.assertEqual(len(self.request.calls), 1)
        method, url, params = self.request.calls[0]
        self.assertEqual(method, "GET")
        self.assertEqual(url, DISTANCE_MATRIX_URL)
        self.assertEqual(params["origins"], "A Town|B Town")
        self.assertEqual(params["destinations"], "C Town|D Town")
        self.assertEqual(params["mode"], "transit")
        self.assertEqual(params["key"], "fake-test-key")

    def test_get_route_summary_is_one_call_and_local(self):
        summaries = self.client.get_route_summary("A Town", "C Town")
        self.assertEqual(len(self.request.calls), 1)
        self.assertEqual(len(summaries), 2)
        self.assertEqual(summaries[0]["summary"], "Main St")
        self.assertEqual(summaries[0]["distance_m"], 7000)
        self.assertEqual(summaries[0]["duration_s"], 840)
        self.assertEqual(summaries[0]["steps"], 4)
        self.assertEqual(summaries[0]["start_address"], "A Town")
        self.assertEqual(summaries[0]["end_address"], "C Town")
        self.assertEqual(summaries[1]["distance_m"], 8000)

    def test_get_matrix_summary_is_one_call_and_local(self):
        rows = self.client.get_matrix_summary(
            ["A Town", "B Town"], ["C Town", "D Town"]
        )
        self.assertEqual(len(self.request.calls), 1)
        self.assertEqual(len(rows), 4)
        self.assertEqual(rows[0]["origin"], "A Town")
        self.assertEqual(rows[0]["destination"], "C Town")
        self.assertEqual(rows[0]["distance_m"], 5000)
        self.assertEqual(rows[0]["duration_s"], 600)
        self.assertEqual(rows[0]["status"], "OK")
        self.assertEqual(rows[3]["status"], "ZERO_RESULTS")
        self.assertIsNone(rows[3]["distance_m"])

    def test_no_forbidden_operation_is_ever_called(self):
        # A full session: directions, route summary, matrix, matrix
        # summary, directions with options.
        self.client.get_directions("A Town", "C Town")
        self.client.get_route_summary("A Town", "C Town", mode="walking")
        self.client.get_distance_matrix("A Town", "C Town")
        self.client.get_matrix_summary(
            ["A Town"], ["C Town", "D Town"], mode="bicycling"
        )
        self.client.get_directions(
            "A Town", "C Town", alternatives=True, language="ar"
        )
        methods = {call[0] for call in self.request.calls}
        urls = {call[1] for call in self.request.calls}
        self.assertEqual(methods, {"GET"})
        self.assertEqual(
            urls, {DIRECTIONS_URL, DISTANCE_MATRIX_URL}
        )

    def test_call_rejects_other_operations(self):
        for resource, op in (("directions", "post"),
                             ("directions", "put"),
                             ("directions", "delete"),
                             ("directions", "create"),
                             ("distancematrix", "post"),
                             ("distancematrix", "update"),
                             ("geocode", "get"),
                             ("places", "get"),
                             ("nearbysearch", "get"),
                             ("elevation", "get"),
                             ("roads", "get"),
                             ("timezone", "get"),
                             ("staticmap", "get")):
            with self.assertRaises(ReadOnlyViolationError,
                                   msg="%s.%s" % (resource, op)):
                self.client._call(resource, op, {})
        self.assertEqual(self.request.calls, [])

    def test_default_transport_rejects_non_get(self):
        from integrations.directions_readonly.client import (
            _default_request,
        )
        for method in ("POST", "PUT", "PATCH", "DELETE"):
            with self.assertRaises(ValueError, msg=method):
                _default_request(method, DIRECTIONS_URL, {})
        # No network was touched: the fake was never called either.
        self.assertEqual(self.request.calls, [])

    def test_empty_inputs_and_bad_mode_rejected(self):
        with self.assertRaises(ValueError):
            self.client.get_directions("", "C Town")
        with self.assertRaises(ValueError):
            self.client.get_directions("A Town", "")
        with self.assertRaises(ValueError):
            self.client.get_directions("A Town", "C Town", mode="flying")
        with self.assertRaises(ValueError):
            self.client.get_directions(
                "A Town", "C Town", avoid="rocket")
        with self.assertRaises(ValueError):
            self.client.get_distance_matrix([], ["C Town"])
        with self.assertRaises(ValueError):
            self.client.get_distance_matrix(["A Town"], [])
        with self.assertRaises(ValueError):
            self.client.get_distance_matrix(
                ["A Town"], ["C Town"], mode="teleport")
        self.assertEqual(self.request.calls, [])

    def test_build_service_needs_a_key(self):
        env = dict(os.environ)
        os.environ.pop("GOOGLE_MAPS_API_KEY", None)
        try:
            with self.assertRaises(ValueError):
                build_service()
            with self.assertRaises(ValueError):
                build_service(api_key="")
            client = build_service(api_key="explicit-key")
            self.assertIsInstance(client, DirectionsReadOnly)
            os.environ["GOOGLE_MAPS_API_KEY"] = "env-key"
            client = build_service()
            self.assertIsInstance(client, DirectionsReadOnly)
        finally:
            os.environ.clear()
            os.environ.update(env)

    def test_key_never_leaks_into_repr(self):
        self.assertNotIn("fake-test-key", repr(self.client))
        self.assertNotIn("fake-test-key", str(self.client))

    def test_endpoints_are_read_only_get_urls(self):
        self.assertTrue(DIRECTIONS_URL.startswith("https://"))
        self.assertTrue(DISTANCE_MATRIX_URL.startswith("https://"))
        self.assertIn("directions", DIRECTIONS_URL)
        self.assertIn("distancematrix", DISTANCE_MATRIX_URL)
        self.assertEqual(
            ALLOWED_MODES, {"driving", "walking", "bicycling", "transit"}
        )
        self.assertTrue(set(FORBIDDEN_OPS) >= {
            "post", "put", "delete", "geocode", "places",
        })


if __name__ == "__main__":
    unittest.main()
