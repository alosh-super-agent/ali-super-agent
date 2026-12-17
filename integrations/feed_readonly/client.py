"""RSS/Atom feed reader — read-only client.

Only one network operation is ever used: an HTTP ``GET`` request to
fetch a feed document. The feed is then parsed locally with
``xml.etree.ElementTree`` (stdlib) — RSS 2.0 (``<rss>/<channel>/<item>``)
and Atom (``<feed>/<entry>``) are both supported.

The client never posts, puts, patches or deletes anything, and it never
sends credentials: feeds are public documents fetched anonymously. The
allowed operation is enforced in one place: ``_call`` rejects any HTTP
method other than ``GET`` before it reaches the transport.

Filtering (``get_latest`` / ``search_entries``) is pure local work on
the entries of one fetched feed — it makes no extra request.

No credentials, tokens or passwords live in this repository. A caller
that needs an authenticated feed supplies its own transport.
"""

from __future__ import annotations

import urllib.request
import xml.etree.ElementTree as ET

# The only HTTP method this module is allowed to use.
ALLOWED_METHOD = "GET"

# Methods that must never be used. Listed explicitly so a review can
# see the boundary, and so tests can assert the client never reaches them.
FORBIDDEN_METHODS = frozenset({
    "POST", "PUT", "PATCH", "DELETE", "HEAD", "OPTIONS", "TRACE", "CONNECT",
})

DEFAULT_USER_AGENT = "ali-super-agent-feed-reader/1.0"
DEFAULT_TIMEOUT = 15  # seconds


class ReadOnlyViolationError(RuntimeError):
    """Raised when code tries to use an HTTP method other than GET."""


class FeedParseError(ValueError):
    """Raised when fetched content is not a parseable RSS/Atom feed."""


class _DefaultTransport:
    """Real transport: plain ``urllib.request`` GET, stdlib only.

    ``request(method, url)`` returns the response body as a string.
    It also refuses non-GET methods, so the read-only boundary holds
    even if a caller bypasses ``FeedReadOnly._call``.
    """

    def __init__(self, timeout=DEFAULT_TIMEOUT, user_agent=DEFAULT_USER_AGENT):
        if timeout is not None and timeout <= 0:
            raise ValueError("timeout must be positive")
        self.timeout = timeout
        self.user_agent = user_agent

    def request(self, method, url):
        if method != ALLOWED_METHOD:
            raise ReadOnlyViolationError(
                "HTTP method %r is not allowed: this client is read-only"
                % (method,)
            )
        request = urllib.request.Request(
            url, method=method, headers={"User-Agent": self.user_agent}
        )
        with urllib.request.urlopen(request, timeout=self.timeout) as response:
            raw = response.read()
        encoding = "utf-8"
        return raw.decode(encoding, errors="replace")


def build_transport(timeout=DEFAULT_TIMEOUT, user_agent=DEFAULT_USER_AGENT):
    """Build the default (urllib) transport for fetching public feeds.

    No credentials are involved: feeds are fetched anonymously.
    """
    return _DefaultTransport(timeout=timeout, user_agent=user_agent)


def _local(tag):
    """Strip an XML namespace: ``{http://...}entry`` -> ``entry``."""
    return tag.rsplit("}", 1)[-1] if "}" in tag else tag


def _text(element):
    """Text content of an element, or "" when missing/empty."""
    if element is None:
        return ""
    return (element.text or "").strip()


def _find_child(element, name):
    """First direct child whose local tag name is ``name``, or None."""
    for child in element:
        if _local(child.tag) == name:
            return child
    return None


def _find_children(element, name):
    """All direct children whose local tag name is ``name``."""
    return [child for child in element if _local(child.tag) == name]


def _atom_link(entry):
    """Best link for an Atom entry: rel=alternate first, else first href."""
    links = _find_children(entry, "link")
    for link in links:
        if (link.get("rel") or "alternate") == "alternate" and link.get("href"):
            return link.get("href")
    for link in links:
        if link.get("href"):
            return link.get("href")
    return ""


