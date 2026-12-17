"""Hacker News read-only client.

Only four Hacker News Firebase API endpoints are ever used, all with
HTTP GET and no API key:
- ``/topstories`` — ids of the current top stories
- ``/newstories`` — ids of the newest stories
- ``/beststories`` — ids of the best stories
- ``/item`` — one item (story, comment, job, poll) by id

The client never writes anything: the Hacker News API is read-only
anyway, but the boundary is enforced here in one place: ``_call``
rejects any (endpoint, method) pair that is not in ``_ALLOWED`` before
anything reaches the network.

Fetching a story together with its comments
(``get_story_with_comments``) is local assembly from GET calls only:
the story is fetched once, then its comment ids are fetched one by
one, down to the requested depth. No extra kind of request is ever
made.

The client talks to the API through a *transport* object that the
caller injects (an object with a ``get(url, headers)`` method returning
``(status, body_bytes)``, or a plain callable with the same
signature). The default transport uses ``urllib`` from the standard
library only. Tests use a fake transport that records every call — no
network, no real service.

No credentials, tokens or passwords live in this repository. There is
nothing secret to supply: the Hacker News API needs no key at all.
"""

from __future__ import annotations

import json
import urllib.parse
import urllib.request

BASE_URL = "https://hacker-news.firebaseio.com/v0"

# Descriptive User-Agent, sent on every request.
DEFAULT_USER_AGENT = (
    "ali-super-agent/0.1 (read-only Hacker News client; "
    "contact: alosh-super-agent)"
)

# The only (endpoint, method) pairs this module is allowed to use.
_ALLOWED = frozenset({
    ("topstories", "GET"),
    ("newstories", "GET"),
    ("beststories", "GET"),
    ("item", "GET"),
})

# HTTP methods that must never be used. Listed explicitly so a review
# can see the boundary, and so tests can assert the client never
# reaches them.
FORBIDDEN_METHODS = frozenset({
    "POST", "PUT", "DELETE", "PATCH", "HEAD", "OPTIONS",
})

FORBIDDEN_ENDPOINTS = frozenset({
    "user", "updates", "maxitem",
})


class ReadOnlyViolationError(RuntimeError):
    """Raised when code tries to use a Hacker News operation outside the read-only set."""


class _UrllibTransport:
    """Default transport: plain GET requests with urllib (stdlib only)."""

    def get(self, url, headers):
        request = urllib.request.Request(url, headers=headers, method="GET")
        with urllib.request.urlopen(request, timeout=30) as response:
            return response.status, response.read()


