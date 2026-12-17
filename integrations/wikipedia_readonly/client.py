"""Wikipedia read-only client.

Only four Wikipedia endpoints are ever used, all by HTTP GET, and no
Wikipedia account or API key is needed:

- REST API ``/page/summary/{title}`` — one article's summary
  (``https://{lang}.wikipedia.org/api/rest_v1/page/summary/{title}``)
- Action API ``action=query&list=search`` — full-text search
- Action API ``action=query&prop=extracts`` — plain-text extract of
  one article
- Action API ``action=query&prop=langlinks`` — the same article in
  other languages

The client never edits, creates, uploads, deletes or moves anything:
the Wikipedia edit/write endpoints are never called, and the client
additionally enforces the boundary in one place — ``_call`` rejects
any (resource, operation) pair that is not in ``_ALLOWED_OPS`` before
any HTTP request is made.

Transport is injected: by default the client uses the standard library
(``urllib``) to issue a GET with a proper ``User-Agent`` (Wikipedia
asks every client to identify itself); tests inject a fake that
records every call. Only GET is ever issued — the transport itself
refuses any other method and any URL outside the Wikipedia hosts.

No credentials, tokens, API keys or passwords live in this
repository, and none are needed: Wikipedia's read endpoints are
public and keyless.

Extracting titles (``search_titles``), article text
(``get_extract``) and language links (``get_langlinks``) is pure
local parsing of the data returned by the allowed endpoints — it
makes no extra API call.
"""

from __future__ import annotations

import json
import re
import urllib.parse
import urllib.request

# User-Agent sent with every request, as Wikipedia's API etiquette
# requires clients to identify themselves.
DEFAULT_USER_AGENT = (
    "OrionSuperAgent/1.0 (read-only Wikipedia client; "
    "https://github.com/alosh-super-agent/ali-super-agent)"
)

# Language codes accepted: 2-3 lowercase letters, optionally with a
# variant suffix (e.g. "zh-tw"), plus "simple" (Simple English).
_LANGUAGE_RE = re.compile(r"^[a-z]{2,3}(-[a-z]{2,3})?$")

# The only (resource, operation) pairs this module is allowed to use.
_ALLOWED_OPS = frozenset({
    ("summary", "get"),
    ("search", "list"),
    ("extract", "get"),
    ("langlinks", "get"),
})

# Operations/endpoints that must never be called. Listed explicitly so
# a review can see the boundary, and so tests can assert the client
# never reaches them. "edit" is the Action API write endpoint; the
# rest are the other write endpoints and HTTP methods.
FORBIDDEN_OPS = frozenset({
    "edit", "upload", "delete", "move", "protect", "block", "unblock",
    "patrol", "rollback", "import", "create", "update", "insert",
    "post", "put", "patch", "watch", "purge", "stash",
})

# Hosts this module is allowed to talk to. Anything else is refused
# by the transport before any request is made.
_ALLOWED_HOSTS = frozenset({
    "wikipedia.org",
})


class ReadOnlyViolationError(RuntimeError):
    """Raised when code tries to use a Wikipedia operation outside the
    read-only set."""


def _check_language(language):
    """Validate a Wikipedia language code (e.g. "en", "ar", "zh-tw")."""
    if not isinstance(language, str):
        raise ValueError("language must be a string like 'en' or 'ar'")
    if language != "simple" and not _LANGUAGE_RE.match(language):
        raise ValueError(
            "language %r is not a valid Wikipedia language code" % (language,)
        )
    return language


def _rest_summary_url(language, title):
    return "https://%s.wikipedia.org/api/rest_v1/page/summary/%s" % (
        language,
        urllib.parse.quote(title, safe=""),
    )


def _action_api_url(language):
    return "https://%s.wikipedia.org/w/api.php" % language


def _default_request(method, url, params):
    """Issue one HTTP request with the standard library (GET only).

    ``params`` is a dict of query parameters. Returns the parsed JSON
    response. Only GET is ever issued, and only to a Wikipedia host;
    anything else raises ``ValueError`` without touching the network.
    Nothing is printed or logged here.
    """
    if method != "GET":
        raise ValueError(
            "this client only issues GET requests, not %r" % (method,)
        )
    parsed = urllib.parse.urlparse(url)
    if parsed.scheme != "https":
        raise ValueError("only https URLs are allowed, not %r" % (url,))
    host = parsed.netloc.lower()
    if not any(
        host == allowed or host.endswith("." + allowed)
        for allowed in _ALLOWED_HOSTS
    ):
        raise ValueError("host %r is not a Wikipedia host" % (host,))
    query = urllib.parse.urlencode(params, doseq=True)
    full_url = url + ("?" + query if query else "")
    request = urllib.request.Request(
        full_url, method="GET", headers={"User-Agent": DEFAULT_USER_AGENT}
    )
    with urllib.request.urlopen(request, timeout=30) as response:
        return json.loads(response.read().decode("utf-8"))


