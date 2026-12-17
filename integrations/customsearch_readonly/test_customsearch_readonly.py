"""Tests for the Google Custom Search read-only client.

No network, no credentials, no real API key: every test uses a fake
service that records every (resource, operation) pair it is asked to
perform. The tests prove the read-only boundary in three ways:

1. Normal use only ever calls ``cse.list`` and ``siterestrict.list``.
2. The client refuses any other operation (``_call`` raises
   ``ReadOnlyViolationError``), even if the fake service offers it.
3. The recorded call log of a full session contains no forbidden
   operation — create, update, delete, insert, patch, batchUpdate,
   watch, etc. — at all.

The API key is never stored on the client object and ``build_service``
refuses to run without a key and a search-engine ID.

Run: ``python3 -m unittest discover -s integrations/customsearch_readonly -v``
from the repository root.
"""

import importlib.util
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent.parent))

from integrations.customsearch_readonly import (
    API_KEY_ENV,
    CX_ENV,
    FORBIDDEN_OPS,
    CustomSearchReadOnly,
    ReadOnlyViolationError,
    build_service,
    extract_links,
    extract_results,
    extract_titles,
)

_FAKE_RESPONSE = {
    "kind": "customsearch#search",
    "searchInformation": {"totalResults": "2"},
    "items": [
        {
            "title": "First result",
            "link": "https://example.com/1",
            "snippet": "First snippet",
        },
        {
            "title": "Second result",
            "link": "https://example.com/2",
            "snippet": "Second snippet",
        },
    ],
}

