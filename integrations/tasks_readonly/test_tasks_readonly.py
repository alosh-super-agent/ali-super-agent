"""Tests for the Google Tasks read-only client.

No network, no credentials, no real Google account: every test uses a
fake service that records every (resource, operation) pair it is asked
to perform. The tests prove the read-only boundary in three ways:

1. Normal use only ever calls ``tasklists.list``, ``tasklists.get``,
   ``tasks.list`` and ``tasks.get``.
2. The client refuses any other operation (``_call`` raises
   ``ReadOnlyViolationError``), even if the fake service offers it.
3. The recorded call log of a full session contains no forbidden
   operation — insert, update, patch, delete, move, clear — at all.

Run: ``python3 -m unittest discover -s integrations/tasks_readonly -v``
from the repository root.
"""

import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent.parent))

from integrations.tasks_readonly import (
    FORBIDDEN_OPS,
    READONLY_SCOPE,
    ReadOnlyViolationError,
    TasksReadOnly,
)

_FAKE_TASKLISTS = {"items": [
    {"id": "tl1", "title": "Shopping"},
    {"id": "tl2", "title": "Work"},
]}

_FAKE_TASKLIST = {"id": "tl1", "title": "Shopping"}

_FAKE_TASKS = {"items": [
    {"id": "t1", "title": "Buy milk", "status": "needsAction"},
    {"id": "t2", "title": "Call mom", "status": "completed"},
]}

_FAKE_TASK = {"id": "t1", "title": "Buy milk", "status": "needsAction"}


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


class _FakeTasklists:
    """A tasklists resource that offers read AND write operations."""

    def __init__(self, log):
        self._log = log
        self.last_list_kwargs = None
        self.last_get_kwargs = None

    def _method(self, name, response):
        return _FakeMethod(self._log, "tasklists." + name, response)

    def list(self, **kwargs):
        self.last_list_kwargs = kwargs
        return self._method("list", _FAKE_TASKLISTS)(**kwargs)

    def get(self, **kwargs):
        self.last_get_kwargs = kwargs
        return self._method("get", _FAKE_TASKLIST)(**kwargs)

    def insert(self, **kwargs):
        return self._method("insert", {})(**kwargs)

    def update(self, **kwargs):
        return self._method("update", {})(**kwargs)

    def patch(self, **kwargs):
        return self._method("patch", {})(**kwargs)

    def delete(self, **kwargs):
        return self._method("delete", {})(**kwargs)


class _FakeTasks:
    """A tasks resource that offers read AND write operations."""

    def __init__(self, log):
        self._log = log
        self.last_list_kwargs = None
        self.last_get_kwargs = None

    def _method(self, name, response):
        return _FakeMethod(self._log, "tasks." + name, response)

    def list(self, **kwargs):
        self.last_list_kwargs = kwargs
        return self._method("list", _FAKE_TASKS)(**kwargs)

    def get(self, **kwargs):
        self.last_get_kwargs = kwargs
        return self._method("get", _FAKE_TASK)(**kwargs)

    def insert(self, **kwargs):
        return self._method("insert", {})(**kwargs)

    def update(self, **kwargs):
        return self._method("update", {})(**kwargs)

    def patch(self, **kwargs):
        return self._method("patch", {})(**kwargs)

    def delete(self, **kwargs):
        return self._method("delete", {})(**kwargs)

    def move(self, **kwargs):
        return self._method("move", {})(**kwargs)

    def clear(self, **kwargs):
        return self._method("clear", {})(**kwargs)


class _FakeService:
    def __init__(self):
        self.calls = []
        self._tasklists = _FakeTasklists(self.calls)
        self._tasks = _FakeTasks(self.calls)

    def tasklists(self):
        return self._tasklists

    def tasks(self):
        return self._tasks


