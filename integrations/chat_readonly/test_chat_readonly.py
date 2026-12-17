"""Tests for the Google Chat read-only client.

No network, no credentials, no real Google account: every test uses a
fake service that records every (resource, operation) pair it is asked
to perform. The tests prove the read-only boundary in three ways:

1. Normal use only ever calls ``spaces.list``,
   ``spaces.messages.list`` and ``spaces.messages.get``.
2. The client refuses any other operation (``_call`` raises
   ``ReadOnlyViolationError``), even if the fake service offers it.
3. The recorded call log of a full session contains no forbidden
   operation — create, update, delete, membership changes, etc. — at
   all.

Run: ``python3 -m unittest discover -s integrations/chat_readonly -v``
from the snapshot root (~/workspace/repo-work/TASK-016-snapshot).
"""

import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent.parent))

from integrations.chat_readonly import (
    FORBIDDEN_OPS,
    READONLY_SCOPE,
    ChatReadOnly,
    ReadOnlyViolationError,
)

_FAKE_SPACES = {"spaces": [
    {"name": "spaces/AAAA1", "displayName": "Team", "spaceType": "SPACE"},
    {"name": "spaces/AAAA2", "displayName": "Ali and Sara", "spaceType": "DIRECT_MESSAGE"},
]}

_FAKE_MESSAGES = {"messages": [
    {"name": "spaces/AAAA1/messages/BBBB1", "text": "Hello team",
     "sender": {"name": "users/111"}, "createTime": "2026-12-17T10:00:00Z"},
    {"name": "spaces/AAAA1/messages/BBBB2", "text": "Second message",
     "sender": {"name": "users/222"}, "createTime": "2026-12-17T10:05:00Z"},
]}

_FAKE_MESSAGE = {
    "name": "spaces/AAAA1/messages/BBBB1",
    "text": "Hello team",
    "sender": {"name": "users/111"},
    "createTime": "2026-12-17T10:00:00Z",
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


class _FakeMessages:
    """A messages resource that offers read AND write operations."""

    def __init__(self, log):
        self._log = log
        self.last_list_kwargs = None
        self.last_get_kwargs = None

    def _method(self, name, response):
        return _FakeMethod(self._log, "messages." + name, response)

    def list(self, **kwargs):
        self.last_list_kwargs = kwargs
        return self._method("list", _FAKE_MESSAGES)(**kwargs)

    def get(self, **kwargs):
        self.last_get_kwargs = kwargs
        return self._method("get", _FAKE_MESSAGE)(**kwargs)

    def create(self, **kwargs):
        return self._method("create", {})(**kwargs)

    def update(self, **kwargs):
        return self._method("update", {})(**kwargs)

    def delete(self, **kwargs):
        return self._method("delete", {})(**kwargs)

    def patch(self, **kwargs):
        return self._method("patch", {})(**kwargs)


class _FakeSpaces:
    """A spaces resource that offers read AND write operations."""

    def __init__(self, log):
        self._log = log
        self.last_list_kwargs = None
        self._messages = _FakeMessages(log)

    def _method(self, name, response):
        return _FakeMethod(self._log, "spaces." + name, response)

    def list(self, **kwargs):
        self.last_list_kwargs = kwargs
        return self._method("list", _FAKE_SPACES)(**kwargs)

    def get(self, **kwargs):
        return self._method("get", {})(**kwargs)

    def create(self, **kwargs):
        return self._method("create", {})(**kwargs)

    def delete(self, **kwargs):
        return self._method("delete", {})(**kwargs)

    def messages(self):
        return self._messages


class _FakeService:
    def __init__(self):
        self.calls = []
        self._spaces = _FakeSpaces(self.calls)

    def spaces(self):
        return self._spaces


class TestReadOnlyBoundary(unittest.TestCase):
    def setUp(self):
        self.service = _FakeService()
        self.client = ChatReadOnly(self.service)

    def test_list_spaces_only_calls_spaces_list(self):
        spaces = self.client.list_spaces(page_size=5)
        self.assertEqual(len(spaces), 2)
        self.assertEqual(spaces[0]["displayName"], "Team")
        self.assertEqual(self.service.calls, ["spaces.list"])
        self.assertEqual(
            self.service._spaces.last_list_kwargs["pageSize"], 5
        )

    def test_list_messages_only_calls_messages_list(self):
        messages = self.client.list_messages("spaces/AAAA1", page_size=5)
        self.assertEqual(len(messages), 2)
        self.assertEqual(messages[0]["text"], "Hello team")
        self.assertEqual(self.service.calls, ["messages.list"])
        self.assertEqual(
            self.service._spaces._messages.last_list_kwargs["parent"],
            "spaces/AAAA1",
        )

    def test_get_message_only_calls_messages_get(self):
        message = self.client.get_message("spaces/AAAA1/messages/BBBB1")
        self.assertEqual(message["text"], "Hello team")
        self.assertEqual(self.service.calls, ["messages.get"])
        self.assertEqual(
            self.service._spaces._messages.last_get_kwargs,
            {"name": "spaces/AAAA1/messages/BBBB1"},
        )

    def test_get_message_text_extracts_text(self):
        text = self.client.get_message_text("spaces/AAAA1/messages/BBBB1")
        self.assertEqual(text, "Hello team")
        # Text extraction is local parsing: still exactly one API call.
        self.assertEqual(self.service.calls, ["messages.get"])

    def test_no_forbidden_operation_is_ever_called(self):
        # A full session: list spaces, list a space's messages,
        # read one message and its text.
        self.client.list_spaces()
        self.client.list_messages("spaces/AAAA1")
        self.client.get_message("spaces/AAAA1/messages/BBBB1")
        self.client.get_message_text("spaces/AAAA1/messages/BBBB1")
        forbidden_called = {
            call.split(".", 1)[1] for call in self.service.calls
        } & set(FORBIDDEN_OPS)
        self.assertEqual(forbidden_called, set())
        self.assertTrue(set(self.service.calls) <= {
            "spaces.list", "messages.list", "messages.get",
        })

    def test_call_rejects_write_operations(self):
        for resource, op in (("spaces", "create"),
                             ("spaces", "delete"),
                             ("spaces", "get"),
                             ("messages", "create"),
                             ("messages", "update"),
                             ("messages", "delete"),
                             ("messages", "patch")):
            with self.assertRaises(ReadOnlyViolationError, msg="%s.%s" % (resource, op)):
                self.client._call(resource, op, name="spaces/AAAA1")
        self.assertEqual(self.service.calls, [])

    def test_scope_is_readonly(self):
        self.assertEqual(
            READONLY_SCOPE,
            "https://www.googleapis.com/auth/chat.spaces.readonly",
        )
        self.assertNotIn("full", READONLY_SCOPE)
        self.assertNotIn("modify", READONLY_SCOPE)

    def test_empty_names_rejected(self):
        with self.assertRaises(ValueError):
            self.client.list_messages("")
        with self.assertRaises(ValueError):
            self.client.get_message("")
        with self.assertRaises(ValueError):
            self.client.get_message_text("")
        self.assertEqual(self.service.calls, [])

    def test_invalid_page_size_rejected(self):
        with self.assertRaises(ValueError):
            self.client.list_spaces(page_size=0)
        with self.assertRaises(ValueError):
            self.client.list_messages("spaces/AAAA1", page_size=0)
        self.assertEqual(self.service.calls, [])


if __name__ == "__main__":
    unittest.main()
