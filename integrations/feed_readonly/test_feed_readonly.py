"""Tests for the RSS/Atom feed reader (read-only).

No network, no credentials: every test uses a fake transport that
records every (method, url) pair it is asked to perform, plus sample
RSS/Atom XML fixtures. The tests prove the read-only boundary in
three ways:

1. Normal use only ever issues HTTP GET requests.
2. The client refuses any other HTTP method (``_call`` raises
   ``ReadOnlyViolationError``), even if the fake transport offers it.
3. Parsing works for RSS 2.0 and Atom, tolerates missing fields, and
   rejects malformed XML, empty content and unrecognised roots.

Run from the snapshot dir:
``python3 -m unittest discover -s integrations/feed_readonly -v``
"""

import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent.parent))

from integrations.feed_readonly import (
    ALLOWED_METHOD,
    FORBIDDEN_METHODS,
    FeedParseError,
    FeedReadOnly,
    ReadOnlyViolationError,
    build_transport,
    parse_feed,
)

_RSS_FIXTURE = """<?xml version="1.0" encoding="UTF-8"?>
<rss version="2.0">
  <channel>
    <title>Example News</title>
    <link>https://example.com</link>
    <item>
      <title>First story</title>
      <link>https://example.com/1</link>
      <pubDate>Thu, 17 Dec 2026 10:00:00 +0300</pubDate>
      <description>Music and culture news</description>
    </item>
    <item>
      <title>Second story</title>
      <link>https://example.com/2</link>
      <description>Technology update</description>
    </item>
    <item>
      <title>Third story about MUSIC</title>
      <link>https://example.com/3</link>
      <pubDate>Thu, 17 Dec 2026 09:00:00 +0300</pubDate>
    </item>
  </channel>
</rss>
"""

_ATOM_FIXTURE = """<?xml version="1.0" encoding="utf-8"?>
<feed xmlns="http://www.w3.org/2005/Atom">
  <title>Example Blog</title>
  <link rel="alternate" href="https://blog.example.com/"/>
  <entry>
    <title>Atom post one</title>
    <link rel="alternate" href="https://blog.example.com/a1"/>
    <link rel="self" href="https://blog.example.com/a1/self"/>
    <published>2026-12-17T08:00:00Z</published>
    <summary>A post about music</summary>
  </entry>
  <entry>
    <title>Atom post two</title>
    <link href="https://blog.example.com/a2"/>
    <updated>2026-12-16T08:00:00Z</updated>
    <content>Content used when no summary exists</content>
  </entry>
</feed>
"""

_MALFORMED_FIXTURE = "<rss><channel><title>broken"
_UNKNOWN_ROOT_FIXTURE = "<html><body>not a feed</body></html>"


class _FakeTransport:
    """Records every request and returns canned feed XML."""

    def __init__(self, body=_RSS_FIXTURE):
        self.calls = []
        self.body = body

    def request(self, method, url):
        self.calls.append((method, url))
        return self.body


class TestParseRss(unittest.TestCase):
    def test_fetch_rss_only_issues_get(self):
        transport = _FakeTransport(_RSS_FIXTURE)
        client = FeedReadOnly(transport)
        feed = client.fetch("https://example.com/feed.xml")
        self.assertEqual(transport.calls, [
            ("GET", "https://example.com/feed.xml"),
        ])
        self.assertEqual(feed["type"], "rss")
        self.assertEqual(feed["title"], "Example News")
        self.assertEqual(feed["link"], "https://example.com")
        self.assertEqual(len(feed["entries"]), 3)

    def test_rss_entry_fields(self):
        feed = parse_feed(_RSS_FIXTURE)
        first = feed["entries"][0]
        self.assertEqual(first["title"], "First story")
        self.assertEqual(first["link"], "https://example.com/1")
        self.assertEqual(first["published"], "Thu, 17 Dec 2026 10:00:00 +0300")
        self.assertEqual(first["summary"], "Music and culture news")

    def test_rss_missing_fields_become_empty_string(self):
        feed = parse_feed(_RSS_FIXTURE)
        second, third = feed["entries"][1], feed["entries"][2]
        self.assertEqual(second["published"], "")  # no pubDate
        self.assertEqual(third["summary"], "")    # no description


