"""Tests for the Google Analytics read-only client.

No network, no credentials, no real Google account: every test uses a
fake service that records every (resource, operation) pair it is asked
to perform. The tests prove the read-only boundary in three ways:

1. Normal use only ever calls ``properties.get``,
   ``properties.runReport`` and ``properties.batchRunReports``.
2. The client refuses any other operation (``_call`` raises
   ``ReadOnlyViolationError``), even if the fake service offers it.
3. The recorded call log of a full session contains no forbidden
   operation — create, update, delete, patch, getMetadata, archive,
   etc. — at all.

Run: ``python3 -m unittest discover -s integrations/analytics_readonly -v``
from the repository root.
"""

import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent.parent))

from integrations.analytics_readonly import (
    FORBIDDEN_OPS,
    READONLY_SCOPE,
    AnalyticsReadOnly,
    ReadOnlyViolationError,
)

_FAKE_PROPERTY = {
    "name": "properties/123",
    "displayName": "Test property",
    "timeZone": "Asia/Damascus",
    "currencyCode": "USD",
}

_FAKE_REPORT = {
    "dimensionHeaders": [{"name": "country"}],
    "metricHeaders": [{"name": "sessions", "type": "TYPE_INTEGER"}],
    "rows": [{"dimensionValues": [{"value": "Syria"}],
              "metricValues": [{"value": "42"}]}],
    "rowCount": 1,
}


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


class _FakeProperties:
    """A properties resource that offers read AND write operations."""

    def __init__(self, log):
        self._log = log
        self.last_get_kwargs = None
        self.last_run_kwargs = None
        self.last_batch_kwargs = None

    def _method(self, name, response):
        return _FakeMethod(self._log, "properties." + name, response)

    def get(self, **kwargs):
        method = self._method("get", _FAKE_PROPERTY)
        self.last_get_kwargs = kwargs
        return method(**kwargs)

    def runReport(self, **kwargs):
        method = self._method("runReport", _FAKE_REPORT)
        self.last_run_kwargs = kwargs
        return method(**kwargs)

    def batchRunReports(self, **kwargs):
        method = self._method("batchRunReports", [_FAKE_REPORT])
        self.last_batch_kwargs = kwargs
        return method(**kwargs)

    def create(self, **kwargs):
        return self._method("create", {})(**kwargs)

    def update(self, **kwargs):
        return self._method("update", {})(**kwargs)

    def delete(self, **kwargs):
        return self._method("delete", {})(**kwargs)

    def patch(self, **kwargs):
        return self._method("patch", {})(**kwargs)

    def getMetadata(self, **kwargs):
        return self._method("getMetadata", {})(**kwargs)

    def archive(self, **kwargs):
        return self._method("archive", {})(**kwargs)


class _FakeAccounts:
    """An accounts resource — entirely out of the read-only set."""

    def __init__(self, log):
        self._log = log

    def _method(self, name, response):
        return _FakeMethod(self._log, "accounts." + name, response)

    def list(self, **kwargs):
        return self._method("list", {"accounts": []})(**kwargs)

    def get(self, **kwargs):
        return self._method("get", {})(**kwargs)


class _FakeService:
    def __init__(self):
        self.calls = []
        self._properties = _FakeProperties(self.calls)

    def properties(self):
        return self._properties

    def accounts(self):
        return _FakeAccounts(self.calls)


