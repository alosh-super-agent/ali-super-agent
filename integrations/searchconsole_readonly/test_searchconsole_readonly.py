"""Tests for the Google Search Console read-only client.

No network, no credentials, no real Google account: every test uses a
fake service that records every (resource, operation) pair it is asked
to perform. The tests prove the read-only boundary in three ways:

1. Normal use only ever calls ``sites.list``, ``sites.get``,
   ``searchanalytics.query`` and ``sitemaps.list``.
2. The client refuses any other operation (``_call`` raises
   ``ReadOnlyViolationError``), even if the fake service offers it.
3. The recorded call log of a full session contains no forbidden
   operation — add, delete, update, submit, etc. — at all.

Run: ``python3 -m unittest discover -s integrations/searchconsole_readonly -v``
from the snapshot root.
"""

import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent.parent))

from integrations.searchconsole_readonly import (
    FORBIDDEN_OPS,
    READONLY_SCOPE,
    ReadOnlyViolationError,
    SearchConsoleReadOnly,
    extract_top_queries,
)

_FAKE_SITES = {"siteEntry": [
    {"siteUrl": "sc-domain:example.com", "permissionLevel": "siteOwner"},
    {"siteUrl": "https://blog.example.com/", "permissionLevel": "siteOwner"},
]}

_FAKE_ANALYTICS = {"rows": [
    {"keys": ["weather today"], "clicks": 120, "impressions": 3400},
    {"keys": ["best hummus recipe"], "clicks": 45, "impressions": 900},
    {"keys": ["news"], "clicks": 300, "impressions": 12000},
]}

_FAKE_SITEMAPS = {"sitemap": [
    {"path": "https://example.com/sitemap.xml", "type": "sitemap"},
    {"path": "https://example.com/sitemap-news.xml", "type": "sitemap"},
]}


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


class _FakeSites:
    """A sites resource that offers read AND write operations."""

    def __init__(self, log):
        self._log = log
        self.last_get_kwargs = None

    def _method(self, name, response):
        return _FakeMethod(self._log, "sites." + name, response)

    def list(self, **kwargs):
        return self._method("list", _FAKE_SITES)(**kwargs)

    def get(self, **kwargs):
        method = self._method("get", _FAKE_SITES["siteEntry"][0])
        self.last_get_kwargs = kwargs
        return method(**kwargs)

    def add(self, **kwargs):
        return self._method("add", {})(**kwargs)

    def delete(self, **kwargs):
        return self._method("delete", {})(**kwargs)


class _FakeSearchAnalytics:
    """A searchanalytics resource (query is read-only)."""

    def __init__(self, log):
        self._log = log
        self.last_query_kwargs = None

    def query(self, **kwargs):
        method = _FakeMethod(
            self._log, "searchanalytics.query", _FAKE_ANALYTICS
        )
        self.last_query_kwargs = kwargs
        return method(**kwargs)


class _FakeSitemaps:
    """A sitemaps resource that offers read AND write operations."""

    def __init__(self, log):
        self._log = log
        self.last_list_kwargs = None

    def _method(self, name, response):
        return _FakeMethod(self._log, "sitemaps." + name, response)

    def list(self, **kwargs):
        self.last_list_kwargs = kwargs
        return self._method("list", _FAKE_SITEMAPS)(**kwargs)

    def get(self, **kwargs):
        return self._method("get", {})(**kwargs)

    def delete(self, **kwargs):
        return self._method("delete", {})(**kwargs)

    def submit(self, **kwargs):
        return self._method("submit", {})(**kwargs)

    def put(self, **kwargs):
        return self._method("put", {})(**kwargs)


class _FakeService:
    def __init__(self):
        self.calls = []
        self._sites = _FakeSites(self.calls)
        self._analytics = _FakeSearchAnalytics(self.calls)
        self._sitemaps = _FakeSitemaps(self.calls)

    def sites(self):
        return self._sites

    def searchanalytics(self):
        return self._analytics

    def sitemaps(self):
        return self._sitemaps


