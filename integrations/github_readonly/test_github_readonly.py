"""Tests for the GitHub REST API read-only client.

No network, no real token, no real GitHub account: every test uses a
fake transport that records every (method, path, token) call it is
asked to perform. The tests prove the read-only boundary in three
ways:

1. Normal use only ever calls GET on the five allowed paths.
2. The client refuses any other operation (``_call`` raises
   ``ReadOnlyViolationError``), even if the fake transport offers it.
3. The recorded call log of a full session contains no forbidden
   operation — POST, PATCH, PUT, DELETE, merge, create, comment, etc.
   — at all. The default transport itself also refuses non-GET
   methods without touching the network, sends the token only as a
   Bearer header when one is supplied, and never leaks it in ``repr``.

Run: ``python3 -m unittest discover -s integrations/github_readonly -v``
from the repository root.
"""

import json
import os
import sys
import unittest
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parent.parent.parent))

from integrations.github_readonly import (
    API_BASE,
    FORBIDDEN_OPS,
    GitHubReadOnly,
    ReadOnlyViolationError,
    build_service,
    issue_titles,
    repo_full_name,
)
from integrations.github_readonly.client import _default_request

_FAKE_REPO = {
    "id": 1,
    "full_name": "alosh-super-agent/ali-super-agent",
    "name": "ali-super-agent",
    "owner": {"login": "alosh-super-agent"},
    "private": False,
}


class _FakeTransport:
    """Records every call and returns a canned response."""

    def __init__(self):
        self.calls = []

    def __call__(self, method, path, token):
        self.calls.append((method, path, token))
        if path.startswith("/repos/o/r/issues"):
            return [{"number": 1, "title": "First issue"}]
        if path.startswith("/repos/o/r/pulls"):
            return [{"number": 2, "title": "First PR"}]
        if path.startswith("/repos/o/r/commits"):
            return [{"sha": "abc123"}]
        if path.startswith("/repos/o/r/contents"):
            return {"name": "README.md", "type": "file"}
        if path.startswith("/repos/o/r"):
            return dict(_FAKE_REPO)
        return {}


class _FakeResponse:
    """Stands in for the object returned by urlopen (context manager)."""

    def __init__(self, payload, request):
        self._payload = payload
        self.request = request

    def __enter__(self):
        return self

    def __exit__(self, *args):
        return False

    def read(self):
        return json.dumps(self._payload).encode("utf-8")


class TestAllowedCalls(unittest.TestCase):
    def setUp(self):
        self.transport = _FakeTransport()
        self.client = GitHubReadOnly(request=self.transport)

    def test_get_repo_calls_get_repo_path(self):
        result = self.client.get_repo("o", "r")
        self.assertEqual(result["full_name"], "alosh-super-agent/ali-super-agent")
        self.assertEqual(
            self.transport.calls,
            [("GET", "/repos/o/r", None)],
        )

    def test_list_issues_calls_get_issues_path(self):
        result = self.client.list_issues("o", "r")
        self.assertEqual(len(result), 1)
        method, path, _ = self.transport.calls[0]
        self.assertEqual(method, "GET")
        self.assertTrue(path.startswith("/repos/o/r/issues?"))
        self.assertIn("state=open", path)
        self.assertIn("per_page=30", path)

    def test_list_pulls_calls_get_pulls_path(self):
        self.client.list_pulls("o", "r", state="all", per_page=5)
        method, path, _ = self.transport.calls[0]
        self.assertEqual(method, "GET")
        self.assertTrue(path.startswith("/repos/o/r/pulls?"))
        self.assertIn("state=all", path)
        self.assertIn("per_page=5", path)

    def test_list_commits_calls_get_commits_path(self):
        self.client.list_commits("o", "r", per_page=10)
        method, path, _ = self.transport.calls[0]
        self.assertEqual(method, "GET")
        self.assertTrue(path.startswith("/repos/o/r/commits?"))
        self.assertIn("per_page=10", path)

    def test_get_contents_calls_get_contents_path(self):
        self.client.get_contents("o", "r", "README.md")
        self.assertEqual(
            self.transport.calls,
            [("GET", "/repos/o/r/contents/README.md", None)],
        )

    def test_get_contents_root_without_path(self):
        self.client.get_contents("o", "r")
        self.assertEqual(
            self.transport.calls,
            [("GET", "/repos/o/r/contents", None)],
        )


