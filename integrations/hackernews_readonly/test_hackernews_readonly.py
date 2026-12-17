"""Tests for the Hacker News read-only client.

No network, no credentials, no real service: every test uses a fake
transport that records every (method, url) pair it is asked to
perform, and answers with sample story/item JSON fixtures shaped like
the real Hacker News API. The tests prove the read-only boundary in
three ways:

1. Normal use only ever issues HTTP GET requests.
2. The client refuses any non-GET operation (``_call`` raises
   ``ReadOnlyViolationError``), even if the fake transport offers it.
3. The recorded call log of a full session contains no forbidden
   method — POST, PUT, DELETE, PATCH, etc. — at all.

Run: ``python3 -m unittest discover -s integrations/hackernews_readonly -v``
from the snapshot root.
"""

import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent.parent))

from integrations.hackernews_readonly import (
    BASE_URL,
    FORBIDDEN_METHODS,
    HackerNewsReadOnly,
    ReadOnlyViolationError,
    build_client,
    extract_title,
    extract_url,
    flatten_comments,
)

# Sample fixtures, shaped like the real Hacker News API responses.
_STORY_8863 = {
    "by": "dhouston",
    "descendants": 71,
    "id": 8863,
    "kids": [8952, 9224, 8917],
    "score": 111,
    "time": 1175714200,
    "title": "My YC app: Dropbox - Throw away your USB drive",
    "type": "story",
    "url": "http://www.getdropbox.com/u/2/screencast.html",
}

_STORY_2921983 = {
    "by": "someone",
    "descendants": 4,
    "id": 2921983,
    "kids": [],
    "score": 42,
    "time": 1637320000,
    "title": "Second story",
    "type": "story",
    "url": "https://example.com/second",
}

_COMMENT_8952 = {
    "by": "norvig",
    "id": 8952,
    "kids": [9130],
    "parent": 8863,
    "text": "I wrote a comment here.",
    "time": 1175717589,
    "type": "comment",
}

_COMMENT_9224 = {
    "by": "reader",
    "id": 9224,
    "parent": 8863,
    "text": "Another comment.",
    "time": 1175718000,
    "type": "comment",
}

_COMMENT_8917 = {
    "by": "third",
    "id": 8917,
    "kids": [],
    "parent": 8863,
    "text": "Third comment, no replies.",
    "time": 1175718100,
    "type": "comment",
}

_COMMENT_9130 = {
    "by": "grandchild",
    "id": 9130,
    "kids": [],
    "parent": 8952,
    "text": "A reply to the first comment.",
    "time": 1175719000,
    "type": "comment",
}

_TOP_IDS = [8863, 2921983, 121003, 192327, 116041]

_FIXTURES = {
    BASE_URL + "/topstories.json": _TOP_IDS,
    BASE_URL + "/newstories.json": [2921983, 8863],
    BASE_URL + "/beststories.json": [8863],
    BASE_URL + "/item/8863.json": _STORY_8863,
    BASE_URL + "/item/2921983.json": _STORY_2921983,
    BASE_URL + "/item/8952.json": _COMMENT_8952,
    BASE_URL + "/item/9224.json": _COMMENT_9224,
    BASE_URL + "/item/8917.json": _COMMENT_8917,
    BASE_URL + "/item/9130.json": _COMMENT_9130,
}


class _FakeTransport:
    """Records every request and answers from fixtures (no network)."""

    def __init__(self, fixtures=None, status=200):
        self.calls = []  # list of (method, url) tuples
        self._fixtures = dict(_FIXTURES if fixtures is None else fixtures)
        self._status = status
        self.last_headers = None

    def get(self, url, headers):
        self.calls.append(("GET", url))
        self.last_headers = headers
        import json as _json

        payload = self._fixtures.get(url)
        if payload is None:
            return 404, b"null"
        return self._status, _json.dumps(payload).encode("utf-8")


