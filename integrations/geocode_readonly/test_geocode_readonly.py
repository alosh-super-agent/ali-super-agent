"""Tests for the OpenStreetMap Nominatim read-only client.

No network, no credentials, no real service: every test uses a fake
transport that records every (method, url) pair it is asked to perform.
The tests prove the read-only boundary in three ways:

1. Normal use only ever calls GET /search and GET /reverse.
2. The client refuses any other method or endpoint (``_call`` raises
   ``ReadOnlyViolationError``), even if the fake transport offers it.
3. The recorded call log of a full session contains no forbidden
   operation — POST, PUT, DELETE, PATCH, lookup, details, status —
   at all.

Plus: the usage policy is honoured — a descriptive User-Agent is sent
on every request, and requests closer than 1 second apart are delayed.

Run: ``python3 -m unittest discover -s integrations/geocode_readonly -v``
from the snapshot root.
"""

import json
import sys
import unittest
from pathlib import Path
from urllib.parse import parse_qs, urlparse

sys.path.insert(0, str(Path(__file__).resolve().parent.parent.parent))

from integrations.geocode_readonly import (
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

_FAKE_SEARCH_RESULTS = [
    {
        "place_id": 1,
        "display_name": "Damascus, Syria",
        "lat": "33.5138",
        "lon": "36.2765",
        "type": "city",
    },
    {
        "place_id": 2,
        "display_name": "Damascus, Maryland, United States",
        "lat": "39.2662",
        "lon": "-77.2045",
        "type": "town",
    },
]

_FAKE_REVERSE_RESULT = {
    "place_id": 1,
    "display_name": "Damascus, Syria",
    "lat": "33.5138",
    "lon": "36.2765",
    "address": {"city": "Damascus", "country": "Syria"},
}


class _FakeTransport:
    """Records every call and returns canned JSON."""

    def __init__(self):
        self.calls = []  # list of (method, url, headers)
        self.responses = {
            "search": _FAKE_SEARCH_RESULTS,
            "reverse": _FAKE_REVERSE_RESULT,
        }

    def get(self, url, headers):
        self.calls.append(("GET", url, dict(headers)))
        endpoint = urlparse(url).path.rsplit("/", 1)[-1]
        return 200, json.dumps(self.responses[endpoint]).encode("utf-8")


class _FakeClock:
    """Controllable clock for rate-limit tests."""

    def __init__(self):
        self.now = 1000.0
        self.slept = []

    def monotonic(self):
        return self.now

    def sleep(self, seconds):
        self.slept.append(seconds)
        self.now += seconds


def _endpoint_of(call):
    return urlparse(call[1]).path.rsplit("/", 1)[-1]


def _params_of(call):
    return {k: v[0] for k, v in parse_qs(urlparse(call[1]).query).items()}


class TestGeocodeReadOnly(unittest.TestCase):
    def setUp(self):
        self.transport = _FakeTransport()
        self.client = GeocodeReadOnly(
            self.transport, min_interval=0
        )

    def test_search_calls_only_get_search(self):
        results = self.client.search("Damascus", limit=2)
        self.assertEqual(results, _FAKE_SEARCH_RESULTS)
        self.assertEqual(len(self.transport.calls), 1)
        method, url, _headers = self.transport.calls[0]
        self.assertEqual(method, "GET")
        self.assertTrue(url.startswith(BASE_URL + "/search?"))
        params = _params_of(self.transport.calls[0])
        self.assertEqual(params["q"], "Damascus")
        self.assertEqual(params["format"], "jsonv2")
        self.assertEqual(params["limit"], "2")

    def test_search_defaults_and_options(self):
        self.client.search("Aleppo")
        params = _params_of(self.transport.calls[0])
        self.assertEqual(params["limit"], "5")
        self.assertNotIn("addressdetails", params)
        self.client.search("Aleppo", addressdetails=True, extratags=True)
        params = _params_of(self.transport.calls[1])
        self.assertEqual(params["addressdetails"], "1")
        self.assertEqual(params["extratags"], "1")

    def test_reverse_calls_only_get_reverse(self):
        result = self.client.reverse(33.5138, 36.2765)
        self.assertEqual(result, _FAKE_REVERSE_RESULT)
        self.assertEqual(len(self.transport.calls), 1)
        method, url, _headers = self.transport.calls[0]
        self.assertEqual(method, "GET")
        self.assertTrue(url.startswith(BASE_URL + "/reverse?"))
        params = _params_of(self.transport.calls[0])
        self.assertEqual(params["lat"], "33.5138")
        self.assertEqual(params["lon"], "36.2765")
        self.assertEqual(params["format"], "jsonv2")

    def test_full_session_uses_only_the_two_get_endpoints(self):
        self.client.search("Damascus")
        self.client.reverse(33.5138, 36.2765)
        self.client.search("Aleppo", limit=1)
        endpoints = {_endpoint_of(c) for c in self.transport.calls}
        methods = {c[0] for c in self.transport.calls}
        self.assertEqual(endpoints, {"search", "reverse"})
        self.assertEqual(methods, {"GET"})
        for call in self.transport.calls:
            self.assertTrue(call[1].startswith(BASE_URL + "/"))

    def test_forbidden_methods_rejected_before_transport(self):
        for method in sorted(FORBIDDEN_METHODS):
            with self.assertRaises(ReadOnlyViolationError):
                self.client._call("search", method, {"q": "x"})
        self.assertEqual(self.transport.calls, [])

    def test_forbidden_endpoints_rejected_before_transport(self):
        for endpoint in sorted(FORBIDDEN_ENDPOINTS):
            with self.assertRaises(ReadOnlyViolationError):
                self.client._call(endpoint, "GET", {})
        self.assertEqual(self.transport.calls, [])

    def test_empty_query_and_bad_coordinates_rejected(self):
        with self.assertRaises(ValueError):
            self.client.search("")
        with self.assertRaises(ValueError):
            self.client.search("   ")
        with self.assertRaises(ValueError):
            self.client.search("Damascus", limit=0)
        with self.assertRaises(ValueError):
            self.client.reverse(91, 0)
        with self.assertRaises(ValueError):
            self.client.reverse(0, 181)
        with self.assertRaises(ValueError):
            self.client.reverse("not-a-number", 0)
        self.assertEqual(self.transport.calls, [])

    def test_user_agent_sent_on_every_request(self):
        self.client.search("Damascus")
        self.client.reverse(33.5138, 36.2765)
        for _method, _url, headers in self.transport.calls:
            self.assertEqual(headers.get("User-Agent"), DEFAULT_USER_AGENT)

    def test_rate_limit_delays_too_close_requests(self):
        clock = _FakeClock()
        client = GeocodeReadOnly(
            self.transport,
            min_interval=MIN_INTERVAL_SECONDS,
            clock=clock.monotonic,
            sleep=clock.sleep,
        )
        client.search("Damascus")
        clock.now += 0.2  # only 0.2s later: must wait the remaining 0.8s
        client.search("Aleppo")
        self.assertEqual(len(clock.slept), 1)
        self.assertAlmostEqual(clock.slept[0], 0.8)
        clock.now += 1.5  # well past the interval: no delay
        client.search("Homs")
        self.assertEqual(len(clock.slept), 1)

    def test_http_error_raises_without_masking(self):
        class _FailingTransport:
            def get(self, url, headers):
                return 429, b"Too Many Requests"

        client = GeocodeReadOnly(_FailingTransport(), min_interval=0)
        with self.assertRaises(RuntimeError):
            client.search("Damascus")

    def test_extract_helpers_are_local_parsing(self):
        self.assertEqual(
            extract_display_name(_FAKE_SEARCH_RESULTS[0]),
            "Damascus, Syria",
        )
        self.assertEqual(
            extract_coordinates(_FAKE_SEARCH_RESULTS[0]),
            (33.5138, 36.2765),
        )
        self.assertEqual(extract_display_name({}), "")
        with self.assertRaises(ValueError):
            extract_coordinates({})
        # Helpers make no network calls.
        self.assertEqual(self.transport.calls, [])

    def test_build_client_needs_no_credentials(self):
        client = build_client()
        self.assertIsInstance(client, GeocodeReadOnly)
        self.assertEqual(client._user_agent, DEFAULT_USER_AGENT)
        self.assertEqual(client._min_interval, MIN_INTERVAL_SECONDS)


if __name__ == "__main__":
    unittest.main()
