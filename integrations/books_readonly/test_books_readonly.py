"""Tests for the Google Books read-only client.

No network, no API key, no real Google account: every test uses a
fake service that records every (resource, operation) pair it is asked
to perform. The tests prove the read-only boundary in three ways:

1. Normal use only ever calls ``volumes.list`` and ``volumes.get``.
2. The client refuses any other operation (``_call`` raises
   ``ReadOnlyViolationError``), even if the fake service offers it.
3. The recorded call log of a full session contains no forbidden
   operation — insert, update, delete, addVolume, mylibrary,
   bookshelves, etc. — at all.

Run: ``python3 -m unittest discover -s integrations/books_readonly -v``
from the repository root (the snapshot directory).
"""

import os
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent.parent))

from integrations.books_readonly import (
    FORBIDDEN_OPS,
    FORBIDDEN_RESOURCES,
    BooksReadOnly,
    ReadOnlyViolationError,
    build_service,
    extract_volume_info,
    volume_titles,
)

_FAKE_VOLUMES = {"items": [
    {"id": "v1", "volumeInfo": {
        "title": "Hamlet",
        "authors": ["William Shakespeare"],
        "publishedDate": "1603",
        "language": "en",
        "pageCount": 200,
    }},
    {"id": "v2", "volumeInfo": {
        "title": "Macbeth",
        "authors": ["William Shakespeare"],
        "publishedDate": "1606",
        "language": "en",
    }},
]}

