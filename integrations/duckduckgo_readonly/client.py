"""DuckDuckGo Instant Answer read-only client.

Only one DuckDuckGo endpoint is ever used, with HTTP GET:
- ``/?q=<query>&format=json`` — the Instant Answer API
  (``api.duckduckgo.com``)

The client never writes anything: the Instant Answer API is a
read-only service anyway, but the boundary is enforced here in one
place: ``_call`` rejects any (endpoint, method) pair that is not in
``_ALLOWED`` before anything reaches the network.

The API needs no key at all, and none is used. A descriptive
``User-Agent`` header is sent on every request.

The client talks to DuckDuckGo through a *transport* object that the
caller injects (an object with a ``get(url, headers)`` method returning
``(status, body_bytes)``, or a plain callable with the same signature).
The default transport uses ``urllib`` from the standard library only.
Tests use a fake transport that records every call — no network, no
real service.

Getting the abstract (``get_abstract``) and the related topics
(``get_related_topics``) is pure local parsing of the JSON returned by
``instant_answer`` — no extra request.

No credentials, tokens or passwords live in this repository. There is
nothing secret to supply: the Instant Answer API needs no key at all.
"""

from __future__ import annotations

import json
import urllib.parse
import urllib.request

BASE_URL = "https://api.duckduckgo.com"

# Descriptive User-Agent, sent on every request.
DEFAULT_USER_AGENT = (
    "ali-super-agent/0.1 (read-only instant answers; "
    "contact: alosh-super-agent)"
)

# The only (endpoint, method) pair this module is allowed to use.
_ALLOWED = frozenset({
    ("instant", "GET"),
})

# HTTP methods that must never be used. Listed explicitly so a review
# can see the boundary, and so tests can assert the client never
# reaches them.
FORBIDDEN_METHODS = frozenset({
    "POST", "PUT", "DELETE", "PATCH", "HEAD", "OPTIONS",
})


class ReadOnlyViolationError(RuntimeError):
    """Raised when code tries to use an operation outside the read-only set."""


class _UrllibTransport:
    """Default transport: plain GET requests with urllib (stdlib only)."""

    def get(self, url, headers):
        request = urllib.request.Request(url, headers=headers, method="GET")
        with urllib.request.urlopen(request, timeout=30) as response:
            return response.status, response.read()


class DuckDuckGoReadOnly:
    """Read-only view over DuckDuckGo Instant Answers.

    ``transport`` is an object with a ``get(url, headers)`` method (or a
    plain callable with that signature) returning ``(status, body_bytes)``.
    Pass nothing for real use — the default urllib transport is used.
    In tests pass a fake that records every call.
    """

    def __init__(self, transport=None, user_agent=None):
        self._transport = transport if transport is not None else _UrllibTransport()
        self._user_agent = user_agent or DEFAULT_USER_AGENT

    def _call(self, endpoint, method, params):
        if (endpoint, method) not in _ALLOWED:
            raise ReadOnlyViolationError(
                "operation %r %r is not allowed: this client is read-only "
                "(only GET /)" % (method, endpoint)
            )
        query = urllib.parse.urlencode(params)
        url = "%s/?%s" % (BASE_URL, query)
        headers = {"User-Agent": self._user_agent}
        if callable(getattr(self._transport, "get", None)):
            status, body = self._transport.get(url, headers)
        else:  # plain callable transport
            status, body = self._transport(url, headers)
        if status != 200:
            raise RuntimeError(
                "DuckDuckGo %s request failed with HTTP %s" % (endpoint, status)
            )
        return json.loads(body.decode("utf-8"))

    def instant_answer(self, query, no_html=True, skip_disambig=False):
        """Return the full Instant Answer JSON for one query.

        ``query`` must not be empty. ``no_html`` strips HTML from the
        text fields; ``skip_disambig`` skips disambiguation results.
        Returns the API response as a dict (``Abstract``, ``Answer``,
        ``RelatedTopics``, ...). Exactly one GET request.
        """
        if not query or not str(query).strip():
            raise ValueError("query must not be empty")
        params = {
            "q": str(query),
            "format": "json",
        }
        if no_html:
            params["no_html"] = "1"
        if skip_disambig:
            params["skip_disambig"] = "1"
        return self._call("instant", "GET", params)

    def get_abstract(self, query):
        """Return the abstract text for one query (local parsing).

        Fetches the instant answer once and extracts its abstract
        locally — no extra request. Returns ``""`` when the API has
        no abstract for the query.
        """
        data = self.instant_answer(query)
        return extract_abstract(data)

    def get_related_topics(self, query):
        """Return the related topics for one query (local parsing).

        Fetches the instant answer once and flattens its related
        topics locally — no extra request. Returns a list of dicts
        with ``text`` and ``url`` keys (empty list when none).
        """
        data = self.instant_answer(query)
        return extract_related_topics(data)


def extract_abstract(data):
    """Return the abstract text of an Instant Answer response (local, no I/O).

    Prefers ``AbstractText``; falls back to ``Abstract``. Returns ``""``
    when the response has no abstract.
    """
    data = data or {}
    return (data.get("AbstractText") or data.get("Abstract") or "").strip()


def extract_answer(data):
    """Return the direct answer of an Instant Answer response (local, no I/O).

    Returns ``""`` when the response has no direct answer.
    """
    data = data or {}
    return (data.get("Answer") or "").strip()


def extract_related_topics(data):
    """Return a flat list of related topics (local, no I/O).

    Each item is a dict with ``text`` and ``url`` keys. Grouped topics
    (entries with a ``Topics`` list, e.g. disambiguation groups) are
    flattened into the same list. Entries without text are skipped.
    """
    topics = []
    for entry in (data or {}).get("RelatedTopics", []) or []:
        if "Topics" in entry:
            for sub in entry.get("Topics", []) or []:
                item = _topic_item(sub)
                if item is not None:
                    topics.append(item)
        else:
            item = _topic_item(entry)
            if item is not None:
                topics.append(item)
    return topics


def _topic_item(entry):
    text = (entry or {}).get("Text", "")
    if not text or not str(text).strip():
        return None
    return {
        "text": str(text).strip(),
        "url": (entry or {}).get("FirstURL", ""),
    }


def build_client(user_agent=None):
    """Build a real DuckDuckGo client (stdlib urllib, no key needed).

    No credentials are involved at all: the Instant Answer API is a
    free service that needs no API key. The only requirement is a
    descriptive User-Agent, which the client sends itself.
    """
    return DuckDuckGoReadOnly(user_agent=user_agent)
