"""Tests for the OpenWeather read-only client.

No network, no real API key: every test uses a fake transport that
records every (method, url) pair it is asked to send. The tests prove
the read-only boundary in three ways:

1. Normal use only ever sends GET to ``/data/2.5/weather`` and
   ``/data/2.5/forecast``, with the API key as the ``appid`` query
   parameter.
2. The client refuses any other endpoint (``/onecall``,
   ``/air_pollution``, ``/stations``, hourly/daily forecasts...) and
   any method other than GET (``_call`` raises
   ``ReadOnlyViolationError``), before any HTTP is sent.
3. The recorded request log of a full session contains no forbidden
   endpoint or method at all.

Run: ``python3 -m unittest discover -s integrations/weather_readonly -v``
from the snapshot root (``~/workspace/repo-work/TASK-026-snapshot``).
"""

import json
import sys
import unittest
import urllib.parse
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent.parent))

from integrations.weather_readonly import (
    FORBIDDEN_ENDPOINTS,
    FORBIDDEN_METHODS,
    WeatherApiError,
    WeatherConfigError,
    WeatherReadOnly,
    ReadOnlyViolationError,
    build_service,
    extract_forecast_summaries,
    extract_summary,
)

_FAKE_CURRENT = {
    "name": "Damascus",
    "main": {"temp": 18.5, "feels_like": 17.0, "humidity": 42},
    "weather": [{"description": "clear sky"}],
    "wind": {"speed": 3.2},
}

_FAKE_FORECAST = {
    "city": {"name": "Damascus"},
    "list": [
        {
            "dt_txt": "2026-12-17 12:00:00",
            "main": {"temp": 19.0, "feels_like": 18.0, "humidity": 40},
            "weather": [{"description": "few clouds"}],
            "wind": {"speed": 2.5},
        },
        {
            "dt_txt": "2026-12-17 15:00:00",
            "main": {"temp": 17.5, "feels_like": 16.5, "humidity": 45},
            "weather": [{"description": "clear sky"}],
            "wind": {"speed": 2.0},
        },
    ],
}


class _FakeTransport:
    """Records every request and returns canned JSON responses."""

    def __init__(self):
        self.requests = []  # list of (method, url, headers, body)

    def __call__(self, method, url, headers, body):
        self.requests.append((method, url, headers, body))
        parsed = urllib.parse.urlparse(url)
        if parsed.path.endswith("/weather"):
            payload = _FAKE_CURRENT
        elif parsed.path.endswith("/forecast"):
            payload = _FAKE_FORECAST
        else:
            payload = {}
        return 200, json.dumps(payload).encode("utf-8")

    def endpoints(self):
        return [urllib.parse.urlparse(url).path for _, url, _, _ in self.requests]

    def methods(self):
        return [method for method, _, _, _ in self.requests]


def _query(url):
    return dict(urllib.parse.parse_qsl(urllib.parse.urlparse(url).query))


