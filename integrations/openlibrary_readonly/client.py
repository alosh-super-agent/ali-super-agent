"""Open Library read-only client.

Only GET requests to openlibrary.org are ever used:
- ``/search.json`` — search books by title/author/subject
- ``/search/authors.json`` — search authors
- ``/search/subjects.json`` — search subjects
- ``/works/<key>.json`` — read one work (book)
- ``/authors/<key>.json`` — read one author
- ``/books/<key>.json`` — read one edition
- ``/subjects/<subject>.json`` — read one subject (its works)

The client never writes anything: Open Library's public read API is
GET-only, but the boundary is enforced here in one place: ``_call``
rejects any (endpoint, method) pair that is not in ``_ALLOWED`` before
anything reaches the network. The default transport (``urllib``,
standard library only) also refuses any method other than GET.

No API key is needed and none is used; no account is linked. A
descriptive ``User-Agent`` header is sent on every request, as Open
Library asks for. Search results and single records are parsed locally
(``extract_titles``, ``extract_work_title``, ``extract_author_name``)
— no extra request.

The client talks to Open Library through a *transport* object that
the caller injects (an object with a ``get(url, headers)`` method
returning ``(status, body_bytes)``, or a plain callable with the same
signature). The default transport uses ``urllib`` from the standard
library only. Tests use a fake transport that records every call —
no network, no real service.

No credentials, tokens or passwords live in this repository. There is
nothing secret to supply: Open Library needs no key at all.
"""

from __future__ import annotations

import json
import re
import urllib.parse
import urllib.request

BASE_URL = "https://openlibrary.org"

# Descriptive User-Agent, as Open Library asks API users to send one.
DEFAULT_USER_AGENT = (
    "ali-super-agent/0.1 (read-only book search; "
    "contact: alosh-super-agent)"
)

# The only (endpoint, method) pairs this module is allowed to use.
# "endpoint" is the first path segment(s) of the request, so the gate
# can be checked before the URL is even built.
_ALLOWED = frozenset({
    ("search.json", "GET"),
    ("search/authors.json", "GET"),
    ("search/subjects.json", "GET"),
    ("works", "GET"),
    ("authors", "GET"),
    ("books", "GET"),
    ("subjects", "GET"),
})

# HTTP methods and endpoints that must never be used. Listed explicitly
# so a review can see the boundary, and so tests can assert the client
# never reaches them.
FORBIDDEN_METHODS = frozenset({
    "POST", "PUT", "DELETE", "PATCH", "HEAD", "OPTIONS",
})

FORBIDDEN_ENDPOINTS = frozenset({
    "account", "borrow", "loans", "bookshelves", "ratings",
    "booknotes", "observations", "lists", "publishers", "languages",
})

_KEY_RE = re.compile(r"^OL\d+[WAM]$")


class ReadOnlyViolationError(RuntimeError):
    """Raised when code tries to use an Open Library operation outside the read-only set."""


class _UrllibTransport:
    """Default transport: plain GET requests with urllib (stdlib only)."""

    def get(self, url, headers):
        request = urllib.request.Request(url, headers=headers, method="GET")
        with urllib.request.urlopen(request, timeout=30) as response:
            return response.status, response.read()


_KEY_SUFFIX = {"works": "W", "authors": "A", "books": "M"}


def _normalise_key(key, prefix):
    """Accept ``OL123W`` or ``/works/OL123W`` and return the bare key.

    Raises ``ValueError`` for anything that is not an Open Library key
    of the expected kind (W = work, A = author, M = edition/book).
    """
    if not key or not str(key).strip():
        raise ValueError("key must not be empty")
    key = str(key).strip().strip("/")
    if key.startswith(prefix + "/"):
        key = key[len(prefix) + 1:]
    if not _KEY_RE.match(key) or not key.endswith(_KEY_SUFFIX[prefix]):
        raise ValueError("not a valid Open Library %s key: %r" % (prefix, key))
    return key