class TestReadOnlyBoundary(unittest.TestCase):
    def setUp(self):
        self.service = _FakeService()
        self.client = TasksReadOnly(self.service)

    def test_list_tasklists_only_calls_tasklists_list(self):
        lists = self.client.list_tasklists()
        self.assertEqual(len(lists), 2)
        self.assertEqual(lists[0]["id"], "tl1")
        self.assertEqual(self.service.calls, ["tasklists.list"])
        self.assertEqual(
            self.service._tasklists.last_list_kwargs,
            {"maxResults": 100},
        )

    def test_get_tasklist_only_calls_tasklists_get(self):
        tasklist = self.client.get_tasklist("tl1")
        self.assertEqual(tasklist["title"], "Shopping")
        self.assertEqual(self.service.calls, ["tasklists.get"])
        self.assertEqual(
            self.service._tasklists.last_get_kwargs,
            {"tasklist": "tl1"},
        )

    def test_list_tasks_only_calls_tasks_list(self):
        tasks = self.client.list_tasks("tl1")
        self.assertEqual(len(tasks), 2)
        self.assertEqual(tasks[0]["id"], "t1")
        self.assertEqual(self.service.calls, ["tasks.list"])
        self.assertEqual(
            self.service._tasks.last_list_kwargs,
            {"tasklist": "tl1", "maxResults": 100},
        )

    def test_list_open_tasks_only_calls_tasks_list(self):
        tasks = self.client.list_open_tasks("tl1")
        self.assertEqual(len(tasks), 2)
        self.assertEqual(self.service.calls, ["tasks.list"])
        self.assertEqual(
            self.service._tasks.last_list_kwargs["showCompleted"],
            False,
        )

    def test_get_task_only_calls_tasks_get(self):
        task = self.client.get_task("tl1", "t1")
        self.assertEqual(task["title"], "Buy milk")
        self.assertEqual(self.service.calls, ["tasks.get"])
        self.assertEqual(
            self.service._tasks.last_get_kwargs,
            {"tasklist": "tl1", "task": "t1"},
        )

    def test_no_forbidden_operation_is_ever_called(self):
        # A full session: list task lists, read one, list its tasks,
        # list open tasks, read one task.
        self.client.list_tasklists()
        self.client.get_tasklist("tl1")
        self.client.list_tasks("tl1")
        self.client.list_open_tasks("tl1")
        self.client.get_task("tl1", "t1")
        forbidden_called = {
            call.split(".", 1)[1] for call in self.service.calls
        } & set(FORBIDDEN_OPS)
        self.assertEqual(forbidden_called, set())
        self.assertTrue(set(self.service.calls) <= {
            "tasklists.list", "tasklists.get",
            "tasks.list", "tasks.get",
        })

    def test_call_rejects_write_operations(self):
        for resource, op in (("tasklists", "insert"),
                             ("tasklists", "update"),
                             ("tasklists", "patch"),
                             ("tasklists", "delete"),
                             ("tasks", "insert"),
                             ("tasks", "update"),
                             ("tasks", "patch"),
                             ("tasks", "delete"),
                             ("tasks", "move"),
                             ("tasks", "clear")):
            with self.assertRaises(ReadOnlyViolationError, msg="%s.%s" % (resource, op)):
                self.client._call(resource, op, tasklist="tl1")
        self.assertEqual(self.service.calls, [])

    def test_scope_is_readonly(self):
        self.assertEqual(
            READONLY_SCOPE, "https://www.googleapis.com/auth/tasks.readonly"
        )
        self.assertNotIn("full", READONLY_SCOPE)
        self.assertNotIn("modify", READONLY_SCOPE)

    def test_empty_ids_rejected(self):
        with self.assertRaises(ValueError):
            self.client.get_tasklist("")
        with self.assertRaises(ValueError):
            self.client.list_tasks("")
        with self.assertRaises(ValueError):
            self.client.list_open_tasks("")
        with self.assertRaises(ValueError):
            self.client.get_task("tl1", "")
        with self.assertRaises(ValueError):
            self.client.get_task("", "t1")
        self.assertEqual(self.service.calls, [])

    def test_invalid_max_results_rejected(self):
        with self.assertRaises(ValueError):
            self.client.list_tasklists(max_results=0)
        with self.assertRaises(ValueError):
            self.client.list_tasks("tl1", max_results=0)
        with self.assertRaises(ValueError):
            self.client.list_open_tasks("tl1", max_results=0)
        self.assertEqual(self.service.calls, [])


if __name__ == "__main__":
    unittest.main()