_FAKE_VOLUME = {
    "id": "v1",
    "volumeInfo": {
        "title": "Hamlet",
        "authors": ["William Shakespeare"],
        "publishedDate": "1603",
        "language": "en",
        "pageCount": 200,
    },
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


class _FakeVolumes:
    """A volumes resource that offers read AND write operations."""

    def __init__(self, log):
        self._log = log
        self.last_list_kwargs = None
        self.last_get_kwargs = None

    def _method(self, name, response):
        return _FakeMethod(self._log, "volumes." + name, response)

    def list(self, **kwargs):
        self.last_list_kwargs = kwargs
        return self._method("list", _FAKE_VOLUMES)(**kwargs)

    def get(self, **kwargs):
        self.last_get_kwargs = kwargs
        return self._method("get", _FAKE_VOLUME)(**kwargs)

    def insert(self, **kwargs):
        return self._method("insert", {})(**kwargs)

    def update(self, **kwargs):
        return self._method("update", {})(**kwargs)

    def delete(self, **kwargs):
        return self._method("delete", {})(**kwargs)


class _FakeMyLibrary:
    """A mylibrary resource — entirely out of the read-only set."""

    def __init__(self, log):
        self._log = log

    def _method(self, name, response):
        return _FakeMethod(self._log, "mylibrary." + name, response)

    def list(self, **kwargs):
        return self._method("list", {"items": []})(**kwargs)

    def addVolume(self, **kwargs):
        return self._method("addVolume", {})(**kwargs)

    def removeVolume(self, **kwargs):
        return self._method("removeVolume", {})(**kwargs)


class _FakeBookshelves:
    """A bookshelves resource — entirely out of the read-only set."""

    def __init__(self, log):
        self._log = log

    def _method(self, name, response):
        return _FakeMethod(self._log, "bookshelves." + name, response)

    def list(self, **kwargs):
        return self._method("list", {"items": []})(**kwargs)

    def get(self, **kwargs):
        return self._method("get", {})(**kwargs)

    def addVolume(self, **kwargs):
        return self._method("addVolume", {})(**kwargs)


class _FakeService:
    def __init__(self):
        self.calls = []
        self._volumes = _FakeVolumes(self.calls)

    def volumes(self):
        return self._volumes

    def mylibrary(self):
        return _FakeMyLibrary(self.calls)

    def bookshelves(self):
        return _FakeBookshelves(self.calls)


class TestReadOnlyBoundary(unittest.TestCase):
    def setUp(self):
        self.service = _FakeService()
        self.client = BooksReadOnly(self.service)

    def test_search_volumes_only_calls_volumes_list(self):
        volumes = self.client.search_volumes("intitle:hamlet")
        self.assertEqual(len(volumes), 2)
        self.assertEqual(volumes[0]["id"], "v1")
        self.assertEqual(self.service.calls, ["volumes.list"])
        self.assertEqual(
            self.service._volumes.last_list_kwargs["q"],
            "intitle:hamlet",
        )

    def test_get_volume_only_calls_volumes_get(self):
        volume = self.client.get_volume("v1")
        self.assertEqual(volume["volumeInfo"]["title"], "Hamlet")
        self.assertEqual(self.service.calls, ["volumes.get"])
        self.assertEqual(
            self.service._volumes.last_get_kwargs,
            {"volumeId": "v1"},
        )

    def test_search_by_author_and_title_only_call_volumes_list(self):
        self.client.search_by_author("shakespeare")
        self.assertIn(
            "inauthor:shakespeare",
            self.service._volumes.last_list_kwargs["q"],
        )
        self.client.search_by_title("hamlet")
        self.assertIn(
            "intitle:hamlet",
            self.service._volumes.last_list_kwargs["q"],
        )
        self.assertEqual(self.service.calls,
                         ["volumes.list", "volumes.list"])

    def test_get_volume_titles_extracts_titles_locally(self):
        titles = self.client.get_volume_titles("intitle:hamlet")
        self.assertEqual(titles, ["Hamlet", "Macbeth"])
        # Title extraction is local parsing: still exactly one API call.
        self.assertEqual(self.service.calls, ["volumes.list"])

    def test_extract_volume_info(self):
        info = extract_volume_info(_FAKE_VOLUME)
        self.assertEqual(info, {
            "id": "v1",
            "title": "Hamlet",
            "authors": ["William Shakespeare"],
            "publishedDate": "1603",
            "language": "en",
            "pageCount": 200,
        })
        # Missing fields are omitted, not None.
        self.assertEqual(
            extract_volume_info(_FAKE_VOLUMES["items"][1]),
            {"id": "v2", "title": "Macbeth",
             "authors": ["William Shakespeare"],
             "publishedDate": "1606", "language": "en"},
        )
        self.assertEqual(volume_titles([]), [])
        self.assertEqual(extract_volume_info({}), {})

    def test_no_forbidden_operation_is_ever_called(self):
        # A full session: search, search by author, search by title,
        # get one volume, extract titles.
        self.client.search_volumes("hamlet")
        self.client.search_by_author("shakespeare")
        self.client.search_by_title("hamlet")
        self.client.get_volume("v1")
        self.client.get_volume_titles("hamlet")
        forbidden_called = {
            call.split(".", 1)[1] for call in self.service.calls
        } & set(FORBIDDEN_OPS)
        self.assertEqual(forbidden_called, set())
        self.assertTrue(set(self.service.calls) <= {
            "volumes.list", "volumes.get",
        })

    def test_call_rejects_write_operations(self):
        for resource, op in (("volumes", "insert"),
                             ("volumes", "update"),
                             ("volumes", "delete"),
                             ("mylibrary", "list"),
                             ("mylibrary", "addVolume"),
                             ("mylibrary", "removeVolume"),
                             ("bookshelves", "list"),
                             ("bookshelves", "get"),
                             ("bookshelves", "addVolume"),
                             ("cloudloading", "addBook"),
                             ("usersettings", "get")):
            with self.assertRaises(ReadOnlyViolationError, msg="%s.%s" % (resource, op)):
                self.client._call(resource, op, volumeId="v1")
        self.assertEqual(self.service.calls, [])

    def test_forbidden_resources_are_covered(self):
        self.assertIn("mylibrary", FORBIDDEN_RESOURCES)
        self.assertIn("bookshelves", FORBIDDEN_RESOURCES)
        for resource in FORBIDDEN_RESOURCES:
            with self.assertRaises(ReadOnlyViolationError, msg=resource):
                self.client._call(resource, "list")
        self.assertEqual(self.service.calls, [])

    def test_empty_inputs_and_bad_page_size_rejected(self):
        with self.assertRaises(ValueError):
            self.client.search_volumes("")
        with self.assertRaises(ValueError):
            self.client.search_volumes("   ")
        with self.assertRaises(ValueError):
            self.client.search_by_author("")
        with self.assertRaises(ValueError):
            self.client.search_by_title("")
        with self.assertRaises(ValueError):
            self.client.get_volume("")
        with self.assertRaises(ValueError):
            self.client.search_volumes("hamlet", max_results=0)
        with self.assertRaises(ValueError):
            self.client.search_volumes("hamlet", max_results=41)
        self.assertEqual(self.service.calls, [])

    def test_build_service_requires_api_key(self):
        env = dict(os.environ)
        os.environ.pop("GOOGLE_BOOKS_API_KEY", None)
        try:
            with self.assertRaises(ValueError):
                build_service()
        finally:
            os.environ.clear()
            os.environ.update(env)


if __name__ == "__main__":
    unittest.main()
