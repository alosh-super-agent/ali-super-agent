"""Tests for the Google Drive Activity read-only client.

No network, no credentials, no real Google account: every test uses a
fake service that records every (resource, operation) pair it is asked
to perform. The tests prove the read-only boundary in three ways:

1. Normal use only ever calls ``activity.query``.
2. The client refuses any other operation (``_call`` raises
   ``ReadOnlyViolationError``), even if the fake service offers it.
3. The recorded call log of a full session contains no forbidden
   operation — create, update, delete, copy, export, permissions
   changes, etc. — at all.

Run: ``python3 -m unittest discover -s integrations/driveactivity_readonly -v``
from the snapshot root (``TASK-019-snapshot``).
"""

import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent.parent))

from integrations.driveactivity_readonly import (
    FORBIDDEN_OPS,
    READONLY_SCOPE,
    DriveActivityReadOnly,
    ReadOnlyViolationError,
    extract_activities,
)

_FAKE_QUERY_RESPONSE = {
    "activities": [
        {
            "timestamp": "2026-12-17T10:00:00Z",
            "actors": [{"user": {"knownUser": {
                "personName": "people/123", "displayName": "Ali",
            }}}],
            "primaryActionDetail": {"edit": {}},
            "targets": [{"driveItem": {
                "name": "items/abc", "title": "report.docx",
            }}],
        },
        {
            "timestamp": "2026-12-17T09:00:00Z",
            "actors": [{"user": {"knownUser": {
                "personName": "people/456",
            }}}],
            "primaryActionDetail": {"create": {}},
            "targets": [{"driveItem": {
                "name": "items/def", "title": "notes.txt",
            }}],
        },
    ],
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


class _FakeActivity:
    """An activity resource that offers only query (the real API shape)."""

    def __init__(self, log):
        self._log = log
        self.last_query_kwargs = None

    def query(self, **kwargs):
        method = _FakeMethod(self._log, "activity.query", _FAKE_QUERY_RESPONSE)
        self.last_query_kwargs = kwargs
        return method(**kwargs)


class _FakeFiles:
    """A files resource — entirely out of the read-only set."""

    def __init__(self, log):
        self._log = log

    def _method(self, name, response):
        return _FakeMethod(self._log, "files." + name, response)

    def list(self, **kwargs):
        return self._method("list", {"files": []})(**kwargs)

    def get(self, **kwargs):
        return self._method("get", {})(**kwargs)

    def create(self, **kwargs):
        return self._method("create", {})(**kwargs)

    def update(self, **kwargs):
        return self._method("update", {})(**kwargs)

    def delete(self, **kwargs):
        return self._method("delete", {})(**kwargs)

    def copy(self, **kwargs):
        return self._method("copy", {})(**kwargs)

    def export(self, **kwargs):
        return self._method("export", {})(**kwargs)


class _FakePermissions:
    """A permissions resource — entirely out of the read-only set."""

    def __init__(self, log):
        self._log = log

    def _method(self, name, response):
        return _FakeMethod(self._log, "permissions." + name, response)

    def list(self, **kwargs):
        return self._method("list", {"permissions": []})(**kwargs)

    def create(self, **kwargs):
        return self._method("create", {})(**kwargs)

    def update(self, **kwargs):
        return self._method("update", {})(**kwargs)

    def delete(self, **kwargs):
        return self._method("delete", {})(**kwargs)


class _FakeComments:
    """A comments resource — entirely out of the read-only set."""

    def __init__(self, log):
        self._log = log

    def _method(self, name, response):
        return _FakeMethod(self._log, "comments." + name, response)

    def list(self, **kwargs):
        return self._method("list", {"comments": []})(**kwargs)

    def create(self, **kwargs):
        return self._method("create", {})(**kwargs)

    def delete(self, **kwargs):
        return self._method("delete", {})(**kwargs)


class _FakeService:
    def __init__(self):
        self.calls = []
        self._activity = _FakeActivity(self.calls)

    def activity(self):
        return self._activity

    def files(self):
        return _FakeFiles(self.calls)

    def permissions(self):
        return _FakePermissions(self.calls)

    def comments(self):
        return _FakeComments(self.calls)


class TestReadOnlyBoundary(unittest.TestCase):
    def setUp(self):
        self.service = _FakeService()
        self.client = DriveActivityReadOnly(self.service)

    def test_query_only_calls_activity_query(self):
        result = self.client.query_activity(page_size=5)
        self.assertEqual(len(result["activities"]), 2)
        self.assertEqual(self.service.calls, ["activity.query"])
        self.assertEqual(
            self.service._activity.last_query_kwargs,
            {"body": {"pageSize": 5}},
        )

    def test_list_recent_activity_only_calls_activity_query(self):
        activities = self.client.list_recent_activity(page_size=2)
        self.assertEqual(len(activities), 2)
        self.assertEqual(activities[0]["timestamp"], "2026-12-17T10:00:00Z")
        self.assertEqual(self.service.calls, ["activity.query"])

    def test_get_activity_for_item_passes_item_name(self):
        activities = self.client.get_activity_for_item("items/abc")
        self.assertEqual(len(activities), 2)
        self.assertEqual(
            self.service._activity.last_query_kwargs["body"]["itemName"],
            "items/abc",
        )
        self.assertEqual(self.service.calls, ["activity.query"])

    def test_query_with_filter_passes_filter(self):
        self.client.query_activity(
            filter="detail.action_detail_case:EDIT", page_size=3
        )
        body = self.service._activity.last_query_kwargs["body"]
        self.assertEqual(body["filter"], "detail.action_detail_case:EDIT")
        self.assertEqual(body["pageSize"], 3)
        self.assertEqual(self.service.calls, ["activity.query"])

    def test_get_activity_summaries_local_parsing(self):
        summaries = self.client.get_activity_summaries()
        self.assertEqual(summaries, [
            {
                "time": "2026-12-17T10:00:00Z",
                "actors": ["people/123"],
                "action": "edit",
                "targets": ["items/abc"],
            },
            {
                "time": "2026-12-17T09:00:00Z",
                "actors": ["people/456"],
                "action": "create",
                "targets": ["items/def"],
            },
        ])
        # Summaries are local parsing: still exactly one API call.
        self.assertEqual(self.service.calls, ["activity.query"])

    def test_no_forbidden_operation_is_ever_called(self):
        # A full session: query, list recent, item activity, summaries.
        self.client.query_activity()
        self.client.list_recent_activity()
        self.client.get_activity_for_item("items/abc")
        self.client.get_activity_summaries()
        self.client.query_activity(filter="detail.action_detail_case:EDIT")
        forbidden_called = {
            call.split(".", 1)[1] for call in self.service.calls
        } & set(FORBIDDEN_OPS)
        self.assertEqual(forbidden_called, set())
        self.assertTrue(set(self.service.calls) <= {"activity.query"})

    def test_call_rejects_write_operations(self):
        for resource, op in (("activity", "create"),
                             ("activity", "update"),
                             ("activity", "delete"),
                             ("activity", "list"),
                             ("activity", "get"),
                             ("files", "list"), ("files", "get"),
                             ("files", "create"), ("files", "update"),
                             ("files", "delete"), ("files", "copy"),
                             ("files", "export"),
                             ("permissions", "create"),
                             ("permissions", "update"),
                             ("permissions", "delete"),
                             ("permissions", "list"),
                             ("comments", "create"),
                             ("comments", "delete")):
            with self.assertRaises(ReadOnlyViolationError, msg="%s.%s" % (resource, op)):
                self.client._call(resource, op, body={})
        self.assertEqual(self.service.calls, [])

    def test_scope_is_readonly(self):
        self.assertEqual(
            READONLY_SCOPE,
            "https://www.googleapis.com/auth/drive.activity.readonly",
        )
        self.assertNotIn("full", READONLY_SCOPE)
        self.assertNotIn("modify", READONLY_SCOPE)

    def test_invalid_arguments_rejected(self):
        with self.assertRaises(ValueError):
            self.client.query_activity(page_size=0)
        with self.assertRaises(ValueError):
            self.client.list_recent_activity(page_size=0)
        with self.assertRaises(ValueError):
            self.client.get_activity_for_item("")
        with self.assertRaises(ValueError):
            self.client.get_activity_summaries(page_size=0)
        self.assertEqual(self.service.calls, [])

    def test_extract_activities_handles_missing_fields(self):
        self.assertEqual(extract_activities({}), [])
        self.assertEqual(extract_activities(None), [])
        self.assertEqual(
            extract_activities({"activities": [{"timestamp": "2026-12-17T00:00:00Z"}]}),
            [{"time": "2026-12-17T00:00:00Z", "actors": [],
              "action": None, "targets": []}],
        )


if __name__ == "__main__":
    unittest.main()
