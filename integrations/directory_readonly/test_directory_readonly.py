"""Tests for the Google Admin SDK Directory read-only client.

No network, no credentials, no real Google account: every test uses a
fake service that records every (resource, operation) pair it is asked
to perform. The tests prove the read-only boundary in three ways:

1. Normal use only ever calls ``users.list``, ``users.get``,
   ``groups.list`` and ``groups.get``.
2. The client refuses any other operation (``_call`` raises
   ``ReadOnlyViolationError``), even if the fake service offers it.
3. The recorded call log of a full session contains no forbidden
   operation — insert, update, patch, delete, makeAdmin, undelete,
   watch, members operations, etc. — at all.

Run: ``python3 -m unittest discover -s integrations/directory_readonly -v``
from the repository root.
"""

import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent.parent))

from integrations.directory_readonly import (
    FORBIDDEN_OPS,
    GROUP_READONLY_SCOPE,
    READONLY_SCOPES,
    USER_READONLY_SCOPE,
    DirectoryReadOnly,
    ReadOnlyViolationError,
)

_FAKE_USERS = [
    {"id": "u1", "primaryEmail": "ali@example.com",
     "name": {"fullName": "Ali"}},
    {"id": "u2", "primaryEmail": "sara@example.com",
     "name": {"fullName": "Sara"}},
]

_FAKE_GROUPS = [
    {"id": "g1", "email": "team@example.com", "name": "Team"},
    {"id": "g2", "email": "dev@example.com", "name": "Dev"},
]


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


class _FakeUsers:
    """A users resource that offers read AND write operations."""

    def __init__(self, log):
        self._log = log
        self.last_list_kwargs = None
        self.last_get_kwargs = None

    def _method(self, name, response):
        return _FakeMethod(self._log, "users." + name, response)

    def list(self, **kwargs):
        self.last_list_kwargs = kwargs
        return self._method(
            "list", {"users": list(_FAKE_USERS)})(**kwargs)

    def get(self, **kwargs):
        self.last_get_kwargs = kwargs
        return self._method("get", dict(_FAKE_USERS[0]))(**kwargs)

    def insert(self, **kwargs):
        return self._method("insert", {})(**kwargs)

    def update(self, **kwargs):
        return self._method("update", {})(**kwargs)

    def patch(self, **kwargs):
        return self._method("patch", {})(**kwargs)

    def delete(self, **kwargs):
        return self._method("delete", {})(**kwargs)

    def makeAdmin(self, **kwargs):
        return self._method("makeAdmin", {})(**kwargs)

    def undelete(self, **kwargs):
        return self._method("undelete", {})(**kwargs)

    def watch(self, **kwargs):
        return self._method("watch", {})(**kwargs)


class _FakeGroups:
    """A groups resource that offers read AND write operations."""

    def __init__(self, log):
        self._log = log
        self.last_list_kwargs = None
        self.last_get_kwargs = None

    def _method(self, name, response):
        return _FakeMethod(self._log, "groups." + name, response)

    def list(self, **kwargs):
        self.last_list_kwargs = kwargs
        return self._method(
            "list", {"groups": list(_FAKE_GROUPS)})(**kwargs)

    def get(self, **kwargs):
        self.last_get_kwargs = kwargs
        return self._method("get", dict(_FAKE_GROUPS[0]))(**kwargs)

    def insert(self, **kwargs):
        return self._method("insert", {})(**kwargs)

    def update(self, **kwargs):
        return self._method("update", {})(**kwargs)

    def patch(self, **kwargs):
        return self._method("patch", {})(**kwargs)

    def delete(self, **kwargs):
        return self._method("delete", {})(**kwargs)


class _FakeMembers:
    """A members resource — entirely out of the read-only set."""

    def __init__(self, log):
        self._log = log

    def _method(self, name, response):
        return _FakeMethod(self._log, "members." + name, response)

    def list(self, **kwargs):
        return self._method("list", {"members": []})(**kwargs)

    def get(self, **kwargs):
        return self._method("get", {})(**kwargs)

    def insert(self, **kwargs):
        return self._method("insert", {})(**kwargs)

    def delete(self, **kwargs):
        return self._method("delete", {})(**kwargs)


class _FakeService:
    def __init__(self):
        self.calls = []
        self._users = _FakeUsers(self.calls)
        self._groups = _FakeGroups(self.calls)

    def users(self):
        return self._users

    def groups(self):
        return self._groups

    def members(self):
        return _FakeMembers(self.calls)