class TestReadOnlyBoundary(unittest.TestCase):
    def setUp(self):
        self.service = _FakeService()
        # Same fake plays both roles: it exposes properties().
        self.client = AnalyticsReadOnly(self.service, admin_service=self.service)

    def test_get_property_only_calls_properties_get(self):
        prop = self.client.get_property("properties/123")
        self.assertEqual(prop["displayName"], "Test property")
        self.assertEqual(self.service.calls, ["properties.get"])
        self.assertEqual(
            self.service._properties.last_get_kwargs,
            {"name": "properties/123"},
        )

    def test_run_report_only_calls_run_report(self):
        body = {
            "dimensions": [{"name": "country"}],
            "metrics": [{"name": "sessions"}],
            "dateRanges": [{"startDate": "7daysAgo", "endDate": "today"}],
        }
        report = self.client.run_report("properties/123", body)
        self.assertEqual(report["rowCount"], 1)
        self.assertEqual(self.service.calls, ["properties.runReport"])
        self.assertEqual(
            self.service._properties.last_run_kwargs["property"],
            "properties/123",
        )
        self.assertEqual(
            self.service._properties.last_run_kwargs["body"], body
        )

    def test_run_report_simple_builds_body_locally(self):
        report = self.client.run_report_simple(
            "properties/123",
            dimensions=["country"],
            metrics=["sessions"],
            start_date="7daysAgo",
            end_date="today",
            limit=10,
        )
        self.assertEqual(report["rowCount"], 1)
        # Building the body is local: still exactly one API call.
        self.assertEqual(self.service.calls, ["properties.runReport"])
        body = self.service._properties.last_run_kwargs["body"]
        self.assertEqual(body["dimensions"], [{"name": "country"}])
        self.assertEqual(body["metrics"], [{"name": "sessions"}])
        self.assertEqual(body["dateRanges"],
                         [{"startDate": "7daysAgo", "endDate": "today"}])
        self.assertEqual(body["limit"], 10)

    def test_run_report_simple_without_limit_omits_limit(self):
        self.client.run_report_simple(
            "properties/123", [], ["activeUsers"],
            "30daysAgo", "today",
        )
        body = self.service._properties.last_run_kwargs["body"]
        self.assertNotIn("limit", body)
        self.assertEqual(body["dimensions"], [])
        self.assertEqual(self.service.calls, ["properties.runReport"])

    def test_batch_run_reports_only_calls_batch_run_reports(self):
        requests = [
            {"dimensions": [{"name": "country"}],
             "metrics": [{"name": "sessions"}],
             "dateRanges": [{"startDate": "7daysAgo", "endDate": "today"}]},
            {"metrics": [{"name": "activeUsers"}],
             "dateRanges": [{"startDate": "30daysAgo", "endDate": "today"}]},
        ]
        reports = self.client.batch_run_reports("properties/123", requests)
        self.assertEqual(len(reports), 1)
        self.assertEqual(self.service.calls, ["properties.batchRunReports"])
        self.assertEqual(
            self.service._properties.last_batch_kwargs["body"],
            {"requests": requests},
        )

    def test_no_forbidden_operation_is_ever_called(self):
        # A full session: read a property, run two reports (one built
        # locally), run a batch of reports.
        self.client.get_property("properties/123")
        self.client.run_report_simple(
            "properties/123", ["country"], ["sessions"],
            "7daysAgo", "today",
        )
        self.client.run_report("properties/123", {"metrics": [{"name": "sessions"}]})
        self.client.batch_run_reports("properties/123", [{"metrics": [{"name": "sessions"}]}])
        forbidden_called = {
            call.split(".", 1)[1] for call in self.service.calls
        } & set(FORBIDDEN_OPS)
        self.assertEqual(forbidden_called, set())
        self.assertTrue(set(self.service.calls) <= {
            "properties.get", "properties.runReport",
            "properties.batchRunReports",
        })

    def test_call_rejects_write_operations(self):
        for resource, op in (("properties", "create"),
                             ("properties", "update"),
                             ("properties", "delete"),
                             ("properties", "patch"),
                             ("properties", "getMetadata"),
                             ("properties", "archive"),
                             ("accounts", "list"),
                             ("accounts", "get")):
            with self.assertRaises(ReadOnlyViolationError, msg="%s.%s" % (resource, op)):
                self.client._call(resource, op, name="properties/123")
        self.assertEqual(self.service.calls, [])

    def test_scope_is_readonly(self):
        self.assertEqual(
            READONLY_SCOPE, "https://www.googleapis.com/auth/analytics.readonly"
        )
        self.assertNotIn("full", READONLY_SCOPE)
        self.assertNotIn("modify", READONLY_SCOPE)
        self.assertNotIn("edit", READONLY_SCOPE)

    def test_empty_inputs_rejected(self):
        with self.assertRaises(ValueError):
            self.client.get_property("")
        with self.assertRaises(ValueError):
            self.client.run_report("", {"metrics": [{"name": "sessions"}]})
        with self.assertRaises(ValueError):
            self.client.run_report("properties/123", {})
        with self.assertRaises(ValueError):
            self.client.run_report("properties/123", None)
        with self.assertRaises(ValueError):
            self.client.batch_run_reports("properties/123", [])
        with self.assertRaises(ValueError):
            self.client.run_report_simple("properties/123", [], [], "7daysAgo", "today")
        with self.assertRaises(ValueError):
            self.client.run_report_simple(
                "properties/123", ["country"], ["sessions"],
                "7daysAgo", "today", limit=0,
            )
        self.assertEqual(self.service.calls, [])

    def test_get_property_without_admin_service_rejected(self):
        client = AnalyticsReadOnly(self.service)  # no admin_service
        with self.assertRaises(ValueError):
            client.get_property("properties/123")
        self.assertEqual(self.service.calls, [])


if __name__ == "__main__":
    unittest.main()