class WikipediaReadOnly:
    """Read-only view over Wikipedia's public read endpoints.

    ``request`` is an injectable transport
    ``request(method, url, params) -> dict``; the default uses
    ``urllib`` and only ever issues GET to a Wikipedia host with a
    proper User-Agent. ``language`` is the default Wikipedia edition
    (e.g. "en", "ar"); every method also accepts a per-call ``lang``.
    """

    def __init__(self, language="en", request=None):
        self._language = _check_language(language)
        self._request = request if request is not None else _default_request

    @property
    def language(self):
        """The default Wikipedia edition this client reads from."""
        return self._language

    def _call(self, resource, operation, url, params):
        if (resource, operation) not in _ALLOWED_OPS:
            raise ReadOnlyViolationError(
                "operation %r.%r is not allowed: this client is read-only"
                % (resource, operation)
            )
        return self._request("GET", url, params)

    def _lang(self, lang):
        return _check_language(lang) if lang is not None else self._language

    def get_summary(self, title, lang=None):
        """Return one article's summary (REST API).

        ``title`` is the article title, e.g. "Albert Einstein".
        Returns the summary dict as the REST API returns it (title,
        extract, thumbnail, ...).
        """
        if not title or not str(title).strip():
            raise ValueError("title must not be empty")
        language = self._lang(lang)
        url = _rest_summary_url(language, str(title).strip())
        return self._call("summary", "get", url, {})

    def search(self, query, limit=10, lang=None):
        """Search Wikipedia (Action API ``list=search``).

        Returns a list of search-result dicts (title, snippet,
        pageid, ...). ``limit`` must be between 1 and 50.
        """
        if not query or not str(query).strip():
            raise ValueError("query must not be empty")
        if limit < 1 or limit > 50:
            raise ValueError("limit must be between 1 and 50")
        language = self._lang(lang)
        params = {
            "action": "query",
            "list": "search",
            "srsearch": str(query).strip(),
            "srlimit": limit,
            "format": "json",
            "formatversion": "2",
        }
        result = self._call(
            "search", "list", _action_api_url(language), params
        )
        return list((result.get("query") or {}).get("search", []))

    def search_titles(self, query, limit=10, lang=None):
        """Return only the titles matching a search (local parsing)."""
        return extract_search_titles(self.search(query, limit=limit, lang=lang))

    def get_extract(self, title, lang=None):
        """Return the plain-text extract of one article.

        Fetches the article once (Action API ``prop=extracts``) and
        returns its plain text — no extra API call.
        """
        if not title or not str(title).strip():
            raise ValueError("title must not be empty")
        language = self._lang(lang)
        params = {
            "action": "query",
            "prop": "extracts",
            "explaintext": "1",
            "titles": str(title).strip(),
            "format": "json",
            "formatversion": "2",
        }
        result = self._call(
            "extract", "get", _action_api_url(language), params
        )
        return extract_text(result)

    def get_langlinks(self, title, lang=None):
        """Return the same article's links in other languages.

        Returns a list of dicts with ``lang``, ``title`` and ``url``
        keys (empty when the article has no interlanguage links).
        """
        if not title or not str(title).strip():
            raise ValueError("title must not be empty")
        language = self._lang(lang)
        params = {
            "action": "query",
            "prop": "langlinks",
            "titles": str(title).strip(),
            "lllimit": "max",
            "format": "json",
            "formatversion": "2",
        }
        result = self._call(
            "langlinks", "get", _action_api_url(language), params
        )
        return extract_langlinks(result)


def extract_search_titles(search_results):
    """Extract article titles from a ``search`` result list (local)."""
    return [
        item.get("title", "")
        for item in (search_results or [])
        if isinstance(item, dict) and item.get("title")
    ]


def extract_text(query_result):
    """Extract the plain-text extract from an Action API result.

    Takes the ``prop=extracts`` response dict and returns the text of
    its first page ("" when the page is missing). Pure local parsing.
    """
    pages = (query_result or {}).get("query", {}).get("pages", []) or []
    for page in pages:
        if isinstance(page, dict) and page.get("extract"):
            return page["extract"]
    return ""


def extract_langlinks(query_result):
    """Extract language links from an Action API result (local).

    Returns a list of ``{"lang", "title", "url"}`` dicts from the
    ``prop=langlinks`` response of the first page.
    """
    pages = (query_result or {}).get("query", {}).get("pages", []) or []
    links = []
    for page in pages:
        for item in (page or {}).get("langlinks", []) or []:
            if isinstance(item, dict) and item.get("lang"):
                links.append({
                    "lang": item.get("lang"),
                    "title": item.get("title", ""),
                    "url": item.get("url", ""),
                })
    return links


def build_client(language="en", user_agent=None):
    """Build a real Wikipedia client with the standard-library transport.

    No key, account or credential is needed: Wikipedia's read
    endpoints are public. ``user_agent`` overrides the default
    User-Agent sent with every request; pass a string identifying
    your application (Wikipedia asks clients to identify
    themselves). Returns a ``WikipediaReadOnly`` using
    ``_default_request``.
    """
    _check_language(language)
    if user_agent is not None and not str(user_agent).strip():
        raise ValueError("user_agent must not be empty")
    # The transport below closes over the chosen User-Agent instead of
    # the module default, so a custom agent is honoured.
    if user_agent is None:
        request = _default_request
    else:
        agent = str(user_agent).strip()

        def request(method, url, params):
            if method != "GET":
                raise ValueError(
                    "this client only issues GET requests, not %r" % (method,)
                )
            parsed = urllib.parse.urlparse(url)
            if parsed.scheme != "https":
                raise ValueError(
                    "only https URLs are allowed, not %r" % (url,)
                )
            host = parsed.netloc.lower()
            if not any(
                host == allowed or host.endswith("." + allowed)
                for allowed in _ALLOWED_HOSTS
            ):
                raise ValueError("host %r is not a Wikipedia host" % (host,))
            query = urllib.parse.urlencode(params, doseq=True)
            full_url = url + ("?" + query if query else "")
            req = urllib.request.Request(
                full_url, method="GET", headers={"User-Agent": agent}
            )
            with urllib.request.urlopen(req, timeout=30) as response:
                return json.loads(response.read().decode("utf-8"))

    return WikipediaReadOnly(language=language, request=request)