class TestReadOnlyBoundary(unittest.TestCase):
    def setUp(self):
        self.service = _FakeService()
        self.client = SearchConsoleReadOnly(self.service)

    def test_list_sites_only_calls_sites_list(self):
        sites = self.client.list_sites()
        self.assertEqual(len(sites), 2)
        self.assertEqual(sites[0]["siteUrl"], "sc-domain:example.com")
        self.assertEqual(self.service.calls, ["sites.list"])

    def test_get_site_only_calls_sites_get(self):
        site = self.client.get_site("sc-domain:example.com")
        self.assertEqual(site["siteUrl"], "sc-domain:example.com")
        self.assertEqual(self.service.calls, ["sites.get"])
        self.assertEqual(
            self.service._sites.last_get_kwargs,
            {"siteUrl": "sc-domain:example.com"},
        )

    def test_query_search_analytics_only_calls_query(self):
        response = self.client.query_search_analytics(
            "sc-domain:example.com", "2026-11-01", "2026-11-30"
        )
        self.assertEqual(len(response["rows"]), 3)
        self.assertEqual(self.service.calls, ["searchanalytics.query"])
        body = self.service._analytics.last_query_kwargs["body"]
        self.assertEqual(body["startDate"], "2026-11-01")
        self.assertEqual(body["endDate"], "2026-11-30")
        self.assertEqual(body["dimensions"], ["query"])
        self.assertEqual(body["rowLimit"], 10)

    def test_top_queries_ranks_by_clicks_locally(self):
        top = self.client.top_queries(
            "sc-domain:example.com", "2026-11-01", "2026-11-30"
        )
        self.assertEqual(
            [row["query"] for row in top],
            ["news", "weather today", "best hummus recipe"],
        )
        self.assertEqual(top[0]["clicks"], 300)
        # Ranking is local parsing: still exactly one API call.
        self.assertEqual(self.service.calls, ["searchanalytics.query"])

    def test_list_sitemaps_only_calls_sitemaps_list(self):
        sitemaps = self.client.list_sitemaps("sc-domain:example.com")
        self.assertEqual(len(sitemaps), 2)
        self.assertEqual(self.service.calls, ["sitemaps.list"])
        self.assertEqual(
            self.service._sitemaps.last_list_kwargs,
            {"siteUrl": "sc-domain:example.com"},
        )

    def test_no_forbidden_operation_is_ever_called(self):
        # A full session: list sites, get one, query analytics, rank
        # the top queries, list sitemaps.
        self.client.list_sites()
        self.client.get_site("sc-domain:example.com")
        self.client.query_search_analytics(
            "sc-domain:example.com", "2026-11-01", "2026-11-30",
            dimensions=["query", "page"], row_limit=5,
        )
        self.client.top_queries(
            "sc-domain:example.com", "2026-11-01", "2026-11-30"
        )
        self.client.list_sitemaps("sc-domain:example.com")
        forbidden_called = {
            call.split(".", 1)[1] for call in self.service.calls
        } & set(FORBIDDEN_OPS)
        self.assertEqual(forbidden_called, set())
        self.assertTrue(set(self.service.calls) <= {
            "sites.list", "sites.get",
            "searchanalytics.query", "sitemaps.list",
        })

    def test_call_rejects_write_operations(self):
        for resource, op in (("sites", "add"), ("sites", "delete"),
                             ("sitemaps", "delete"), ("sitemaps", "submit"),
                             ("sitemaps", "put"), ("sitemaps", "get"),
                             ("searchanalytics", "add"),
                             ("searchanalytics", "delete")):
            with self.assertRaises(ReadOnlyViolationError, msg="%s.%s" % (resource, op)):
                self.client._call(resource, op, siteUrl="sc-domain:example.com")
        self.assertEqual(self.service.calls, [])

    def test_scope_is_readonly(self):
        self.assertEqual(
            READONLY_SCOPE,
            "https://www.googleapis.com/auth/webmasters.readonly",
        )
        self.assertNotIn("full", READONLY_SCOPE)
        self.assertNotIn("modify", READONLY_SCOPE)

    def test_empty_inputs_rejected(self):
        with self.assertRaises(ValueError):
            self.client.get_site("")
        with self.assertRaises(ValueError):
            self.client.list_sitemaps("")
        with self.assertRaises(ValueError):
            self.client.query_search_analytics(
                "", "2026-11-01", "2026-11-30"
            )
        with self.assertRaises(ValueError):
            self.client.query_search_analytics(
                "sc-domain:example.com", "", "2026-11-30"
            )
        with self.assertRaises(ValueError):
            self.client.query_search_analytics(
                "sc-domain:example.com", "2026-11-01", "2026-11-30",
                row_limit=0,
            )
        self.assertEqual(self.service.calls, [])


if __name__ == "__main__":
    unittest.main()
