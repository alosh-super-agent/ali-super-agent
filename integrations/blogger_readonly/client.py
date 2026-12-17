"""Blogger read-only client.

Only four Google API operations are ever used:
- ``blogs.get`` — read one blog's metadata
- ``blogs.listByUser`` — list the user's blogs
- ``posts.list`` — list a blog's posts
- ``posts.get`` — read one post's full content

The client never creates, updates, deletes, publishes or reverts any
blog or post. It talks to the Google APIs through *service objects*
that the caller injects (``googleapiclient`` services built with
read-only scopes, or fakes in tests). The allowed operations are
enforced in one place: ``_call`` rejects any (resource, operation)
pair that is not in ``_ALLOWED_OPS``.

Reading a post's *text* (``get_post_text``) is pure local parsing of
the post returned by ``posts.get`` — it makes no extra API call.

No credentials, tokens or passwords live in this repository. The caller
supplies credentials at runtime (see ``build_service``).
"""

from __future__ import annotations

from html.parser import HTMLParser

READONLY_SCOPE = "https://www.googleapis.com/auth/blogger.readonly"

# The only (resource, operation) pairs this module is allowed to use.
_ALLOWED_OPS = frozenset({
    ("blogs", "get"),
    ("blogs", "listByUser"),
    ("posts", "list"),
    ("posts", "get"),
})

# Operations that must never be called. Listed explicitly so a review can
# see the boundary, and so tests can assert the client never reaches them.
FORBIDDEN_OPS = frozenset({
    "insert", "update", "delete", "publish", "revert", "patch",
    "approve", "markAsSpam", "removeContent", "create", "move",
    "getByUrl", "getByPath", "search",
})


class ReadOnlyViolationError(RuntimeError):
    """Raised when code tries to use a Blogger operation outside the read-only set."""


class BloggerReadOnly:
    """Read-only view over the user's Blogger blogs and posts.

    ``service`` is an object shaped like a googleapiclient Blogger
    service: ``service.blogs().get(...)`` and ``service.posts().list(...)``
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

    def get_blog(self, blog_id, fields=None):
        """Return one blog by id, as the Blogger API returns it."""
        if not blog_id:
            raise ValueError("blog_id must not be empty")
        kwargs = {"blogId": blog_id}
        if fields is not None:
            kwargs["fields"] = fields
        return self._call("blogs", "get", **kwargs)

    def list_blogs(self, page_size=10, fetch_user_info=False):
        """Return the user's blogs (``blogs.listByUser``, userId "self").

        Returns a list of blog metadata dicts (id + name + url by
        default).
        """
        if page_size < 1:
            raise ValueError("page_size must be at least 1")
        result = self._call(
            "blogs",
            "listByUser",
            userId="self",
            maxResults=page_size,
            fetchUserInfo=fetch_user_info,
        )
        return list(result.get("items", []))

    def list_posts(self, blog_id, page_size=10, labels=None, status=None):
        """Return a blog's posts, optionally filtered by labels.

        Returns a list of post dicts (id + title + url + published by
        default). ``status`` filters by post status, e.g. ``"LIVE"``.
        """
        if not blog_id:
            raise ValueError("blog_id must not be empty")
        if page_size < 1:
            raise ValueError("page_size must be at least 1")
        kwargs = {
            "blogId": blog_id,
            "maxResults": page_size,
            "fetchBodies": False,
        }
        if labels is not None:
            kwargs["labels"] = labels
        if status is not None:
            kwargs["status"] = status
        result = self._call("posts", "list", **kwargs)
        return list(result.get("items", []))

    def list_posts_by_label(self, blog_id, label, page_size=10):
        """Return a blog's posts carrying one label."""
        if not label:
            raise ValueError("label must not be empty")
        return self.list_posts(blog_id, page_size=page_size, labels=label)

    def get_post(self, blog_id, post_id, fields=None):
        """Return one post by id, as the Blogger API returns it."""
        if not blog_id:
            raise ValueError("blog_id must not be empty")
        if not post_id:
            raise ValueError("post_id must not be empty")
        kwargs = {"blogId": blog_id, "postId": post_id}
        if fields is not None:
            kwargs["fields"] = fields
        return self._call("posts", "get", **kwargs)

    def get_post_text(self, blog_id, post_id):
        """Return the plain text of one post.

        Fetches the post once (``posts.get``) and strips the HTML of
        its ``content`` locally — no extra API call.
        """
        post = self.get_post(blog_id, post_id)
        return extract_text(post)


def extract_text(post):
    """Extract plain text from a Blogger API post dict (local, no I/O).

    Strips the HTML tags of the post's ``content`` field using the
    standard library HTML parser. Returns "" for a post without content.
    """
    content = (post or {}).get("content", "") or ""
    parser = _TextExtractor()
    parser.feed(content)
    parser.close()
    return parser.text.strip()


class _TextExtractor(HTMLParser):
    """Collects text data, dropping all tags."""

    def __init__(self):
        super().__init__()
        self._parts = []

    def handle_data(self, data):
        self._parts.append(data)

    @property
    def text(self):
        return "".join(self._parts)


def build_service(credentials_path=None, credentials=None):
    """Build a real Blogger API service with the read-only scope.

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
    return build("blogger", "v3", credentials=credentials)