def _parse_rss(root):
    channel = _find_child(root, "channel")
    if channel is None:
        raise FeedParseError("RSS feed has no <channel> element")
    feed = {
        "type": "rss",
        "title": _text(_find_child(channel, "title")),
        "link": _text(_find_child(channel, "link")),
        "entries": [],
    }
    for item in _find_children(channel, "item"):
        feed["entries"].append({
            "title": _text(_find_child(item, "title")),
            "link": _text(_find_child(item, "link")),
            "published": _text(_find_child(item, "pubDate")),
            "summary": _text(_find_child(item, "description")),
        })
    return feed


def _parse_atom(root):
    feed = {
        "type": "atom",
        "title": _text(_find_child(root, "title")),
        "link": _atom_link(root),
        "entries": [],
    }
    for entry in _find_children(root, "entry"):
        published = _find_child(entry, "published")
        if published is None:
            published = _find_child(entry, "updated")
        summary = _find_child(entry, "summary")
        if summary is None:
            summary = _find_child(entry, "content")
        feed["entries"].append({
            "title": _text(_find_child(entry, "title")),
            "link": _atom_link(entry),
            "published": _text(published),
            "summary": _text(summary),
        })
    return feed


def parse_feed(xml_text):
    """Parse RSS 2.0 or Atom XML text into a feed dict (local, no I/O).

    Returns ``{"type": "rss"|"atom", "title": ..., "link": ...,
    "entries": [{"title", "link", "published", "summary"}, ...]}``.
    Missing fields become ``""``. Raises ``FeedParseError`` for empty
    input, malformed XML, or an unrecognised root element.
    """
    if not xml_text or not str(xml_text).strip():
        raise FeedParseError("empty feed content")
    try:
        root = ET.fromstring(xml_text)
    except ET.ParseError as exc:
        raise FeedParseError("malformed XML: %s" % (exc,)) from exc
    name = _local(root.tag)
    if name == "rss":
        return _parse_rss(root)
    if name == "feed":
        return _parse_atom(root)
    raise FeedParseError("unrecognised feed root element: <%s>" % (name,))


class FeedReadOnly:
    """Read-only view over RSS/Atom feeds.

    ``transport`` is an object with ``request(method, url)`` returning
    the feed document as a string — the default urllib transport
    (``build_transport()``) or a fake in tests. Anything else the
    transport offers is ignored: this class only ever calls
    ``request("GET", url)``.
    """

    def __init__(self, transport=None):
        self._transport = transport if transport is not None else build_transport()

    def _call(self, method, url):
        if method != ALLOWED_METHOD:
            raise ReadOnlyViolationError(
                "HTTP method %r is not allowed: this client is read-only"
                % (method,)
            )
        if not url:
            raise ValueError("url must not be empty")
        return self._transport.request(method, url)

    def fetch(self, url):
        """GET one feed and return its parsed dict (see ``parse_feed``)."""
        if not url:
            raise ValueError("url must not be empty")
        return parse_feed(self._call("GET", url))

    def get_entries(self, url):
        """Return the entries of one feed (one GET)."""
        return self.fetch(url)["entries"]

    def get_latest(self, url, n=5):
        """Return the newest ``n`` entries of one feed (one GET).

        Feeds list entries newest-first, so this is the first ``n``
        entries; no extra request is made.
        """
        if n < 1:
            raise ValueError("n must be at least 1")
        return self.get_entries(url)[:n]

    def search_entries(self, url, keyword):
        """Return entries whose title or summary contains ``keyword``.

        Case-insensitive, local filtering on one fetched feed — no extra
        request is made.
        """
        if not keyword:
            raise ValueError("keyword must not be empty")
        needle = keyword.lower()
        return [
            entry for entry in self.get_entries(url)
            if needle in entry["title"].lower()
            or needle in entry["summary"].lower()
        ]