class TestReadOnlyBoundary(unittest.TestCase):
    def setUp(self):
        self.transport = _FakeTransport()
        self.client = GitHubReadOnly(request=self.transport)

    def test_create_issue_is_rejected(self):
        with self.assertRaises(ReadOnlyViolationError):
            self.client._call("issues", "create", "/repos/o/r/issues")
        self.assertEqual(self.transport.calls, [])

    def test_merge_pull_is_rejected(self):
        with self.assertRaises(ReadOnlyViolationError):
            self.client._call("pulls", "merge", "/repos/o/r/pulls/2/merge")
        self.assertEqual(self.transport.calls, [])

    def test_delete_repo_is_rejected(self):
        with self.assertRaises(ReadOnlyViolationError):
            self.client._call("repos", "delete", "/repos/o/r")
        self.assertEqual(self.transport.calls, [])

    def test_forbidden_ops_are_all_rejected(self):
        for op in sorted(FORBIDDEN_OPS):
            with self.assertRaises(ReadOnlyViolationError, msg=op):
                self.client._call("repos", op, "/repos/o/r")
        self.assertEqual(self.transport.calls, [])

    def test_full_session_log_contains_only_get(self):
        self.client.get_repo("o", "r")
        self.client.list_issues("o", "r")
        self.client.list_pulls("o", "r")
        self.client.list_commits("o", "r")
        self.client.get_contents("o", "r", "README.md")
        self.assertEqual(len(self.transport.calls), 5)
        for method, path, _ in self.transport.calls:
            self.assertEqual(method, "GET")
            self.assertTrue(path.startswith("/repos/o/r"))


class TestValidation(unittest.TestCase):
    def setUp(self):
        self.client = GitHubReadOnly(request=_FakeTransport())

    def test_empty_owner_rejected(self):
        with self.assertRaises(ValueError):
            self.client.get_repo("", "r")

    def test_empty_repo_rejected(self):
        with self.assertRaises(ValueError):
            self.client.get_repo("o", "")

    def test_invalid_state_rejected(self):
        with self.assertRaises(ValueError):
            self.client.list_issues("o", "r", state="bogus")

    def test_per_page_out_of_range_rejected(self):
        with self.assertRaises(ValueError):
            self.client.list_commits("o", "r", per_page=0)
        with self.assertRaises(ValueError):
            self.client.list_commits("o", "r", per_page=101)


class TestDefaultTransport(unittest.TestCase):
    def test_non_get_rejected_without_network(self):
        with self.assertRaises(ValueError):
            _default_request("POST", "/repos/o/r/issues", None)
        with self.assertRaises(ValueError):
            _default_request("DELETE", "/repos/o/r", None)

    def test_token_sent_as_bearer_header(self):
        seen = {}

        def fake_urlopen(request, timeout=30):
            seen["request"] = request
            return _FakeResponse({"ok": True}, request)

        with mock.patch("urllib.request.urlopen", fake_urlopen):
            result = _default_request("GET", "/repos/o/r", "secret-token")
        self.assertEqual(result, {"ok": True})
        self.assertEqual(
            seen["request"].get_header("Authorization"), "Bearer secret-token"
        )
        self.assertEqual(
            seen["request"].get_header("Accept"), "application/vnd.github+json"
        )
        self.assertEqual(
            seen["request"].full_url, API_BASE + "/repos/o/r"
        )

    def test_no_authorization_header_without_token(self):
        seen = {}

        def fake_urlopen(request, timeout=30):
            seen["request"] = request
            return _FakeResponse({}, request)

        with mock.patch("urllib.request.urlopen", fake_urlopen):
            _default_request("GET", "/repos/o/r", None)
        self.assertIsNone(seen["request"].get_header("Authorization"))


class TestTokenHandling(unittest.TestCase):
    def test_build_service_reads_env_token(self):
        with mock.patch.dict(os.environ, {"GITHUB_TOKEN": "env-token"}):
            client = build_service()
        self.assertEqual(client._token, "env-token")

    def test_build_service_without_token(self):
        with mock.patch.dict(os.environ, {}, clear=True):
            client = build_service()
        self.assertIsNone(client._token)

    def test_explicit_token_beats_env(self):
        with mock.patch.dict(os.environ, {"GITHUB_TOKEN": "env-token"}):
            client = build_service(token="explicit-token")
        self.assertEqual(client._token, "explicit-token")

    def test_repr_never_leaks_token(self):
        client = GitHubReadOnly(token="super-secret-token")
        self.assertNotIn("super-secret-token", repr(client))
        self.assertIn("<redacted>", repr(client))

    def test_token_passed_to_transport(self):
        transport = _FakeTransport()
        client = GitHubReadOnly(token="t-123", request=transport)
        client.get_repo("o", "r")
        self.assertEqual(transport.calls[0][2], "t-123")


class TestLocalHelpers(unittest.TestCase):
    def test_repo_full_name(self):
        self.assertEqual(
            repo_full_name(_FAKE_REPO), "alosh-super-agent/ali-super-agent"
        )
        self.assertEqual(
            repo_full_name({"owner": {"login": "o"}, "name": "r"}), "o/r"
        )

    def test_issue_titles(self):
        issues = [{"title": "A"}, {"title": "B"}, {}]
        self.assertEqual(issue_titles(issues), ["A", "B", ""])
        self.assertEqual(issue_titles([]), [])


if __name__ == "__main__":
    unittest.main()