class TestParseAtom(unittest.TestCase):
    def test_fetch_atom_only_issues_get(self):
        transport = _FakeTransport(_ATOM_FIXTURE)
        client = FeedReadOnly(transport)
        feed = client.fetch("https://blog.example.com/atom.xml")
        self.assertEqual(transport.calls, [
            ("GET", "https://blog.example.com/atom.xml"),
        ])
        self.assertEqual(feed["type"], "atom")
        self.assertEqual(feed["title"], "Example Blog")
        self.assertEqual(feed["link"], "https://blog.example.com/")
        self.assertEqual(len(feed["entries"]), 2)

    def test_atom_entry_fields(self):
        feed = parse_feed(_ATOM_FIXTURE)
        first, second = feed["entries"]
        self.assertEqual(first["title"], "Atom post one")
        self.assertEqual(first["link"], "https://blog.example.com/a1")
        self.assertEqual(first["published"], "2026-12-17T08:00:00Z")
        self.assertEqual(first["summary"], "A post about music")
        # No rel=alternate on second link: first href wins; updated
        # is used when published is missing; content backs the summary.
        self.assertEqual(second["link"], "https://blog.example.com/a2")
        self.assertEqual(second["published"], "2026-12-16T08:00:00Z")
        self.assertEqual(second["summary"], "Content used when no summary exists")


class TestParseErrors(unittest.TestCase):
    def test_malformed_xml_raises(self):
        with self.assertRaises(FeedParseError):
            parse_feed(_MALFORMED_FIXTURE)

    def test_empty_content_raises(self):
        for bad in ("", "   ", None):
            with self.assertRaises(FeedParseError, msg=repr(bad)):
                parse_feed(bad)

    def test_unknown_root_raises(self):
        with self.assertRaises(FeedParseError):
            parse_feed(_UNKNOWN_ROOT_FIXTURE)

    def test_rss_without_channel_raises(self):
        with self.assertRaises(FeedParseError):
            parse_feed("<rss version='2.0'></rss>")


class TestFiltering(unittest.TestCase):
    def setUp(self):
        self.transport = _FakeTransport(_RSS_FIXTURE)
        self.client = FeedReadOnly(self.transport)

    def test_get_latest_returns_n_entries_one_get(self):
        latest = self.client.get_latest("https://example.com/feed.xml", n=2)
        self.assertEqual([e["title"] for e in latest],
                         ["First story", "Second story"])
        self.assertEqual(len(self.transport.calls), 1)

    def test_get_latest_more_than_available_returns_all(self):
        latest = self.client.get_latest("https://example.com/feed.xml", n=10)
        self.assertEqual(len(latest), 3)

    def test_search_entries_case_insensitive_title_and_summary(self):
        hits = self.client.search_entries("https://example.com/feed.xml", "music")
        self.assertEqual([e["title"] for e in hits],
                         ["First story", "Third story about MUSIC"])
        self.assertEqual(len(self.transport.calls), 1)

    def test_search_entries_no_match_returns_empty(self):
        hits = self.client.search_entries("https://example.com/feed.xml", "sports")
        self.assertEqual(hits, [])

    def test_full_session_only_issues_get(self):
        self.client.fetch("https://example.com/feed.xml")
        self.client.get_latest("https://example.com/feed.xml", n=2)
        self.client.search_entries("https://example.com/feed.xml", "music")
        self.assertTrue(
            all(method == "GET" for method, _ in self.transport.calls)
        )
        self.assertEqual(len(self.transport.calls), 3)


class TestReadOnlyBoundary(unittest.TestCase):
    def setUp(self):
        self.transport = _FakeTransport(_RSS_FIXTURE)
        self.client = FeedReadOnly(transport=self.transport)

    def test_call_rejects_non_get_methods(self):
        for method in sorted(FORBIDDEN_METHODS):
            with self.assertRaises(
                ReadOnlyViolationError, msg=method
            ):
                self.client._call(method, "https://example.com/feed.xml")
        self.assertEqual(self.transport.calls, [])

    def test_default_transport_rejects_non_get(self):
        transport = build_transport()
        for method in ("POST", "PUT", "DELETE"):
            with self.assertRaises(ReadOnlyViolationError, msg=method):
                transport.request(method, "https://example.com/feed.xml")

    def test_allowed_method_is_get(self):
        self.assertEqual(ALLOWED_METHOD, "GET")
        self.assertNotIn("GET", FORBIDDEN_METHODS)

    def test_invalid_arguments_rejected_without_network(self):
        with self.assertRaises(ValueError):
            self.client.fetch("")
        with self.assertRaises(ValueError):
            self.client.get_latest("https://example.com/feed.xml", n=0)
        with self.assertRaises(ValueError):
            self.client.search_entries("https://example.com/feed.xml", "")
        self.assertEqual(self.transport.calls, [])


if __name__ == "__main__":
    unittest.main()
