"""Google Custom Search read-only client.

Only two Google API operations are ever used:
- ``cse.list`` — web search through a Programmable Search Engine
- ``cse.siterestrict.list`` — search restricted to the sites of that
  search engine

The Custom Search JSON API has no write operations at all, and this
client never performs any other call either. It talks to the API through
a *service object* that the caller injects (a ``googleapiclient``
service built with an API key, or a fake in tests). The allowed
operations are enforced in one place: ``_call`` rejects any
(resource, operation) pair that is not in ``_ALLOWED_OPS``.

Authentication is by API key, not OAuth: there is no scope involved.
The API key and the search-engine ID (``cx``) are supplied at runtime
only — as arguments to ``build_service`` (or through the environment
variables ``CUSTOMSEARCH_API_KEY`` / ``CUSTOMSEARCH_CX``) — and are
never written to any file. The client object stores only the ``cx``
(a search-engine identifier, not a secret); it never sees or stores
the API key.

Extracting titles, links or result summaries
(``search_titles``, ``search_links``, ``extract_results``) is pure
local parsing of the response returned by ``cse.list`` — it makes no
extra API call.

No credentials, tokens or passwords live in this repository. The free
Custom Search quota (100 queries per day) applies; exceeding it simply
fails the request — no payment is ever involved.
"""

from __future__ import annotations

import os

# Environment variables used as a runtime-only fallback for the API key
# and the search-engine ID. Never written to files.
API_KEY_ENV = "CUSTOMSEARCH_API_KEY"
CX_ENV = "CUSTOMSEARCH_CX"

# The only (resource, operation) pairs this module is allowed to use.
_ALLOWED_OPS = frozenset({
    ("cse", "list"),
    ("siterestrict", "list"),
})

# Operations that must never be called. The Custom Search API offers no
# write operations, but they are listed explicitly so a review can see
# the boundary, and so tests can assert the client never reaches them.
FORBIDDEN_OPS = frozenset({
    "create", "update", "delete", "insert", "patch", "batchUpdate",
    "watch", "copy", "move", "remove", "export", "stop", "clear",
    "import", "rate", "set",
})


class ReadOnlyViolationError(RuntimeError):
    """Raised when code tries to use a Custom Search operation outside the read-only set."""


class CustomSearchReadOnly:
    """Read-only view over Google Custom Search.

    ``service`` is an object shaped like a googleapiclient Custom
    Search service: ``service.cse().list(...)`` and
    ``service.cse().siterestrict().list(...)`` must exist and return
    objects with an ``execute()`` method. ``cx`` is the Programmable
    Search Engine ID, supplied at runtime. Anything else the service
    offers is ignored — this class never calls it.

    The API key is deliberately *not* stored on this object: the caller
    passes it only to ``build_service``.
    """

    def __init__(self, service, cx):
        if not cx:
            raise ValueError("cx (search-engine ID) must not be empty")
        self._service = service
        self._cx = cx

    def _call(self, resource, operation, **kwargs):
        if (resource, operation) not in _ALLOWED_OPS:
            raise ReadOnlyViolationError(
                "operation %r.%r is not allowed: this client is read-only"
                % (resource, operation)
            )
        if resource == "cse":
            resource_obj = self._service.cse()
        elif resource == "siterestrict":
            resource_obj = self._service.cse().siterestrict()
        else:  # pragma: no cover - _ALLOWED_OPS already excludes this
            raise ReadOnlyViolationError(
                "resource %r is not allowed" % (resource,)
            )
        method = getattr(resource_obj, operation)
        return method(**kwargs).execute()

    def search(self, query, num=10, start=1, language=None, safe=None,
               fields=None):
        """Run a web search and return the raw Custom Search response.

        ``query`` is the search string. ``num`` is results per page
        (1-10, the API maximum); ``start`` is the first result index
        (1-based). Returns the response dict as the API returns it.
        """
        if not query:
            raise ValueError("query must not be empty")
        if not 1 <= num <= 10:
            raise ValueError("num must be between 1 and 10")
        if start < 1:
            raise ValueError("start must be at least 1")
        kwargs = {"q": query, "cx": self._cx, "num": num, "start": start}
        if language is not None:
            kwargs["lr"] = language
        if safe is not None:
            kwargs["safe"] = safe
        if fields is not None:
            kwargs["fields"] = fields
        return self._call("cse", "list", **kwargs)

    def search_siterestrict(self, query, num=10, start=1, fields=None):
        """Search restricted to the sites of this search engine.

        Same parameters as ``search`` (without language/safe filters),
        but calls ``cse.siterestrict.list`` instead of ``cse.list``.
        """
        if not query:
            raise ValueError("query must not be empty")
        if not 1 <= num <= 10:
            raise ValueError("num must be between 1 and 10")
        if start < 1:
            raise ValueError("start must be at least 1")
        kwargs = {"q": query, "cx": self._cx, "num": num, "start": start}
        if fields is not None:
            kwargs["fields"] = fields
        return self._call("siterestrict", "list", **kwargs)

    def search_titles(self, query, num=10):
        """Return the result titles of one search, as a list of strings.

        One ``cse.list`` call; title extraction is local parsing.
        """
        return extract_titles(self.search(query, num=num))

    def search_links(self, query, num=10):
        """Return the result URLs of one search, as a list of strings.

        One ``cse.list`` call; link extraction is local parsing.
        """
        return extract_links(self.search(query, num=num))

    def search_results(self, query, num=10):
        """Return the results of one search as title/link/snippet dicts.

        One ``cse.list`` call; result extraction is local parsing.
        """
        return extract_results(self.search(query, num=num))