class TestReadOnlyBoundary(unittest.TestCase):
    def setUp(self):
        self.transport = _FakeTransport()
        self.client = WeatherReadOnly(api_key="fake-key", transport=self.transport)

    def test_current_weather_only_calls_get_weather(self):
        data = self.client.current_weather(city="Damascus")
        self.assertEqual(data["name"], "Damascus")
        self.assertEqual(self.transport.endpoints(), ["/data/2.5/weather"])
        self.assertEqual(self.transport.methods(), ["GET"])
        query = _query(self.transport.requests[0][1])
        self.assertEqual(query["q"], "Damascus")
        self.assertEqual(query["units"], "metric")
        self.assertEqual(query["appid"], "fake-key")

    def test_current_weather_by_coordinates(self):
        data = self.client.current_weather(lat=33.51, lon=36.29)
        self.assertEqual(data["name"], "Damascus")
        query = _query(self.transport.requests[0][1])
        self.assertEqual(query["lat"], "33.51")
        self.assertEqual(query["lon"], "36.29")
        self.assertNotIn("q", query)

    def test_forecast_only_calls_get_forecast(self):
        data = self.client.forecast(city="Damascus", cnt=2)
        self.assertEqual(len(data["list"]), 2)
        self.assertEqual(self.transport.endpoints(), ["/data/2.5/forecast"])
        self.assertEqual(self.transport.methods(), ["GET"])
        query = _query(self.transport.requests[0][1])
        self.assertEqual(query["q"], "Damascus")
        self.assertEqual(query["cnt"], "2")
        self.assertEqual(query["appid"], "fake-key")

    def test_current_summary_is_local_parsing(self):
        summary = self.client.current_summary(city="Damascus")
        self.assertEqual(summary, {
            "city": "Damascus",
            "temperature": 18.5,
            "feels_like": 17.0,
            "description": "clear sky",
            "humidity": 42,
            "wind_speed": 3.2,
        })
        # Summary extraction is local parsing: still exactly one request.
        self.assertEqual(len(self.transport.requests), 1)

    def test_forecast_summaries_are_local_parsing(self):
        summaries = self.client.forecast_summaries(city="Damascus")
        self.assertEqual(len(summaries), 2)
        self.assertEqual(summaries[0]["time"], "2026-12-17 12:00:00")
        self.assertEqual(summaries[0]["temperature"], 19.0)
        self.assertEqual(summaries[1]["description"], "clear sky")
        self.assertEqual(len(self.transport.requests), 1)

    def test_extract_summary_handles_missing_fields(self):
        self.assertEqual(extract_summary({}), {
            "city": None,
            "temperature": None,
            "feels_like": None,
            "description": None,
            "humidity": None,
            "wind_speed": None,
        })
        self.assertEqual(extract_forecast_summaries({}), [])
        self.assertEqual(extract_forecast_summaries({"list": []}), [])

    def test_no_forbidden_endpoint_or_method_is_ever_called(self):
        # A full session: current weather by city and by coordinates,
        # summaries, forecast, forecast summaries.
        self.client.current_weather(city="Damascus")
        self.client.current_weather(lat=33.51, lon=36.29)
        self.client.current_summary(city="Damascus")
        self.client.forecast(city="Damascus", cnt=2)
        self.client.forecast_summaries(city="Damascus")
        self.assertTrue(set(self.transport.endpoints()) <= {
            "/data/2.5/weather", "/data/2.5/forecast",
        })
        self.assertEqual(set(self.transport.methods()), {"GET"})
        forbidden_endpoints = {
            path for path in self.transport.endpoints()
        } & {"/data/2.5" + ep for ep in FORBIDDEN_ENDPOINTS}
        self.assertEqual(forbidden_endpoints, set())
        forbidden_methods = set(self.transport.methods()) & set(FORBIDDEN_METHODS)
        self.assertEqual(forbidden_methods, set())

    def test_call_rejects_other_endpoints(self):
        for endpoint in ("/onecall", "/onecall/timemachine",
                         "/air_pollution", "/air_pollution/forecast",
                         "/air_pollution/history", "/forecast/hourly",
                         "/forecast/daily", "/forecast/climate",
                         "/stations", "/stations/measurements",
                         "/weather/stations", "/timemachine"):
            with self.assertRaises(ReadOnlyViolationError, msg=endpoint):
                self.client._call(endpoint, {})
        self.assertEqual(self.transport.requests, [])

    def test_call_rejects_non_get_methods(self):
        for method in ("POST", "PUT", "PATCH", "DELETE", "HEAD", "OPTIONS"):
            with self.assertRaises(ReadOnlyViolationError, msg=method):
                self.client._call("/weather", {}, method=method)
            with self.assertRaises(ReadOnlyViolationError, msg=method):
                self.client._call("/forecast", {}, method=method)
        self.assertEqual(self.transport.requests, [])

    def test_missing_api_key_rejected_before_any_request(self):
        import os
        old = os.environ.pop("OPENWEATHER_API_KEY", None)
        try:
            client = WeatherReadOnly(transport=self.transport)
            with self.assertRaises(WeatherConfigError):
                client.current_weather(city="Damascus")
            with self.assertRaises(WeatherConfigError):
                client.forecast(city="Damascus")
        finally:
            if old is not None:
                os.environ["OPENWEATHER_API_KEY"] = old
        self.assertEqual(self.transport.requests, [])

    def test_api_key_from_environment(self):
        import os
        os.environ["OPENWEATHER_API_KEY"] = "env-key"
        try:
            client = WeatherReadOnly(transport=self.transport)
            client.current_weather(city="Damascus")
            self.assertEqual(
                _query(self.transport.requests[0][1])["appid"], "env-key"
            )
        finally:
            del os.environ["OPENWEATHER_API_KEY"]

    def test_invalid_arguments_rejected(self):
        with self.assertRaises(ValueError):
            self.client.current_weather()
        with self.assertRaises(ValueError):
            self.client.forecast(lat=33.51)  # lon missing
        with self.assertRaises(ValueError):
            self.client.current_weather(city="Damascus", units="kelvin")
        with self.assertRaises(ValueError):
            self.client.forecast(city="Damascus", cnt=0)
        with self.assertRaises(ValueError):
            self.client.forecast(city="Damascus", cnt=41)
        self.assertEqual(self.transport.requests, [])

    def test_http_error_raises_weather_api_error(self):
        def failing_transport(method, url, headers, body):
            return 401, b'{"cod":401,"message":"Invalid API key"}'

        client = WeatherReadOnly(api_key="bad-key", transport=failing_transport)
        with self.assertRaises(WeatherApiError):
            client.current_weather(city="Damascus")

    def test_unreadable_response_raises_weather_api_error(self):
        def broken_transport(method, url, headers, body):
            return 200, b"not json"

        client = WeatherReadOnly(api_key="fake-key", transport=broken_transport)
        with self.assertRaises(WeatherApiError):
            client.current_weather(city="Damascus")

    def test_build_service_returns_client(self):
        client = build_service(api_key="fake-key")
        self.assertIsInstance(client, WeatherReadOnly)
        self.assertEqual(client._api_key, "fake-key")


if __name__ == "__main__":
    unittest.main()
