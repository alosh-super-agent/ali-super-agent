"""Google Books read-only client.

Only two Google Books API operations are ever used:
- ``volumes.list`` — search the public Books catalogue
- ``volumes.get`` — read one volume's full metadata

The client never creates, updates or deletes anything, and never
touches a user's private library (``mylibrary``, ``bookshelves``).
It talks to the Books API through a *service object* that the caller
injects (a ``googleapiclient`` service built with a runtime-supplied
API key, or a fake in tests). The allowed operations are enforced in
one place: ``_call`` rejects any (resource, operation) pair that is
not in ``_ALLOWED_OPS``.

The Google Books API needs no OAuth scope for public volume data:
``volumes.list`` and ``volumes.get`` work with an API key. The key is
supplied at runtime only (argument or the ``GOOGLE_BOOKS_API_KEY``
environment variable) and is never written to any file in this
repository.

Extracting titles (``volume_titles``) and volume info
(``extract_volume_info``) is pure local parsing of the data returned
by ``volumes.list`` / ``volumes.get`` — it makes no extra API call.

No credentials, tokens, API keys or passwords live in this repository.
"""

from __future__ import annotations

import os

# The only (resource, operation) pairs this module is allowed to use.
_ALLOWED_OPS = frozenset({
    ("volumes", "list"),
    ("volumes", "get"),
})

# Operations that must never be called. Listed explicitly so a review can
# see the boundary, and so tests can assert the client never reaches them.
FORBIDDEN_OPS = frozenset({
    "insert", "update", "delete", "patch", "addVolume", "removeVolume",
    "clearVolumes", "moveVolume", "create",
})

# Whole resources that are entirely out of the read-only set: the user's
# private library and bookshelves are never touched.
FORBIDDEN_RESOURCES = frozenset({
    "mylibrary", "bookshelves", "cloudloading", "dictionary",
    "layers", "notification", "onboarding", "personalizedstream",
    "promooffer", "series", "usersettings",
})


class ReadOnlyViolationError(RuntimeError):
    """Raised when code tries to use a Books operation outside the read-only set."""


class BooksReadOnly:
    """Read-only view over the public Google Books catalogue.

    ``service`` is an object shaped like a googleapiclient Books
    service: ``service.volumes().list(...)`` and
    ``service.volumes().get(...)`` must exist and return an object with
    an ``execute()`` method. Anything else the service offers is
    ignored — this class never calls it.
    """

    def __init__(self, service):
        self._service = service

    def _call(self, resource, operation, **kwargs):
        if (resource, operation) not in _ALLOWED_OPS:
            raise ReadOnlyViolationError(
                "operation %r.%r is not allowed: this client is read-only"
                % (resource, operation)
            )
        resource_obj = getattr(self._service, resource)()
        method = getattr(resource_obj, operation)
        return method(**kwargs).execute()

    def search_volumes(self, query, max_results=10, order_by=None,
                       print_type=None, lang_restrict=None):
        """Search the public Books catalogue.

        ``query`` is a Books search string, e.g. ``"intitle:hamlet"``,
        ``"inauthor:shakespeare"`` or plain keywords. Returns a list of
        volume dicts (id + volumeInfo by default).
        """
        if not query or not query.strip():
            raise ValueError("query must not be empty")
        if max_results < 1 or max_results > 40:
            raise ValueError("max_results must be between 1 and 40")
        kwargs = {
            "q": query,
            "maxResults": max_results,
            "fields": "items(id,volumeInfo/title,volumeInfo/authors,"
                      "volumeInfo/publishedDate,volumeInfo/language,"
                      "volumeInfo/pageCount)",
        }
        if order_by is not None:
            kwargs["orderBy"] = order_by
        if print_type is not None:
            kwargs["printType"] = print_type
        if lang_restrict is not None:
            kwargs["langRestrict"] = lang_restrict
        result = self._call("volumes", "list", **kwargs)
        return list(result.get("items", []))

    def search_by_author(self, author, max_results=10):
        """Search the catalogue for books by one author (by name)."""
        if not author or not author.strip():
            raise ValueError("author must not be empty")
        return self.search_volumes(
            "inauthor:%s" % author, max_results=max_results
        )

    def search_by_title(self, title, max_results=10):
        """Search the catalogue for books with a given title."""
        if not title or not title.strip():
            raise ValueError("title must not be empty")
        return self.search_volumes(
            "intitle:%s" % title, max_results=max_results
        )

    def get_volume(self, volume_id):
        """Return one volume by id, as the Books API returns it."""
        if not volume_id:
            raise ValueError("volume_id must not be empty")
        return self._call("volumes", "get", volumeId=volume_id)

    def get_volume_titles(self, query, max_results=10):
        """Return just the titles of the volumes matching a search.

        Fetches the volumes once (``volumes.list``) and extracts the
        titles locally — no extra API call.
        """
        volumes = self.search_volumes(query, max_results=max_results)
        return volume_titles(volumes)


def volume_titles(volumes):
    """Extract titles from a ``volumes.list`` result (local, no I/O)."""
    titles = []
    for volume in volumes or []:
        title = ((volume or {}).get("volumeInfo") or {}).get("title")
        if title:
            titles.append(title)
    return titles


def extract_volume_info(volume):
    """Extract the useful fields of one volume dict (local, no I/O).

    Returns a small dict with ``id``, ``title``, ``authors``,
    ``publishedDate``, ``language`` and ``pageCount`` (missing fields
    are omitted).
    """
    info = (volume or {}).get("volumeInfo") or {}
    result = {}
    if volume.get("id"):
        result["id"] = volume["id"]
    for key in ("title", "authors", "publishedDate", "language",
                "pageCount"):
        if info.get(key) is not None:
            result[key] = info[key]
    return result


def build_service(api_key=None):
    """Build a real Google Books API service.

    The API key is supplied at runtime only: pass ``api_key=`` or set
    the ``GOOGLE_BOOKS_API_KEY`` environment variable. The key is never
    read from a file and never stored. Only the public ``volumes``
    endpoints are used — no OAuth scope is needed and no user account
    is linked.

    Requires ``google-api-python-client`` installed.
    Raises ``RuntimeError`` with setup instructions if it is missing,
    and ``ValueError`` if no API key is supplied.
    """
    key = api_key or os.environ.get("GOOGLE_BOOKS_API_KEY")
    if not key:
        raise ValueError(
            "a Google Books API key is required: pass api_key= or set "
            "the GOOGLE_BOOKS_API_KEY environment variable"
        )
    try:
        from googleapiclient.discovery import build
    except ImportError as exc:  # pragma: no cover - environment dependent
        raise RuntimeError(
            "google-api-python-client is not installed. "
            "Install it with: pip install google-api-python-client"
        ) from exc

    # The key is used only for public volumes.list / volumes.get; the
    # client class enforces that nothing else is ever called.
    return build("books", "v1", developerKey=key)