def extract_titles(response):
    """Extract result titles from a Custom Search response (local, no I/O)."""
    return [
        item["title"]
        for item in (response or {}).get("items", []) or []
        if item.get("title")
    ]


def extract_links(response):
    """Extract result URLs from a Custom Search response (local, no I/O)."""
    return [
        item["link"]
        for item in (response or {}).get("items", []) or []
        if item.get("link")
    ]


def extract_results(response):
    """Extract title/link/snippet dicts from a response (local, no I/O)."""
    results = []
    for item in (response or {}).get("items", []) or []:
        results.append({
            "title": item.get("title", ""),
            "link": item.get("link", ""),
            "snippet": item.get("snippet", ""),
        })
    return results


def build_service(api_key=None, cx=None):
    """Build a real Google Custom Search API service.

    ``api_key`` is the Google Cloud API key and ``cx`` is the
    Programmable Search Engine ID. Either pass them here, or set the
    environment variables ``CUSTOMSEARCH_API_KEY`` and
    ``CUSTOMSEARCH_CX``. The caller is responsible for obtaining them
    (Google Cloud Console / Programmable Search Engine) — this module
    never reads, stores or logs them.

    Requires ``google-api-python-client`` installed. Raises
    ``RuntimeError`` with setup instructions if it is missing.
    Returns the service only; pass ``cx`` again to
    ``CustomSearchReadOnly`` (the service does not store it).
    """
    api_key = api_key or os.environ.get(API_KEY_ENV)
    cx = cx or os.environ.get(CX_ENV)
    if not api_key:
        raise ValueError(
            "pass api_key= or set the %s environment variable "
            "(a Google Cloud API key)" % API_KEY_ENV
        )
    if not cx:
        raise ValueError(
            "pass cx= or set the %s environment variable "
            "(a Programmable Search Engine ID)" % CX_ENV
        )

    try:
        from googleapiclient.discovery import build
    except ImportError as exc:  # pragma: no cover - environment dependent
        raise RuntimeError(
            "google-api-python-client is not installed. "
            "Install it with: pip install google-api-python-client google-auth"
        ) from exc

    # API-key authentication: no OAuth scope is involved, and the key is
    # used only to build the service — it is never stored by this module.
    return build("customsearch", "v1", developerKey=api_key)
