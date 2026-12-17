"""Tests for the Blogger read-only client.

No network, no credentials, no real Google account: every test uses a
fake service that records every (resource, operation) pair it is asked
to perform. The tests prove the read-only boundary in three ways:

1. Normal use only ever calls ``blogs.get``, ``blogs.listByUser``,
   ``posts.list`` and ``posts.get``.
2. The client refuses any other operation (``_call`` raises
   ``ReadOnlyViolationError``), even if the fake service offers it.
3. The recorded call log of a full session contains no forbidden
   operation — insert, update, delete, publish, revert, etc. — at all.

Run: ``python3 -m unittest discover -s integrations/blogger_readonly -v``
from the repository root.
"""

import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent.parent))

from integrations.blogger_readonly import (
    FORBIDDEN_OPS,
    READONLY_SCOPE,
    BloggerReadOnly,
    ReadOnlyViolationError,
)

_FAKE_BLOG = {
    "id": "b1",
    "name": "Test blog",
    "url": "https://testblog.blogspot.com/",
}

_FAKE_POST = {
    "id": "p1",
    "blog": {"id": "b1"},
    "title": "First post",
    "content": "<p>Hello <b>world</b></p><p>Second line</p>",
    "url": "https://testblog.blogspot.com/2026/12/first-post.html",
    "status": "LIVE",
    "labels": ["test"],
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


class _FakeBlogs:
    """A blogs resource that offers read AND write operations."""

    def __init__(self, log):
        self._log = log
        self.last_get_kwargs = None
        self.last_list_kwargs = None

    def _method(self, name, response):
        return _FakeMethod(self._log, "blogs." + name, response)

    def get(self, **kwargs):
        self.last_get_kwargs = kwargs
        return self._method("get", dict(_FAKE_BLOG))(**kwargs)

    def listByUser(self, **kwargs):
        self.last_list_kwargs = kwargs
        return self._method("listByUser", {"items": [dict(_FAKE_BLOG)]})(**kwargs)

    def getByUrl(self, **kwargs):
        return self._method("getByUrl", dict(_FAKE_BLOG))(**kwargs)

    def insert(self, **kwargs):
        return self._method("insert", {})(**kwargs)

    def update(self, **kwargs):
        return self._method("update", {})(**kwargs)

    def delete(self, **kwargs):
        return self._method("delete", {})(**kwargs)

    def patch(self, **kwargs):
        return self._method("patch", {})(**kwargs)


class _FakePosts:
    """A posts resource that offers read AND write operations."""

    def __init__(self, log):
        self._log = log
        self.last_list_kwargs = None
        self.last_get_kwargs = None

    def _method(self, name, response):
        return _FakeMethod(self._log, "posts." + name, response)

    def list(self, **kwargs):
        self.last_list_kwargs = kwargs
        return self._method("list", {"items": [dict(_FAKE_POST)]})(**kwargs)

    def get(self, **kwargs):
        self.last_get_kwargs = kwargs
        return self._method("get", dict(_FAKE_POST))(**kwargs)

    def getByPath(self, **kwargs):
        return self._method("getByPath", dict(_FAKE_POST))(**kwargs)

    def search(self, **kwargs):
        return self._method("search", {"items": []})(**kwargs)

    def insert(self, **kwargs):
        return self._method("insert", {})(**kwargs)

    def update(self, **kwargs):
        return self._method("update", {})(**kwargs)

    def patch(self, **kwargs):
        return self._method("patch", {})(**kwargs)

    def delete(self, **kwargs):
        return self._method("delete", {})(**kwargs)

    def publish(self, **kwargs):
        return self._method("publish", {})(**kwargs)

    def revert(self, **kwargs):
        return self._method("revert", {})(**kwargs)


class _FakeComments:
    """A comments resource — entirely out of the read-only set."""

    def __init__(self, log):
        self._log = log

    def _method(self, name, response):
        return _FakeMethod(self._log, "comments." + name, response)

    def list(self, **kwargs):
        return self._method("list", {"comments": []})(**kwargs)

    def get(self, **kwargs):
        return self._method("get", {})(**kwargs)

    def approve(self, **kwargs):
        return self._method("approve", {})(**kwargs)

    def markAsSpam(self, **kwargs):
        return self._method("markAsSpam", {})(**kwargs)

    def delete(self, **kwargs):
        return self._method("delete", {})(**kwargs)


class _FakePages:
    """A pages resource — entirely out of the read-only set."""

    def __init__(self, log):
        self._log = log

    def _method(self, name, response):
        return _FakeMethod(self._log, "pages." + name, response)

    def list(self, **kwargs):
        return self._method("list", {"items": []})(**kwargs)

    def get(self, **kwargs):
        return self._method("get", {})(**kwargs)

    def insert(self, **kwargs):
        return self._method("insert", {})(**kwargs)

    def update(self, **kwargs):
        return self._method("update", {})(**kwargs)

    def delete(self, **kwargs):
        return self._method("delete", {})(**kwargs)


class _FakeService:
    def __init__(self):
        self.calls = []
        self._blogs = _FakeBlogs(self.calls)
        self._posts = _FakePosts(self.calls)

    def blogs(self):
        return self._blogs

    def posts(self):
        return self._posts

    def comments(self):
        return _FakeComments(self.calls)

    def pages(self):
        return _FakePages(self.calls)


class TestReadOnlyBoundary(unittest.TestCase):
    def setUp(self):
        self.service = _FakeService()
        self.client = BloggerReadOnly(self.service)

    def test_get_blog_only_calls_blogs_get(self):
        blog = self.client.get_blog("b1")
        self.assertEqual(blog["name"], "Test blog")
        self.assertEqual(self.service.calls, ["blogs.get"])
        self.assertEqual(
            self.service._blogs.last_get_kwargs,
            {"blogId": "b1"},
        )

    def test_list_blogs_only_calls_blogs_list_by_user(self):
        blogs = self.client.list_blogs(page_size=5)
        self.assertEqual(len(blogs), 1)
        self.assertEqual(blogs[0]["id"], "b1")
        self.assertEqual(self.service.calls, ["blogs.listByUser"])
        self.assertEqual(
            self.service._blogs.last_list_kwargs["userId"], "self"
        )
        self.assertEqual(
            self.service._blogs.last_list_kwargs["maxResults"], 5
        )

    def test_list_posts_only_calls_posts_list(self):
        posts = self.client.list_posts("b1", page_size=5)
        self.assertEqual(len(posts), 1)
        self.assertEqual(posts[0]["id"], "p1")
        self.assertEqual(self.service.calls, ["posts.list"])
        self.assertEqual(
            self.service._posts.last_list_kwargs["blogId"], "b1"
        )
        self.assertFalse(self.service._posts.last_list_kwargs["fetchBodies"])

    def test_list_posts_by_label_only_calls_posts_list(self):
        posts = self.client.list_posts_by_label("b1", "test")
        self.assertEqual(len(posts), 1)
        self.assertEqual(self.service.calls, ["posts.list"])
        self.assertEqual(
            self.service._posts.last_list_kwargs["labels"], "test"
        )

    def test_get_post_only_calls_posts_get(self):
        post = self.client.get_post("b1", "p1")
        self.assertEqual(post["title"], "First post")
        self.assertEqual(self.service.calls, ["posts.get"])
        self.assertEqual(
            self.service._posts.last_get_kwargs,
            {"blogId": "b1", "postId": "p1"},
        )

    def test_get_post_text_strips_html(self):
        text = self.client.get_post_text("b1", "p1")
        self.assertEqual(text, "Hello worldSecond line")
        # Text extraction is local parsing: still exactly one API call.
        self.assertEqual(self.service.calls, ["posts.get"])

    def test_no_forbidden_operation_is_ever_called(self):
        # A full session: read a blog, list blogs, list posts, filter by
        # label, read a post, extract its text.
        self.client.get_blog("b1")
        self.client.list_blogs()
        self.client.list_posts("b1")
        self.client.list_posts_by_label("b1", "test")
        self.client.get_post("b1", "p1")
        self.client.get_post_text("b1", "p1")
        forbidden_called = {
            call.split(".", 1)[1] for call in self.service.calls
        } & set(FORBIDDEN_OPS)
        self.assertEqual(forbidden_called, set())
        self.assertTrue(set(self.service.calls) <= {
            "blogs.get", "blogs.listByUser", "posts.list", "posts.get",
        })

    def test_call_rejects_write_operations(self):
        for resource, op in (("blogs", "insert"),
                             ("blogs", "update"),
                             ("blogs", "delete"),
                             ("blogs", "patch"),
                             ("blogs", "getByUrl"),
                             ("posts", "insert"),
                             ("posts", "update"),
                             ("posts", "patch"),
                             ("posts", "delete"),
                             ("posts", "publish"),
                             ("posts", "revert"),
                             ("posts", "getByPath"),
                             ("posts", "search"),
                             ("comments", "approve"),
                             ("comments", "markAsSpam"),
                             ("comments", "delete"),
                             ("comments", "list"),
                             ("pages", "insert"),
                             ("pages", "update"),
                             ("pages", "delete")):
            with self.assertRaises(ReadOnlyViolationError, msg="%s.%s" % (resource, op)):
                self.client._call(resource, op, blogId="b1", postId="p1")
        self.assertEqual(self.service.calls, [])

    def test_scope_is_readonly(self):
        self.assertEqual(
            READONLY_SCOPE, "https://www.googleapis.com/auth/blogger.readonly"
        )
        self.assertNotIn("full", READONLY_SCOPE)
        self.assertNotIn("modify", READONLY_SCOPE)

    def test_empty_ids_rejected(self):
        with self.assertRaises(ValueError):
            self.client.get_blog("")
        with self.assertRaises(ValueError):
            self.client.list_posts("")
        with self.assertRaises(ValueError):
            self.client.list_posts_by_label("b1", "")
        with self.assertRaises(ValueError):
            self.client.get_post("b1", "")
        with self.assertRaises(ValueError):
            self.client.get_post("", "p1")
        self.assertEqual(self.service.calls, [])

    def test_invalid_page_size_rejected(self):
        with self.assertRaises(ValueError):
            self.client.list_blogs(page_size=0)
        with self.assertRaises(ValueError):
            self.client.list_posts("b1", page_size=0)
        self.assertEqual(self.service.calls, [])


if __name__ == "__main__":
    unittest.main()