class TestReadOnlyBoundary(unittest.TestCase):
    def setUp(self):
        self.transport = _FakeTransport()
        self.client = HackerNewsReadOnly(transport=self.transport)

    def _methods_used(self):
        return {method for method, _url in self.transport.calls}

    def test_get_top_stories_only_issues_get(self):
        stories = self.client.get_top_stories(2)
        self.assertEqual(len(stories), 2)
        self.assertEqual(stories[0]["id"], 8863)
        self.assertEqual(stories[1]["id"], 2921983)
        self.assertEqual(self._methods_used(), {"GET"})
        self.assertEqual(
            [url for _m, url in self.transport.calls],
            [
                BASE_URL + "/topstories.json",
                BASE_URL + "/item/8863.json",
                BASE_URL + "/item/2921983.json",
            ],
        )

    def test_get_new_and_best_stories_only_issues_get(self):
        self.assertEqual(
            [s["id"] for s in self.client.get_new_stories(2)],
            [2921983, 8863],
        )
        self.assertEqual(
            [s["id"] for s in self.client.get_best_stories(1)],
            [8863],
        )
        self.assertEqual(self._methods_used(), {"GET"})

    def test_get_item_only_issues_get(self):
        item = self.client.get_item(8863)
        self.assertEqual(item["title"], _STORY_8863["title"])
        self.assertEqual(
            self.transport.calls, [("GET", BASE_URL + "/item/8863.json")]
        )

    def test_get_story_with_comments_depth_one(self):
        story = self.client.get_story_with_comments(8863, depth=1)
        self.assertEqual(story["id"], 8863)
        self.assertEqual(
            [c["id"] for c in story["comments"]], [8952, 9224, 8917]
        )
        # Depth 1: replies of the comments are NOT fetched.
        self.assertEqual(story["comments"][0]["comments"], [])
        self.assertEqual(self._methods_used(), {"GET"})
        self.assertNotIn(
            ("GET", BASE_URL + "/item/9130.json"), self.transport.calls
        )

    def test_get_story_with_comments_depth_two(self):
        story = self.client.get_story_with_comments(8863, depth=2)
        first = story["comments"][0]
        self.assertEqual(first["id"], 8952)
        self.assertEqual([c["id"] for c in first["comments"]], [9130])
        self.assertIn(
            ("GET", BASE_URL + "/item/9130.json"), self.transport.calls
        )
        self.assertEqual(self._methods_used(), {"GET"})

    def test_get_story_with_comments_depth_zero(self):
        story = self.client.get_story_with_comments(8863, depth=0)
        self.assertEqual(story["comments"], [])
        self.assertEqual(
            self.transport.calls, [("GET", BASE_URL + "/item/8863.json")]
        )

    def test_no_forbidden_method_is_ever_called(self):
        # A full session: top stories, newest, best, one item, and a
        # story with two levels of comments.
        self.client.get_top_stories(2)
        self.client.get_new_stories(1)
        self.client.get_best_stories(1)
        self.client.get_item(8863)
        self.client.get_story_with_comments(8863, depth=2)
        forbidden_called = self._methods_used() & set(FORBIDDEN_METHODS)
        self.assertEqual(forbidden_called, set())
        self.assertEqual(self._methods_used(), {"GET"})

    def test_call_rejects_non_get_methods(self):
        for method in ("POST", "PUT", "DELETE", "PATCH", "HEAD", "OPTIONS"):
            with self.assertRaises(ReadOnlyViolationError, msg=method):
                self.client._call("topstories", method)
            with self.assertRaises(ReadOnlyViolationError, msg=method):
                self.client._call("item", method, item_id=8863)
        self.assertEqual(self.transport.calls, [])

    def test_call_rejects_forbidden_endpoints(self):
        for endpoint in ("user", "updates", "maxitem"):
            with self.assertRaises(ReadOnlyViolationError, msg=endpoint):
                self.client._call(endpoint, "GET")
        self.assertEqual(self.transport.calls, [])

    def test_invalid_arguments_rejected_without_network(self):
        with self.assertRaises(ValueError):
            self.client.get_top_stories(0)
        with self.assertRaises(ValueError):
            self.client.get_new_stories(0)
        with self.assertRaises(ValueError):
            self.client.get_item(0)
        with self.assertRaises(ValueError):
            self.client.get_item(-5)
        with self.assertRaises(ValueError):
            self.client.get_item("not-an-id")
        with self.assertRaises(ValueError):
            self.client.get_story_with_comments(8863, depth=-1)
        self.assertEqual(self.transport.calls, [])

    def test_non_200_status_raises(self):
        transport = _FakeTransport(status=500)
        client = HackerNewsReadOnly(transport=transport)
        with self.assertRaises(RuntimeError):
            client.get_item(8863)
        self.assertEqual(
            transport.calls, [("GET", BASE_URL + "/item/8863.json")]
        )

    def test_extract_helpers_are_local_parsing(self):
        self.assertEqual(extract_title(_STORY_8863), _STORY_8863["title"])
        self.assertEqual(extract_url(_STORY_8863), _STORY_8863["url"])
        self.assertEqual(extract_title({}), "")
        story = self.client.get_story_with_comments(8863, depth=2)
        flat = flatten_comments(story)
        self.assertEqual(
            [c["id"] for c in flat], [8952, 9130, 9224, 8917]
        )
        # Helpers make no network call beyond the fetch above.
        self.assertEqual(self._methods_used(), {"GET"})

    def test_user_agent_header_sent(self):
        self.client.get_item(8863)
        self.assertIn("User-Agent", self.transport.last_headers)
        self.assertIn(
            "ali-super-agent", self.transport.last_headers["User-Agent"]
        )

    def test_build_client_needs_no_credentials(self):
        client = build_client()
        self.assertIsInstance(client, HackerNewsReadOnly)


if __name__ == "__main__":
    unittest.main()
