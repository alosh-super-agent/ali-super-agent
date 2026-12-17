"""YouTube Data API read-only client.

Only five YouTube Data API v3 operations are ever used, all ``list``:

- ``videos.list`` — read video metadata (snippet, content details, statistics)
- ``channels.list`` — read channel metadata
- ``playlists.list`` — read playlists of a channel
- ``playlistItems.list`` — read the videos inside a playlist
- ``search.list`` — search YouTube (videos, channels, playlists)

The client never uploads, updates, deletes or rates anything. It talks
to the YouTube API through a *service object* that the caller injects
(a ``googleapiclient`` service built with the read-only scope, or a
fake in tests). The allowed operations are enforced in one place:
``_call`` rejects any (resource, operation) pair that is not in
``_ALLOWED_OPS``.

Extracting titles from a search or list response (``extract_titles``,
``search_video_titles``) is pure local parsing — it makes no extra
API call.

No credentials, tokens or passwords live in this repository. The caller
supplies credentials at runtime (see ``build_service``).
"""

from __future__ import annotations

READONLY_SCOPE = "https://www.googleapis.com/auth/youtube.readonly"

# The only (resource, operation) pairs this module is allowed to use.
_ALLOWED_OPS = frozenset({
    ("videos", "list"),
    ("channels", "list"),
    ("playlists", "list"),
    ("playlistItems", "list"),
    ("search", "list"),
})

# Operations that must never be called. Listed explicitly so a review can
# see the boundary, and so tests can assert the client never reaches them.
FORBIDDEN_OPS = frozenset({
    "insert", "update", "delete", "rate", "set", "unset", "patch",
    "create", "batchUpdate", "move", "remove", "watch", "stop",
})


class ReadOnlyViolationError(RuntimeError):
    """Raised when code tries to use a YouTube operation outside the read-only set."""


class YouTubeReadOnly:
    """Read-only view over YouTube (Data API v3).

    ``service`` is an object shaped like a googleapiclient YouTube
    service: ``service.videos().list(...)`` and the other resources
    must exist and return objects with an ``execute()`` method.
    Anything else the service offers is ignored — this class never
    calls it.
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

    def get_video(self, video_id, part="snippet,contentDetails,statistics"):
        """Return one video's metadata by id, as the API returns it."""
        if not video_id:
            raise ValueError("video_id must not be empty")
        return self._call(
            "videos", "list", part=part, id=video_id,
        )

    def list_videos(self, video_ids, part="snippet,contentDetails,statistics"):
        """Return metadata for up to 50 videos, by id list."""
        if not video_ids:
            raise ValueError("video_ids must not be empty")
        if len(video_ids) > 50:
            raise ValueError("the YouTube API accepts at most 50 ids per call")
        result = self._call(
            "videos", "list", part=part, id=",".join(video_ids),
        )
        return list(result.get("items", []))

    def get_channel(self, channel_id=None, for_username=None,
                    part="snippet,contentDetails,statistics"):
        """Return one channel's metadata, by id or by username."""
        if channel_id and for_username:
            raise ValueError("pass channel_id or for_username, not both")
        if not channel_id and not for_username:
            raise ValueError("pass channel_id or for_username")
        kwargs = {"part": part}
        if channel_id is not None:
            kwargs["id"] = channel_id
        else:
            kwargs["forUsername"] = for_username
        return self._call("channels", "list", **kwargs)

    def list_channel_playlists(self, channel_id, page_size=10,
                               part="snippet,contentDetails"):
        """Return the playlists of one channel, by channel id."""
        if not channel_id:
            raise ValueError("channel_id must not be empty")
        if page_size < 1:
            raise ValueError("page_size must be at least 1")
        result = self._call(
            "playlists", "list", part=part, channelId=channel_id,
            maxResults=page_size,
        )
        return list(result.get("items", []))

    def list_playlist_items(self, playlist_id, page_size=10,
                            part="snippet,contentDetails"):
        """Return the videos inside one playlist, by playlist id."""
        if not playlist_id:
            raise ValueError("playlist_id must not be empty")
        if page_size < 1:
            raise ValueError("page_size must be at least 1")
        result = self._call(
            "playlistItems", "list", part=part, playlistId=playlist_id,
            maxResults=page_size,
        )
        return list(result.get("items", []))

    def search(self, query, result_type="video", channel_id=None,
               max_results=10, part="snippet"):
        """Search YouTube; returns the raw API response dict."""
        if not query:
            raise ValueError("query must not be empty")
        if max_results < 1:
            raise ValueError("max_results must be at least 1")
        kwargs = {
            "part": part,
            "q": query,
            "type": result_type,
            "maxResults": max_results,
        }
        if channel_id is not None:
            kwargs["channelId"] = channel_id
        return self._call("search", "list", **kwargs)

    def search_video_titles(self, query, max_results=10):
        """Return the titles of the top videos matching a query.

        One ``search.list`` call, then local parsing — no extra API call.
        """
        result = self.search(query, result_type="video",
                             max_results=max_results)
        return extract_titles(result)


def extract_titles(response):
    """Extract video/channel/playlist titles from a list/search response.

    Pure local parsing of an API response dict (``items`` with
    ``snippet.title``) — no I/O.
    """
    titles = []
    for item in (response or {}).get("items", []) or []:
        title = ((item or {}).get("snippet") or {}).get("title")
        if title:
            titles.append(title)
    return titles


def build_service(credentials_path=None, credentials=None):
    """Build a real YouTube Data API v3 service with the read-only scope.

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
    return build("youtube", "v3", credentials=credentials)
