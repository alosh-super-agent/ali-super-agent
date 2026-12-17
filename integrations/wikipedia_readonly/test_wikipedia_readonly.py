"""Tests for the Wikipedia read-only client.

No network, no API key, no real Wikipedia account: every test uses a
fake transport that records every (method, url, params) call it is
asked to perform. The tests prove the read-only boundary in three
ways:

1. Normal use only ever issues GET to the four allowed endpoints
   (REST summary, Action API search / extracts / langlinks).
2. The client refuses any other operation (``_call`` raises
   ``ReadOnlyViolationError``), even if the fake transport offers it.
3. The recorded call log of a full session contains no forbidden
   operation — edit, upload, delete, move, protect, block, POST,
   PUT — at all, and no URL outside ``*.wikipedia.org``.

Run: ``python3 -m unittest discover -s integrations/wikipedia_readonly -v``
from the repository root (the snapshot directory).
"""

import os
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent.parent))

from integrations.wikipedia_readonly import (
    DEFAULT_USER_AGENT,
    FORBIDDEN_OPS,
    ReadOnlyViolationError,
    WikipediaReadOnly,
    build_client,
    extract_langlinks,
    extract_search_titles,
    extract_text,
)
from integrations.wikipedia_readonly.client import _default_request

_FAKE_SUMMARY = {
    "title": "Damascus",
    "extract": "Damascus is the capital of Syria.",
    "lang": "en",
}

_FAKE_SEARCH = {
    "query": {
        "search": [
            {"title": "Damascus", "pageid": 1,
             "snippet": "capital of <b>Syria</b>"},
            {"title": "Damascus Governorate", "pageid": 2,
             "snippet": "a governorate of Syria"},
        ]
    }
}

_FAKE_EXTRACT = {
    "query": {
        "pages": [
            {"pageid": 1, "title": "Damascus",
             "extract": "Damascus is the capital of Syria."}
        ]
    }
}

_FAKE_LANGLINKS = {
    "query": {
        "pages": [
            {"pageid": 1, "title": "Damascus",
             "langlinks": [
                 {"lang": "ar", "title": "دمشق",
                  "url": "https://ar.wikipedia.org/wiki/دمشق"},
                 {"lang": "fr", "title": "Damas",
                  "url": "https://fr.wikipedia.org/wiki/Damas"},
             ]}
        ]
    }
}


class FakeRequest:
    """Fake transport: records every call, returns canned payloads.

    Returns a payload based on which allowed endpoint the URL targets,
    and fails loudly on any other URL — so a test fails if the client
    ever tries to call anything else.
    """

    def __init__(self):
        self.calls = []

    def __call__(self, method, url, params):
        self.calls.append((method, url, dict(params)))
        if "api/rest_v1/page/summary/" in url:
            return dict(_FAKE_SUMMARY)
        if params.get("list") == "search":
            return dict(_FAKE_SEARCH)
        if params.get("prop") == "extracts":
            return dict(_FAKE_EXTRACT)
        if params.get("prop") == "langlinks":
            return dict(_FAKE_LANGLINKS)
        raise AssertionError("unexpected URL in fake transport: %r" % (url,))


def _make_client():
    return WikipediaReadOnly(language="en", request=FakeRequest())


class TestSummary(unittest.TestCase):
    def test_get_summary_uses_rest_get_only(self):
        client = _make_client()
        result = client.get_summary("Damascus")
        self.assertEqual(result["title"], "Damascus")
        self.assertEqual(result["extract"], "Damascus is the capital of Syria.")
        self.assertEqual(len(client._request.calls), 1)
        method, url, params = client._request.calls[0]
        self.assertEqual(method, "GET")
        self.assertEqual(
            url,
            "https://en.wikipedia.org/api/rest_v1/page/summary/Damascus",
        )
        self.assertEqual(params, {})

    def test_get_summary_quotes_title_and_uses_language(self):
        client = _make_client()
        client.get_summary("ألبرت أينشتاين", lang="ar")
        method, url, params = client._request.calls[0]
        self.assertEqual(method, "GET")
        self.assertTrue(url.startswith("https://ar.wikipedia.org/"))
        self.assertIn("api/rest_v1/page/summary/", url)
        self.assertNotIn(" ", url)

    def test_get_summary_rejects_empty_title(self):
        client = _make_client()
        with self.assertRaises(ValueError):
            client.get_summary("  ")
        self.assertEqual(client._request.calls, [])


class TestSearch(unittest.TestCase):
    def test_search_uses_action_api_search_only(self):
        client = _make_client()
        results = client.search("Damascus", limit=2)
        self.assertEqual(len(results), 2)
        self.assertEqual(results[0]["title"], "Damascus")
        method, url, params = client._request.calls[0]
        self.assertEqual(method, "GET")
        self.assertEqual(url, "https://en.wikipedia.org/w/api.php")
        self.assertEqual(params["action"], "query")
        self.assertEqual(params["list"], "search")
        self.assertEqual(params["srsearch"], "Damascus")
        self.assertEqual(params["srlimit"], 2)
        self.assertEqual(params["format"], "json")

    def test_search_titles_is_local_parsing(self):
        client = _make_client()
        titles = client.search_titles("Damascus")
        self.assertEqual(titles, ["Damascus", "Damascus Governorate"])
        self.assertEqual(len(client._request.calls), 1)

    def test_search_rejects_empty_query_and_bad_limit(self):
        client = _make_client()
        with self.assertRaises(ValueError):
            client.search("")
        with self.assertRaises(ValueError):
            client.search("x", limit=0)
        with self.assertRaises(ValueError):
            client.search("x", limit=51)
        self.assertEqual(client._request.calls, [])