class OpenLibraryReadOnly:
    """Read-only view over the Open Library public API.

    ``transport`` is an object with a ``get(url, headers)`` method (or a
    plain callable with that signature) returning ``(status, body_bytes)``.
    Pass nothing for real use — the default urllib transport is used.
    In tests pass a fake that records every call.
    """

    def __init__(self, transport=None, user_agent=None):
        self._transport = transport if transport is not None else _UrllibTransport()
        self._user_agent = user_agent or DEFAULT_USER_AGENT

    def _call(self, endpoint, method, params=None, path_suffix=""):
        if (endpoint, method) not in _ALLOWED:
            raise ReadOnlyViolationError(
                "operation %r %r is not allowed: this client is read-only "
                "(only GET on the public read endpoints)" % (method, endpoint)
            )
        query = urllib.parse.urlencode(params or {})
        url = "%s/%s%s" % (BASE_URL, endpoint, path_suffix)
        if query:
            url += "?" + query
        headers = {"User-Agent": self._user_agent}
        if callable(getattr(self._transport, "get", None)):
            status, body = self._transport.get(url, headers)
        else:  # plain callable transport
            status, body = self._transport(url, headers)
        if status != 200:
            raise RuntimeError(
                "Open Library %s request failed with HTTP %s" % (endpoint, status)
            )
        return json.loads(body.decode("utf-8"))

    def search_books(self, query, limit=10):
        """Search books by title, author or subject.

        Returns the ``/search.json`` result dict (``numFound`` and a
        ``docs`` list; each doc has at least ``title`` and ``key``).
        ``limit`` must be at least 1.
        """
        if not query or not str(query).strip():
            raise ValueError("query must not be empty")
        if limit < 1:
            raise ValueError("limit must be at least 1")
        params = {"q": str(query), "limit": str(limit)}
        return self._call("search.json", "GET", params)

    def search_authors(self, query, limit=10):
        """Search authors by name.

        Returns the ``/search/authors.json`` result dict (``numFound``
        and a ``docs`` list; each doc has at least ``name`` and ``key``).
        """
        if not query or not str(query).strip():
            raise ValueError("query must not be empty")
        if limit < 1:
            raise ValueError("limit must be at least 1")
        params = {"q": str(query), "limit": str(limit)}
        return self._call("search/authors.json", "GET", params)

    def search_subjects(self, query, limit=10):
        """Search subjects by name.

        Returns the ``/search/subjects.json`` result dict.
        """
        if not query or not str(query).strip():
            raise ValueError("query must not be empty")
        if limit < 1:
            raise ValueError("limit must be at least 1")
        params = {"q": str(query), "limit": str(limit)}
        return self._call("search/subjects.json", "GET", params)

    def get_work(self, key):
        """Return one work (book) by key, e.g. ``OL123W`` or ``/works/OL123W``.

        Returns the ``/works/<key>.json`` record (``title``, ``authors``,
        ``description``, ...).
        """
        bare = _normalise_key(key, "works")
        return self._call("works", "GET", path_suffix="/%s.json" % bare)

    def get_author(self, key):
        """Return one author by key, e.g. ``OL123A`` or ``/authors/OL123A``.

        Returns the ``/authors/<key>.json`` record (``name``, ``bio``, ...).
        """
        bare = _normalise_key(key, "authors")
        return self._call("authors", "GET", path_suffix="/%s.json" % bare)

    def get_book(self, key):
        """Return one edition by key, e.g. ``OL123M`` or ``/books/OL123M``.

        Returns the ``/books/<key>.json`` record (``title``, ``authors``,
        ``publish_date``, ``publishers``, ...).
        """
        bare = _normalise_key(key, "books")
        return self._call("books", "GET", path_suffix="/%s.json" % bare)

    def get_subject(self, subject, limit=10):
        """Return one subject and its works, e.g. ``"love"`` or ``"science_fiction"``.

        Returns the ``/subjects/<subject>.json`` record (``name`` and a
        ``works`` list). ``limit`` must be at least 1.
        """
        if not subject or not str(subject).strip():
            raise ValueError("subject must not be empty")
        if limit < 1:
            raise ValueError("limit must be at least 1")
        subject = str(subject).strip().strip("/").replace(" ", "_")
        params = {"limit": str(limit)}
        return self._call("subjects", "GET", params, path_suffix="/%s.json" % subject)


def extract_titles(search_result):
    """Return the list of book titles in a ``/search.json`` result (local, no I/O)."""
    return [
        (doc or {}).get("title", "")
        for doc in (search_result or {}).get("docs", [])
    ]


def extract_book_keys(search_result):
    """Return the list of work keys in a ``/search.json`` result (local, no I/O)."""
    return [
        (doc or {}).get("key", "")
        for doc in (search_result or {}).get("docs", [])
    ]


def extract_work_title(work):
    """Return the title of one work record (local, no I/O)."""
    return (work or {}).get("title", "")


def extract_author_name(author):
    """Return the name of one author record (local, no I/O)."""
    return (author or {}).get("name", "")


def extract_work_author_names(work):
    """Return the author keys of one work record (local, no I/O).

    A work's ``authors`` entries look like ``{"author": {"key": "/authors/OL1A"}}``.
    """
    names = []
    for entry in (work or {}).get("authors", []) or []:
        author = (entry or {}).get("author") or {}
        key = author.get("key", "")
        if key:
            names.append(key)
    return names


def build_client(user_agent=None):
    """Build a real Open Library client (stdlib urllib, no key needed).

    No credentials are involved at all: Open Library is a free public
    API that needs no API key and no account. The only requirement is
    a descriptive User-Agent, which the client sends itself.
    """
    return OpenLibraryReadOnly(user_agent=user_agent)