_FAKE_SITE_RESPONSE = {
    "kind": "customsearch#search",
    "searchInformation": {"totalResults": "1"},
    "items": [
        {
            "title": "Site result",
            "link": "https://site.example/page",
            "snippet": "Site snippet",
        },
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


class _FakeSiterestrict:
    """A siterestrict resource that offers read AND write operations."""

    def __init__(self, log):
        self._log = log
        self.last_list_kwargs = None

    def _method(self, name, response):
        return _FakeMethod(self._log, "siterestrict." + name, response)

    def list(self, **kwargs):
        self.last_list_kwargs = kwargs
        return self._method("list", _FAKE_SITE_RESPONSE)(**kwargs)

    def create(self, **kwargs):
        return self._method("create", {})(**kwargs)

    def update(self, **kwargs):
        return self._method("update", {})(**kwargs)

    def delete(self, **kwargs):
        return self._method("delete", {})(**kwargs)


class _FakeCse:
    """A cse resource that offers read AND write operations."""

    def __init__(self, log):
        self._log = log
        self.last_list_kwargs = None
        self._siterestrict = _FakeSiterestrict(log)

    def _method(self, name, response):
        return _FakeMethod(self._log, "cse." + name, response)

    def list(self, **kwargs):
        self.last_list_kwargs = kwargs
        return self._method("list", _FAKE_RESPONSE)(**kwargs)

    def siterestrict(self):
        return self._siterestrict

    def insert(self, **kwargs):
        return self._method("insert", {})(**kwargs)

    def create(self, **kwargs):
        return self._method("create", {})(**kwargs)

    def update(self, **kwargs):
        return self._method("update", {})(**kwargs)

    def patch(self, **kwargs):
        return self._method("patch", {})(**kwargs)

    def delete(self, **kwargs):
        return self._method("delete", {})(**kwargs)

    def batchUpdate(self, **kwargs):
        return self._method("batchUpdate", {})(**kwargs)

    def watch(self, **kwargs):
        return self._method("watch", {})(**kwargs)


class _FakeService:
    def __init__(self):
        self.calls = []
        self._cse = _FakeCse(self.calls)

    def cse(self):
        return self._cse


class TestReadOnlyBoundary(unittest.TestCase):
    def setUp(self):
        self.service = _FakeService()
        self.client = CustomSearchReadOnly(self.service, cx="cx-123")

    def test_search_only_calls_cse_list(self):
        result = self.client.search("python", num=5)
        self.assertEqual(result["searchInformation"]["totalResults"], "2")
        self.assertEqual(self.service.calls, ["cse.list"])
        self.assertEqual(
            self.service._cse.last_list_kwargs,
            {"q": "python", "cx": "cx-123", "num": 5, "start": 1},
        )

    def test_search_siterestrict_only_calls_siterestrict_list(self):
        result = self.client.search_siterestrict("docs", num=3)
        self.assertEqual(result["items"][0]["title"], "Site result")
        self.assertEqual(self.service.calls, ["siterestrict.list"])
        self.assertEqual(
            self.service._cse._siterestrict.last_list_kwargs,
            {"q": "docs", "cx": "cx-123", "num": 3, "start": 1},
        )

    def test_search_titles_extracts_titles_locally(self):
        titles = self.client.search_titles("python")
        self.assertEqual(titles, ["First result", "Second result"])
        # Title extraction is local parsing: still exactly one API call.
        self.assertEqual(self.service.calls, ["cse.list"])

    def test_search_links_and_results_extract_locally(self):
        links = self.client.search_links("python")
        self.assertEqual(
            links, ["https://example.com/1", "https://example.com/2"]
        )
        results = self.client.search_results("python")
        self.assertEqual(results, [
            {"title": "First result",
             "link": "https://example.com/1",
             "snippet": "First snippet"},
            {"title": "Second result",
             "link": "https://example.com/2",
             "snippet": "Second snippet"},
        ])
        self.assertEqual(self.service.calls, ["cse.list", "cse.list"])

    def test_extract_helpers_on_empty_response(self):
        self.assertEqual(extract_titles({}), [])
        self.assertEqual(extract_links({"items": []}), [])
        self.assertEqual(extract_results(None), [])

    def test_no_forbidden_operation_is_ever_called(self):
        # A full session: web search, titles, links, results,
        # site-restricted search.
        self.client.search("python")
        self.client.search_titles("python")
        self.client.search_links("python")
        self.client.search_results("python")
        self.client.search_siterestrict("docs")
        forbidden_called = {
            call.split(".", 1)[1] for call in self.service.calls
        } & set(FORBIDDEN_OPS)
        self.assertEqual(forbidden_called, set())
        self.assertTrue(set(self.service.calls) <= {
            "cse.list", "siterestrict.list",
        })

    def test_call_rejects_write_operations(self):
        for resource, op in (("cse", "insert"), ("cse", "create"),
                             ("cse", "update"), ("cse", "patch"),
                             ("cse", "delete"), ("cse", "batchUpdate"),
                             ("cse", "watch"),
                             ("siterestrict", "create"),
                             ("siterestrict", "update"),
                             ("siterestrict", "delete"),
                             ("unknown", "list")):
            with self.assertRaises(ReadOnlyViolationError,
                                   msg="%s.%s" % (resource, op)):
                self.client._call(resource, op, q="python")
        self.assertEqual(self.service.calls, [])

    def test_empty_query_and_missing_cx_rejected(self):
        with self.assertRaises(ValueError):
            self.client.search("")
        with self.assertRaises(ValueError):
            self.client.search_siterestrict("")
        with self.assertRaises(ValueError):
            CustomSearchReadOnly(self.service, cx="")
        self.assertEqual(self.service.calls, [])

    def test_invalid_num_and_start_rejected(self):
        for bad_num in (0, 11, -1):
            with self.assertRaises(ValueError, msg="num=%s" % bad_num):
                self.client.search("python", num=bad_num)
            with self.assertRaises(ValueError, msg="num=%s" % bad_num):
                self.client.search_siterestrict("docs", num=bad_num)
        with self.assertRaises(ValueError):
            self.client.search("python", start=0)
        with self.assertRaises(ValueError):
            self.client.search_siterestrict("docs", start=0)
        self.assertEqual(self.service.calls, [])

    def test_api_key_never_stored_on_client(self):
        # The client stores only the search-engine ID; it never sees
        # or stores the API key.
        self.assertNotIn("api_key", vars(self.client))
        self.assertNotIn("apiKey", vars(self.client))
        self.assertEqual(self.client._cx, "cx-123")

    def test_build_service_requires_api_key_and_cx(self):
        with self.assertRaises(ValueError):
            build_service()
        with self.assertRaises(ValueError):
            build_service(api_key="key-only")
        with self.assertRaises(ValueError):
            build_service(cx="cx-only")
        self.assertEqual(API_KEY_ENV, "CUSTOMSEARCH_API_KEY")
        self.assertEqual(CX_ENV, "CUSTOMSEARCH_CX")

    def test_build_service_needs_google_api_client(self):
        # In this environment googleapiclient is not installed, so a
        # fully supplied build must fail with setup instructions.
        if importlib.util.find_spec("googleapiclient") is not None:
            self.skipTest("googleapiclient is installed here")
        with self.assertRaises(RuntimeError) as ctx:
            build_service(api_key="key-1", cx="cx-1")
        self.assertIn("google-api-python-client", str(ctx.exception))


if __name__ == "__main__":
    unittest.main()
