"""Tests for the Gmail read-only client.

No network, no credentials, no real Gmail account: every test uses a
fake service that records every operation name it is asked to perform.
The tests prove the read-only boundary in three ways:

1. Normal use only ever calls ``list`` and ``get``.
2. The client refuses any other operation (``_call`` raises
   ``ReadOnlyViolationError``), even if the fake service offers it.
3. The recorded call log of a full session contains no forbidden
   operation — send, delete, trash, modify, label, etc. — at all.

Run: ``python3 -m unittest discover -s integrations/gmail_readonly -v``
from the repository root.
"""

import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent.parent))

from integrations.gmail_readonly import (
    FORBIDDEN_OPS,
    READONLY_SCOPE,
    GmailReadOnly,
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


class _FakeMessages:
    """A messages resource that offers read AND write operations.

    The fake deliberately offers every operation a real Gmail service has,
    so the tests prove the client never reaches the write ones even when
    they are available.
    """

    def __init__(self, log):
        self._log = log
        self._list_response = {"messages": [{"id": "m1", "threadId": "t1"},
                                            {"id": "m2", "threadId": "t2"}]}
        self._get_response = {"id": "m1", "snippet": "hello"}

    def list(self, **kwargs):
        return _FakeMethod(self._log, "list", self._list_response)

    def get(self, **kwargs):
        return _FakeMethod(self._log, "get", self._get_response)

    def send(self, **kwargs):
        return _FakeMethod(self._log, "send", {})

    def delete(self, **kwargs):
        return _FakeMethod(self._log, "delete", {})

    def trash(self, **kwargs):
        return _FakeMethod(self._log, "trash", {})

    def modify(self, **kwargs):
        return _FakeMethod(self._log, "modify", {})

    def batchDelete(self, **kwargs):
        return _FakeMethod(self._log, "batchDelete", {})

    def batchModify(self, **kwargs):
        return _FakeMethod(self._log, "batchModify", {})

    def import_(self, **kwargs):
        return _FakeMethod(self._log, "import", {})


class _FakeService:
    def __init__(self):
        self.calls = []

    def users(self):
        return self

    def messages(self):
        return _FakeMessages(self.calls)


class TestReadOnlyBoundary(unittest.TestCase):
    def setUp(self):
        self.service = _FakeService()
        self.client = GmailReadOnly(self.service)

    def test_list_only_calls_list(self):
        messages = self.client.list_messages("from:ali", max_results=5)
        self.assertEqual(len(messages), 2)
        self.assertEqual(self.service.calls, ["list"])

    def test_get_only_calls_get(self):
        message = self.client.get_message("m1")
        self.assertEqual(message["id"], "m1")
        self.assertEqual(self.service.calls, ["get"])

    def test_search_only_calls_list_then_get(self):
        self.client.search("newer:2026/12/01", max_results=2)
        self.assertEqual(self.service.calls, ["list", "get", "get"])

    def test_no_forbidden_operation_is_ever_called(self):
        # A full session: list, read, search.
        self.client.list_messages("in:inbox")
        self.client.get_message("m1")
        self.client.search("from:ali")
        forbidden_called = set(self.service.calls) & set(FORBIDDEN_OPS)
        self.assertEqual(forbidden_called, set())
        self.assertTrue(set(self.service.calls) <= {"list", "get"})

    def test_call_rejects_send(self):
        with self.assertRaises(ReadOnlyViolationError):
            self.client._call("send", userId="me", body={})
        self.assertEqual(self.service.calls, [])

    def test_call_rejects_delete_and_modify(self):
        for op in ("delete", "trash", "modify", "batchDelete", "batchModify"):
            with self.assertRaises(ReadOnlyViolationError, msg=op):
                self.client._call(op, userId="me", id="m1")
        self.assertEqual(self.service.calls, [])

    def test_scope_is_readonly(self):
        self.assertEqual(
            READONLY_SCOPE, "https://www.googleapis.com/auth/gmail.readonly"
        )
        self.assertNotIn("modify", READONLY_SCOPE)
        self.assertNotIn("send", READONLY_SCOPE)

    def test_empty_message_id_rejected(self):
        with self.assertRaises(ValueError):
            self.client.get_message("")

    def test_invalid_max_results_rejected(self):
        with self.assertRaises(ValueError):
            self.client.list_messages("in:inbox", max_results=0)


if __name__ == "__main__":
    unittest.main()
