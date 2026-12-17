"""Tests for the Google Slides read-only client.

No network, no credentials, no real Google account: every test uses a
fake service that records every (resource, operation) pair it is asked
to perform. The tests prove the read-only boundary in three ways:

1. Normal use only ever calls ``presentations.get`` and
   ``presentations.pages.get``.
2. The client refuses any other operation (``_call`` raises
   ``ReadOnlyViolationError``), even if the fake service offers it.
3. The recorded call log of a full session contains no forbidden
   operation — create, batchUpdate, update, delete, etc. — at all.

Run: ``python3 -m unittest discover -s integrations/slides_readonly -v``
from the repository root.
"""

import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent.parent))

from integrations.slides_readonly import (
    FORBIDDEN_OPS,
    READONLY_SCOPE,
    ReadOnlyViolationError,
    SlidesReadOnly,
)

_FAKE_PRESENTATION = {
    "presentationId": "p1",
    "title": "Test deck",
    "slides": [
        {"objectId": "slide-1", "pageElements": [
            {"shape": {"text": {"textElements": [
                {"textRun": {"content": "Hello "}},
                {"textRun": {"content": "world"}},
            ]}}},
        ]},
        {"objectId": "slide-2", "pageElements": [
            {"shape": {"text": {"textElements": [
                {"textRun": {"content": "Second slide"}},
            ]}}},
            {"table": {"tableRows": [
                {"tableCells": [{"text": {"textElements": [
                    {"textRun": {"content": "cell one"}},
                ]}}]},
            ]}},
        ]},
    ],
}

_FAKE_PAGE = {
    "objectId": "slide-1",
    "pageElements": [
        {"shape": {"text": {"textElements": [
            {"textRun": {"content": "Only this slide"}},
        ]}}},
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


class _FakePages:
    """A pages resource that offers read AND write operations."""

    def __init__(self, log):
        self._log = log
        self.last_get_kwargs = None

    def _method(self, name, response):
        return _FakeMethod(self._log, "presentations.pages." + name, response)

    def get(self, **kwargs):
        self.last_get_kwargs = kwargs
        return self._method("get", _FAKE_PAGE)(**kwargs)

    def create(self, **kwargs):
        return self._method("create", {})(**kwargs)

    def delete(self, **kwargs):
        return self._method("delete", {})(**kwargs)


class _FakePresentations:
    """A presentations resource that offers read AND write operations."""

    def __init__(self, log):
        self._log = log
        self.last_get_kwargs = None
        self._pages = _FakePages(log)

    def _method(self, name, response):
        return _FakeMethod(self._log, "presentations." + name, response)

    def get(self, **kwargs):
        self.last_get_kwargs = kwargs
        return self._method("get", _FAKE_PRESENTATION)(**kwargs)

    def create(self, **kwargs):
        return self._method("create", {})(**kwargs)

    def batchUpdate(self, **kwargs):
        return self._method("batchUpdate", {})(**kwargs)

    def delete(self, **kwargs):
        return self._method("delete", {})(**kwargs)

    def pages(self):
        return self._pages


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
        self._presentations = _FakePresentations(self.calls)

    def presentations(self):
        return self._presentations

    def comments(self):
        return _FakeComments(self.calls)


class TestReadOnlyBoundary(unittest.TestCase):
    def setUp(self):
        self.service = _FakeService()
        self.client = SlidesReadOnly(self.service)

    def test_get_presentation_only_calls_presentations_get(self):
        deck = self.client.get_presentation("p1")
        self.assertEqual(deck["title"], "Test deck")
        self.assertEqual(self.service.calls, ["presentations.get"])
        self.assertEqual(
            self.service._presentations.last_get_kwargs,
            {"presentationId": "p1"},
        )

    def test_get_presentation_with_fields(self):
        deck = self.client.get_presentation("p1", fields="slides")
        self.assertEqual(deck["title"], "Test deck")
        self.assertEqual(self.service.calls, ["presentations.get"])
        self.assertEqual(
            self.service._presentations.last_get_kwargs,
            {"presentationId": "p1", "fields": "slides"},
        )

    def test_get_page_only_calls_pages_get(self):
        page = self.client.get_page("p1", "slide-1")
        self.assertEqual(page["objectId"], "slide-1")
        self.assertEqual(self.service.calls, ["presentations.pages.get"])
        self.assertEqual(
            self.service._presentations._pages.last_get_kwargs,
            {"presentationId": "p1", "pageObjectId": "slide-1"},
        )

    def test_get_presentation_text_extracts_text(self):
        text = self.client.get_presentation_text("p1")
        self.assertEqual(text, "Hello world\nSecond slide\ncell one")
        # Text extraction is local parsing: still exactly one API call.
        self.assertEqual(self.service.calls, ["presentations.get"])

    def test_no_forbidden_operation_is_ever_called(self):
        # A full session: read a presentation, extract its text, read a
        # page, read the presentation again with fields.
        self.client.get_presentation("p1")
        self.client.get_presentation_text("p1")
        self.client.get_page("p1", "slide-1")
        self.client.get_presentation("p1", fields="title")
        forbidden_called = {
            call.rsplit(".", 1)[-1] for call in self.service.calls
        } & set(FORBIDDEN_OPS)
        self.assertEqual(forbidden_called, set())
        self.assertTrue(set(self.service.calls) <= {
            "presentations.get", "presentations.pages.get",
        })

    def test_call_rejects_write_operations(self):
        for resource, op in (("presentations", "create"),
                             ("presentations", "batchUpdate"),
                             ("presentations", "delete"),
                             ("pages", "create"),
                             ("pages", "delete"),
                             ("comments", "create"),
                             ("comments", "delete"),
                             ("comments", "list")):
            with self.assertRaises(ReadOnlyViolationError, msg="%s.%s" % (resource, op)):
                self.client._call(resource, op, presentationId="p1")
        self.assertEqual(self.service.calls, [])

    def test_scope_is_readonly(self):
        self.assertEqual(
            READONLY_SCOPE,
            "https://www.googleapis.com/auth/presentations.readonly",
        )
        self.assertNotIn("full", READONLY_SCOPE)
        self.assertNotIn("modify", READONLY_SCOPE)

    def test_empty_presentation_id_rejected(self):
        with self.assertRaises(ValueError):
            self.client.get_presentation("")
        with self.assertRaises(ValueError):
            self.client.get_presentation_text("")
        with self.assertRaises(ValueError):
            self.client.get_page("", "slide-1")
        self.assertEqual(self.service.calls, [])

    def test_empty_page_object_id_rejected(self):
        with self.assertRaises(ValueError):
            self.client.get_page("p1", "")
        self.assertEqual(self.service.calls, [])

    def test_extract_text_empty_presentation(self):
        from integrations.slides_readonly import extract_text
        self.assertEqual(extract_text({}), "")
        self.assertEqual(extract_text({"slides": []}), "")
        self.assertEqual(self.service.calls, [])


if __name__ == "__main__":
    unittest.main()
