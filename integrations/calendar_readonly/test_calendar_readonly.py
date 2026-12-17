"""Tests for the Google Calendar read-only client.

No network, no credentials, no real Google account: every test uses a
fake service that records every (resource, operation) pair it is asked
to perform. The tests prove the read-only boundary in three ways:

1. Normal use only ever calls ``calendarList.list``, ``events.list``
   and ``events.get``.
2. The client refuses any other operation (``_call`` raises
   ``ReadOnlyViolationError``), even if the fake service offers it.
3. The recorded call log of a full session contains no forbidden
   operation — insert, update, delete, patch, move, watch, etc. — at all.

Run: ``python3 -m unittest discover -s integrations/calendar_readonly -v``
from the repository root.
"""

import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent.parent))

from integrations.calendar_readonly import (
    FORBIDDEN_OPS,
    READONLY_SCOPE,
    CalendarReadOnly,
    ReadOnlyViolationError,
)


class _FakeMethod:
    """Records one call and returns a canned response."""

    def __init__(self, log, name, response):
        self._log = log
        self._name = name
        self._response = response
        self.kwargs = None

    def execute(self):
        self._log.append(self._name)
        return self._response


class _FakeCalendarList:
    """A calendarList resource that offers read AND write operations."""

    def __init__(self, log):
        self._log = log
        self._list_response = {"items": [{"id": "primary", "summary": "Main"},
                                         {"id": "work", "summary": "Work"}]}

    def list(self, **kwargs):
        return _FakeMethod(self._log, "calendarList.list", self._list_response)

    def insert(self, **kwargs):
        return _FakeMethod(self._log, "calendarList.insert", {})

    def delete(self, **kwargs):
        return _FakeMethod(self._log, "calendarList.delete", {})

    def update(self, **kwargs):
        return _FakeMethod(self._log, "calendarList.update", {})

    def patch(self, **kwargs):
        return _FakeMethod(self._log, "calendarList.patch", {})

    def watch(self, **kwargs):
        return _FakeMethod(self._log, "calendarList.watch", {})


class _FakeEvents:
    """An events resource that offers read AND write operations.

    The fake deliberately offers every operation a real Calendar service
    has, so the tests prove the client never reaches the write ones
    even when they are available.
    """

    def __init__(self, log):
        self._log = log
        self._list_response = {"items": [{"id": "e1", "summary": "Meeting",
                                          "start": {"dateTime": "2026-12-18T10:00:00+03:00"}},
                                         {"id": "e2", "summary": "Call",
                                          "start": {"dateTime": "2026-12-18T12:00:00+03:00"}}]}
        self._get_response = {"id": "e1", "summary": "Meeting"}

    def list(self, **kwargs):
        return _FakeMethod(self._log, "events.list", self._list_response)

    def get(self, **kwargs):
        return _FakeMethod(self._log, "events.get", self._get_response)

    def insert(self, **kwargs):
        return _FakeMethod(self._log, "events.insert", {})

    def update(self, **kwargs):
        return _FakeMethod(self._log, "events.update", {})

    def delete(self, **kwargs):
        return _FakeMethod(self._log, "events.delete", {})

    def patch(self, **kwargs):
        return _FakeMethod(self._log, "events.patch", {})

    def move(self, **kwargs):
        return _FakeMethod(self._log, "events.move", {})

    def watch(self, **kwargs):
        return _FakeMethod(self._log, "events.watch", {})

    def quickAdd(self, **kwargs):
        return _FakeMethod(self._log, "events.quickAdd", {})

    def import_(self, **kwargs):
        return _FakeMethod(self._log, "events.import", {})


class _FakeService:
    def __init__(self):
        self.calls = []

    def calendarList(self):
        return _FakeCalendarList(self.calls)

    def events(self):
        return _FakeEvents(self.calls)


class TestReadOnlyBoundary(unittest.TestCase):
    def setUp(self):
        self.service = _FakeService()
        self.client = CalendarReadOnly(self.service)

    def test_list_calendars_only_calls_calendar_list(self):
        calendars = self.client.list_calendars(max_results=5)
        self.assertEqual(len(calendars), 2)
        self.assertEqual(calendars[0]["id"], "primary")
        self.assertEqual(self.service.calls, ["calendarList.list"])

    def test_list_events_only_calls_events_list(self):
        events = self.client.list_events("primary", max_results=5)
        self.assertEqual(len(events), 2)
        self.assertEqual(self.service.calls, ["events.list"])

    def test_get_event_only_calls_events_get(self):
        event = self.client.get_event("primary", "e1")
        self.assertEqual(event["id"], "e1")
        self.assertEqual(self.service.calls, ["events.get"])

    def test_no_forbidden_operation_is_ever_called(self):
        # A full session: list calendars, list events, read one event.
        self.client.list_calendars()
        self.client.list_events("primary")
        self.client.get_event("primary", "e1")
        self.client.list_events("work", time_min="2026-12-18T00:00:00+03:00",
                               time_max="2026-12-19T00:00:00+03:00")
        forbidden_called = {
            call.split(".", 1)[1] for call in self.service.calls
        } & set(FORBIDDEN_OPS)
        self.assertEqual(forbidden_called, set())
        self.assertTrue(set(self.service.calls) <= {
            "calendarList.list", "events.list", "events.get",
        })

    def test_call_rejects_write_operations(self):
        for resource, op in (("events", "insert"), ("events", "update"),
                             ("events", "delete"), ("events", "patch"),
                             ("events", "move"), ("events", "watch"),
                             ("calendarList", "insert"),
                             ("calendarList", "delete")):
            with self.assertRaises(ReadOnlyViolationError, msg="%s.%s" % (resource, op)):
                self.client._call(resource, op, calendarId="primary")
        self.assertEqual(self.service.calls, [])

    def test_scope_is_readonly(self):
        self.assertEqual(
            READONLY_SCOPE, "https://www.googleapis.com/auth/calendar.readonly"
        )
        self.assertNotIn("events", READONLY_SCOPE)
        self.assertNotIn("modify", READONLY_SCOPE)

    def test_empty_calendar_id_rejected(self):
        with self.assertRaises(ValueError):
            self.client.list_events("")

    def test_empty_event_id_rejected(self):
        with self.assertRaises(ValueError):
            self.client.get_event("primary", "")

    def test_invalid_max_results_rejected(self):
        with self.assertRaises(ValueError):
            self.client.list_calendars(max_results=0)
        with self.assertRaises(ValueError):
            self.client.list_events("primary", max_results=0)


if __name__ == "__main__":
    unittest.main()