class HackerNewsReadOnly:
    """Read-only view over the Hacker News API.

    ``transport`` is an object with a ``get(url, headers)`` method (or a
    plain callable with that signature) returning ``(status,
    body_bytes)``. Pass nothing for real use — the default urllib
    transport is used. In tests pass a fake that records every call.
    """

    def __init__(self, transport=None, user_agent=None):
        self._transport = transport if transport is not None else _UrllibTransport()
        self._user_agent = user_agent or DEFAULT_USER_AGENT

    def _call(self, endpoint, method, params=None, item_id=None):
        if (endpoint, method) not in _ALLOWED:
            raise ReadOnlyViolationError(
                "operation %r %r is not allowed: this client is read-only "
                "(only GET on topstories, newstories, beststories, item)"
                % (method, endpoint)
            )
        if endpoint == "item":
            path = "/item/%d.json" % int(item_id)
        else:
            path = "/%s.json" % endpoint
        query = urllib.parse.urlencode(params) if params else ""
        url = BASE_URL + path + ("?%s" % query if query else "")
        headers = {"User-Agent": self._user_agent}
        if callable(getattr(self._transport, "get", None)):
            status, body = self._transport.get(url, headers)
        else:  # plain callable transport
            status, body = self._transport(url, headers)
        if status != 200:
            raise RuntimeError(
                "Hacker News %s request failed with HTTP %s"
                % (endpoint, status)
            )
        return json.loads(body.decode("utf-8"))

    def _story_ids(self, endpoint):
        ids = self._call(endpoint, "GET")
        if not isinstance(ids, list):
            raise RuntimeError(
                "Hacker News %s returned unexpected data" % endpoint
            )
        return ids

    def _stories(self, endpoint, n):
        if n < 1:
            raise ValueError("n must be at least 1")
        ids = self._story_ids(endpoint)[:n]
        return [self.get_item(item_id) for item_id in ids]

    def get_top_stories(self, n=10):
        """Return the top ``n`` stories, most recent first.

        Fetches the id list once (``topstories``), then one ``item``
        GET per story id. ``n`` must be at least 1.
        """
        return self._stories("topstories", n)

    def get_new_stories(self, n=10):
        """Return the newest ``n`` stories. Same rules as ``get_top_stories``."""
        return self._stories("newstories", n)

    def get_best_stories(self, n=10):
        """Return the best ``n`` stories. Same rules as ``get_top_stories``."""
        return self._stories("beststories", n)

    def get_item(self, item_id):
        """Return one Hacker News item (story, comment, job, poll) by id.

        ``item_id`` must be a positive integer. Returns the item dict
        as the API returns it (``None`` when the id does not exist).
        """
        try:
            item_id_int = int(item_id)
        except (TypeError, ValueError):
            raise ValueError("item_id must be a positive integer")
        if item_id_int < 1:
            raise ValueError("item_id must be a positive integer")
        return self._call("item", "GET", item_id=item_id_int)

    def get_story_with_comments(self, item_id, depth=1):
        """Return one story with its comments attached, as a dict.

        The returned dict is the story item plus a ``"comments"`` key
        holding the story's top-level comments (each a comment dict,
        itself with a ``"comments"`` key for its replies). ``depth``
        controls how many comment levels are fetched: ``0`` fetches the
        story only, ``1`` its direct comments, ``2`` comments and
        their replies, and so on. Only GET requests are ever made.
        """
        if depth < 0:
            raise ValueError("depth must be at least 0")
        story = self.get_item(item_id)
        if story is None:
            return None
        story = dict(story)
        if depth == 0:
            story["comments"] = []
            return story
        kids = story.get("kids") or []
        story["comments"] = [
            self._fetch_comment(kid, depth - 1) for kid in kids
        ]
        return story

    def _fetch_comment(self, comment_id, levels_remaining):
        comment = self.get_item(comment_id)
        if comment is None:
            return None
        comment = dict(comment)
        if levels_remaining > 0:
            kids = comment.get("kids") or []
            comment["comments"] = [
                self._fetch_comment(kid, levels_remaining - 1)
                for kid in kids
            ]
        else:
            comment["comments"] = []
        return comment


def extract_title(item):
    """Return the title of one Hacker News item (local, no I/O)."""
    return (item or {}).get("title", "")


def extract_url(item):
    """Return the URL of one Hacker News item (local, no I/O)."""
    return (item or {}).get("url", "")


def flatten_comments(story):
    """Return all comments of a story-with-comments dict, depth-first.

    Walks the nested ``"comments"`` lists attached by
    ``get_story_with_comments`` and returns one flat list of comment
    dicts (local, no I/O). ``None`` comments are skipped.
    """
    flat = []

    def _walk(comments):
        for comment in comments or []:
            if comment is None:
                continue
            flat.append(comment)
            _walk(comment.get("comments"))

    _walk((story or {}).get("comments"))
    return flat


def build_client(user_agent=None):
    """Build a real Hacker News client (stdlib urllib, no key needed).

    No credentials are involved at all: the Hacker News API is a free
    public API that needs no API key. The only requirement is a
    descriptive User-Agent, which the client sends itself.
    """
    return HackerNewsReadOnly(user_agent=user_agent)
