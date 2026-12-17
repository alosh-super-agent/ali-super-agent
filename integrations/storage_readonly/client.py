"""Google Cloud Storage read-only client.

Only four Google Cloud Storage (JSON API) operations are ever used:
- ``buckets.list`` — list buckets in a project
- ``buckets.get`` — read one bucket's metadata
- ``objects.list`` — list objects in a bucket
- ``objects.get`` — read one object's metadata (no media download)

The client never creates, updates or deletes any bucket or object.
It talks to the Storage API through a *service object* that the caller
injects (a ``googleapiclient`` service built with the read-only scope,
or a fake in tests). The allowed operations are enforced in one place:
``_call`` rejects any (resource, operation) pair that is not in
``_ALLOWED_OPS``.

Reading an object's *metadata* (``get_object``) is a metadata-only
``objects.get`` — it never downloads object content (no ``alt=media``).

No credentials, tokens or passwords live in this repository. The caller
supplies credentials at runtime (see ``build_service``).
"""

from __future__ import annotations

READONLY_SCOPE = "https://www.googleapis.com/auth/devstorage.read_only"

# The only (resource, operation) pairs this module is allowed to use.
_ALLOWED_OPS = frozenset({
    ("buckets", "list"),
    ("buckets", "get"),
    ("objects", "list"),
    ("objects", "get"),
})

# Operations that must never be called. Listed explicitly so a review can
# see the boundary, and so tests can assert the client never reaches them.
FORBIDDEN_OPS = frozenset({
    "insert", "update", "delete", "patch", "rewrite", "compose", "copy",
    "move", "lockRetentionPolicy", "setIamPolicy", "testIamPermissions",
    "watch", "stop", "download",
})


class ReadOnlyViolationError(RuntimeError):
    """Raised when code tries to use a Storage operation outside the read-only set."""


class StorageReadOnly:
    """Read-only view over the user's Google Cloud Storage.

    ``service`` is an object shaped like a googleapiclient Storage
    service: ``service.buckets().list(...)`` and
    ``service.objects().list(...)`` must exist and return objects with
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

    def list_buckets(self, project, page_size=100):
        """Return the buckets owned by one project, as the API returns them."""
        if not project:
            raise ValueError("project must not be empty")
        if page_size < 1:
            raise ValueError("page_size must be at least 1")
        result = self._call(
            "buckets", "list", project=project, maxResults=page_size
        )
        return list(result.get("items", []))

    def get_bucket(self, bucket):
        """Return one bucket's metadata by name."""
        if not bucket:
            raise ValueError("bucket must not be empty")
        return self._call("buckets", "get", bucket=bucket)

    def list_objects(self, bucket, prefix=None, page_size=100, delimiter=None):
        """Return the objects in one bucket, optionally under a prefix.

        ``prefix`` filters to object names starting with it (a folder-like
        view); ``delimiter`` groups names into "folders" when given (e.g.
        ``"/"``). Returns a list of object metadata dicts (name + size +
        contentType by default).
        """
        if not bucket:
            raise ValueError("bucket must not be empty")
        if page_size < 1:
            raise ValueError("page_size must be at least 1")
        kwargs = {"bucket": bucket, "maxResults": page_size}
        if prefix is not None:
            kwargs["prefix"] = prefix
        if delimiter is not None:
            kwargs["delimiter"] = delimiter
        result = self._call("objects", "list", **kwargs)
        return list(result.get("items", []))

    def get_object(self, bucket, object_name):
        """Return one object's metadata by bucket and object name.

        Metadata only — object content is never downloaded (no
        ``alt=media``).
        """
        if not bucket:
            raise ValueError("bucket must not be empty")
        if not object_name:
            raise ValueError("object_name must not be empty")
        return self._call(
            "objects", "get", bucket=bucket, object=object_name
        )


def build_service(credentials_path=None, credentials=None):
    """Build a real Google Cloud Storage API service with the read-only scope.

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
    return build("storage", "v1", credentials=credentials)
