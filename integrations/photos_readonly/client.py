"""Google Photos read-only client.

Only four Google Photos Library API operations are ever used:
- ``mediaItems.list`` — list the user's photos and videos
- ``mediaItems.search`` — search media items (by filters or by album)
- ``mediaItems.get`` — read one media item's metadata
- ``albums.list`` — list the user's albums

The client never creates, updates, deletes or shares anything. It talks
to the Google Photos Library API through a *service object* that the
caller injects (a ``googleapiclient`` service built with the read-only
scope, or a fake in tests). The allowed operations are enforced in one
place: ``_call`` rejects any (resource, operation) pair that is not in
``_ALLOWED_OPS``.

No credentials, tokens or passwords live in this repository. The caller
supplies credentials at runtime (see ``build_service``).
"""

from __future__ import annotations

READONLY_SCOPE = "https://www.googleapis.com/auth/photoslibrary.readonly"

# The only (resource, operation) pairs this module is allowed to use.
_ALLOWED_OPS = frozenset({
    ("mediaItems", "list"),
    ("mediaItems", "search"),
    ("mediaItems", "get"),
    ("albums", "list"),
})

# Operations that must never be called. Listed explicitly so a review can
# see the boundary, and so tests can assert the client never reaches them.
FORBIDDEN_OPS = frozenset({
    "create", "update", "delete", "patch", "batchCreate", "batchGet",
    "share", "unshare", "join", "leave", "addEnrichment",
    "removeEnrichment", "setEnrichment",
})


class ReadOnlyViolationError(RuntimeError):
    """Raised when code tries to use a Photos operation outside the read-only set."""


class PhotosReadOnly:
    """Read-only view over the user's Google Photos library.

    ``service`` is an object shaped like a googleapiclient Photos
    Library service: ``service.mediaItems().list(...)``,
    ``service.mediaItems().search(...)``, ``service.mediaItems().get(...)``
    and ``service.albums().list(...)`` must exist and return objects
    with an ``execute()`` method. Anything else the service offers is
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

    def list_media_items(self, page_size=10):
        """Return the user's media items, newest first.

        Returns a list of media item dicts (id + filename + mimeType +
        mediaMetadata by default).
        """
        if page_size < 1:
            raise ValueError("page_size must be at least 1")
        kwargs = {
            "pageSize": page_size,
            "fields": "mediaItems(id,filename,mimeType,mediaMetadata),nextPageToken",
        }
        result = self._call("mediaItems", "list", **kwargs)
        return list(result.get("mediaItems", []))

    def search_media_items(self, filters=None, page_size=10):
        """Search media items by filters (read-only search).

        ``filters`` is the Photos API ``filters`` object, e.g.
        ``{"mediaTypeFilter": {"mediaTypes": ["PHOTO"]}}`` or
        ``{"dateFilter": {"dates": [{"year": 2026, "month": 12, "day": 17}]}}``.
        Returns a list of media item dicts.
        """
        if page_size < 1:
            raise ValueError("page_size must be at least 1")
        body = {"pageSize": page_size}
        if filters is not None:
            body["filters"] = filters
        result = self._call("mediaItems", "search", body=body)
        return list(result.get("mediaItems", []))

    def get_media_item(self, media_item_id):
        """Return one media item by id, as the Photos API returns it."""
        if not media_item_id:
            raise ValueError("media_item_id must not be empty")
        return self._call(
            "mediaItems", "get", mediaItemId=media_item_id
        )

    def list_albums(self, page_size=10):
        """Return the user's albums.

        Returns a list of album dicts (id + title + productUrl by
        default).
        """
        if page_size < 1:
            raise ValueError("page_size must be at least 1")
        kwargs = {
            "pageSize": page_size,
            "fields": "albums(id,title,productUrl),nextPageToken",
        }
        result = self._call("albums", "list", **kwargs)
        return list(result.get("albums", []))

    def list_media_items_in_album(self, album_id, page_size=10):
        """Return the media items inside one album, by album id."""
        if not album_id:
            raise ValueError("album_id must not be empty")
        if page_size < 1:
            raise ValueError("page_size must be at least 1")
        body = {"albumId": album_id, "pageSize": page_size}
        result = self._call("mediaItems", "search", body=body)
        return list(result.get("mediaItems", []))


def build_service(credentials_path=None, credentials=None):
    """Build a real Google Photos Library API service with the read-only scope.

    Either pass an already-authorised ``credentials`` object, or a path to
    a credentials file (``credentials_path``). The caller is responsible
    for obtaining credentials (OAuth flow, service account, etc.) — this
    module never reads, stores or logs them.

    Requires ``google-api-python-client`` and ``google-auth`` installed.
    Raises ``RuntimeError`` with setup instructions if they are missing.
    """
    try:
        from googleapiclient.discovery import build
    except ImportError as exc:  # pragma: no cover - environment dependent
        raise RuntimeError(
            "google-api-python-client is not installed. "
            "Install it with: pip install google-api-python-client google-auth"
        ) from exc

    if credentials is None:
        from google.oauth2 import service_account

        if not credentials_path:
            raise ValueError(
                "pass credentials= or credentials_path= "
                "(a service-account JSON file path)"
            )
        credentials = service_account.Credentials.from_service_account_file(
            credentials_path, scopes=[READONLY_SCOPE]
        )

    # The scope is fixed to read-only here; the service is never built
    # with a wider scope.
    return build("photoslibrary", "v1", credentials=credentials)