class TestExtractAndLanglinks(unittest.TestCase):
    def test_get_extract_uses_extracts_only(self):
        client = _make_client()
        text = client.get_extract("Damascus")
        self.assertEqual(text, "Damascus is the capital of Syria.")
        method, url, params = client._request.calls[0]
        self.assertEqual(method, "GET")
        self.assertEqual(url, "https://en.wikipedia.org/w/api.php")
        self.assertEqual(params["prop"], "extracts")
        self.assertEqual(params["explaintext"], "1")
        self.assertEqual(params["titles"], "Damascus")

    def test_get_langlinks_uses_langlinks_only(self):
        client = _make_client()
        links = client.get_langlinks("Damascus")
        self.assertEqual(
            [link["lang"] for link in links], ["ar", "fr"]
        )
        self.assertEqual(links[0]["title"], "دمشق")
        method, url, params = client._request.calls[0]
        self.assertEqual(method, "GET")
        self.assertEqual(params["prop"], "langlinks")
        self.assertEqual(params["titles"], "Damascus")


class TestReadOnlyBoundary(unittest.TestCase):
    def test_forbidden_operations_raise_before_any_request(self):
        client = _make_client()
        for op in ("edit", "upload", "delete", "move", "protect",
                   "block", "create", "update", "insert"):
            with self.assertRaises(ReadOnlyViolationError):
                client._call(
                    op, "post",
                    "https://en.wikipedia.org/w/api.php", {},
                )
            with self.assertRaises(ReadOnlyViolationError):
                client._call(
                    "summary", op,
                    "https://en.wikipedia.org/w/api.php", {},
                )
        self.assertEqual(client._request.calls, [])

    def test_full_session_log_has_only_allowed_calls(self):
        client = _make_client()
        client.get_summary("Damascus")
        client.search("Damascus")
        client.get_extract("Damascus")
        client.get_langlinks("Damascus")
        self.assertEqual(len(client._request.calls), 4)
        for method, url, params in client._request.calls:
            self.assertEqual(method, "GET")
            self.assertIn("wikipedia.org", url)
            blob = url + str(params)
            for forbidden in FORBIDDEN_OPS:
                self.assertNotIn(forbidden, blob)
        self.assertTrue(
            any("rest_v1/page/summary" in url for _, url, _ in client._request.calls)
        )
        self.assertTrue(
            any(p.get("list") == "search" for _, _, p in client._request.calls)
        )

    def test_forbidden_ops_constant_lists_edit_endpoints(self):
        for op in ("edit", "upload", "delete", "move", "protect", "block"):
            self.assertIn(op, FORBIDDEN_OPS)


class TestTransportAndValidation(unittest.TestCase):
    def test_default_request_refuses_non_get_without_network(self):
        with self.assertRaises(ValueError):
            _default_request(
                "POST",
                "https://en.wikipedia.org/w/api.php",
                {"action": "query"},
            )

    def test_default_request_refuses_non_wikipedia_host(self):
        with self.assertRaises(ValueError):
            _default_request(
                "GET", "https://example.com/w/api.php", {}
            )
        with self.assertRaises(ValueError):
            _default_request(
                "GET", "http://en.wikipedia.org/w/api.php", {}
            )

    def test_bad_language_rejected(self):
        with self.assertRaises(ValueError):
            WikipediaReadOnly(language="EN")
        with self.assertRaises(ValueError):
            WikipediaReadOnly(language="english")
        with self.assertRaises(ValueError):
            _make_client().search("x", lang="e1")

    def test_build_client_defaults(self):
        client = build_client()
        self.assertEqual(client.language, "en")
        self.assertIs(client._request, _default_request)
        self.assertTrue(DEFAULT_USER_AGENT.startswith("OrionSuperAgent/"))
        arabic = build_client(language="ar")
        self.assertEqual(arabic.language, "ar")

    def test_extract_helpers_are_local_parsing(self):
        self.assertEqual(
            extract_search_titles(_FAKE_SEARCH["query"]["search"]),
            ["Damascus", "Damascus Governorate"],
        )
        self.assertEqual(extract_text(_FAKE_EXTRACT), "Damascus is the capital of Syria.")
        self.assertEqual(extract_text({"query": {"pages": []}}), "")
        self.assertEqual(
            [link["lang"] for link in extract_langlinks(_FAKE_LANGLINKS)],
            ["ar", "fr"],
        )
        self.assertEqual(extract_langlinks({"query": {"pages": []}}), [])


if __name__ == "__main__":
    unittest.main()