class TestReadOnlyBoundary(unittest.TestCase):
    def setUp(self):
        self.service = _FakeService()
        self.client = DirectoryReadOnly(self.service)

    def test_list_users_only_calls_users_list(self):
        users = self.client.list_users(domain="example.com")
        self.assertEqual(len(users), 2)
        self.assertEqual(users[0]["primaryEmail"], "ali@example.com")
        self.assertEqual(self.service.calls, ["users.list"])
        self.assertEqual(
            self.service._users.last_list_kwargs["domain"], "example.com"
        )

    def test_get_user_only_calls_users_get(self):
        user = self.client.get_user("ali@example.com")
        self.assertEqual(user["primaryEmail"], "ali@example.com")
        self.assertEqual(self.service.calls, ["users.get"])
        self.assertEqual(
            self.service._users.last_get_kwargs,
            {"userKey": "ali@example.com"},
        )

    def test_list_user_emails_is_local_parsing(self):
        emails = self.client.list_user_emails(domain="example.com")
        self.assertEqual(
            emails, ["ali@example.com", "sara@example.com"]
        )
        # Email extraction is local parsing: still exactly one API call.
        self.assertEqual(self.service.calls, ["users.list"])

    def test_list_groups_only_calls_groups_list(self):
        groups = self.client.list_groups(domain="example.com")
        self.assertEqual(len(groups), 2)
        self.assertEqual(groups[0]["email"], "team@example.com")
        self.assertEqual(self.service.calls, ["groups.list"])
        self.assertEqual(
            self.service._groups.last_list_kwargs["domain"], "example.com"
        )

    def test_get_group_only_calls_groups_get(self):
        group = self.client.get_group("team@example.com")
        self.assertEqual(group["email"], "team@example.com")
        self.assertEqual(self.service.calls, ["groups.get"])
        self.assertEqual(
            self.service._groups.last_get_kwargs,
            {"groupKey": "team@example.com"},
        )

    def test_no_forbidden_operation_is_ever_called(self):
        # A full session: list users, read one user, extract emails,
        # list groups, read one group, filter by query.
        self.client.list_users(domain="example.com")
        self.client.get_user("ali@example.com")
        self.client.list_user_emails(domain="example.com")
        self.client.list_groups(domain="example.com")
        self.client.get_group("team@example.com")
        self.client.list_users(domain="example.com",
                               query="givenName:Ali")
        self.client.list_groups(domain="example.com",
                                query="name:Team")
        forbidden_called = {
            call.split(".", 1)[1] for call in self.service.calls
        } & set(FORBIDDEN_OPS)
        self.assertEqual(forbidden_called, set())
        self.assertTrue(set(self.service.calls) <= {
            "users.list", "users.get", "groups.list", "groups.get",
        })

    def test_call_rejects_write_operations(self):
        for resource, op in (("users", "insert"),
                             ("users", "update"),
                             ("users", "patch"),
                             ("users", "delete"),
                             ("users", "makeAdmin"),
                             ("users", "undelete"),
                             ("users", "watch"),
                             ("groups", "insert"),
                             ("groups", "update"),
                             ("groups", "patch"),
                             ("groups", "delete"),
                             ("members", "list"),
                             ("members", "get"),
                             ("members", "insert"),
                             ("members", "delete")):
            with self.assertRaises(ReadOnlyViolationError,
                                   msg="%s.%s" % (resource, op)):
                self.client._call(resource, op, userKey="ali@example.com")
        self.assertEqual(self.service.calls, [])

    def test_scopes_are_readonly(self):
        self.assertEqual(
            USER_READONLY_SCOPE,
            "https://www.googleapis.com/auth/admin.directory.user.readonly",
        )
        self.assertEqual(
            GROUP_READONLY_SCOPE,
            "https://www.googleapis.com/auth/admin.directory.group.readonly",
        )
        self.assertEqual(
            READONLY_SCOPES, (USER_READONLY_SCOPE, GROUP_READONLY_SCOPE)
        )
        for scope in READONLY_SCOPES:
            self.assertIn("readonly", scope)
            self.assertNotIn("modify", scope)

    def test_empty_keys_rejected(self):
        with self.assertRaises(ValueError):
            self.client.get_user("")
        with self.assertRaises(ValueError):
            self.client.get_group("")
        self.assertEqual(self.service.calls, [])

    def test_invalid_max_results_rejected(self):
        with self.assertRaises(ValueError):
            self.client.list_users(max_results=0)
        with self.assertRaises(ValueError):
            self.client.list_groups(max_results=0)
        self.assertEqual(self.service.calls, [])


if __name__ == "__main__":
    unittest.main()
