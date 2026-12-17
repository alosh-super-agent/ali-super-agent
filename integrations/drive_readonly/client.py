"""Google Drive read-only client.

Only two Google Drive API operations are ever used:
- ``files.list`` — list files (optionally filtered by a query)
- ``files.get`` — read one file's metadata

The client never creates, updates, copies, exports, deletes or
changes permissions on anything. It talks to the Drive API through a
*service object* that the caller injects (a ``googleapiclient``
service built with the read-only scope, or a fake in tests). The
allowed operations are enforced in one place: ``_call`` rejects any
(resource, operation) pair that is not in ``_ALLOWED_OPS``.

No credentials, tokens or passwords live in this repository. The caller
supplies credentials at runtime (see ``build_service``).
"""

from __future__ import annotations

READONLY_SCOPE = "https://www.googleapis.com/auth/drive.readonly"

# The only (resource, operation) pairs this module is allowed to use.
_ALLOWED_OPS = frozenset({
    ("files", "list"),
    ("files", "get"),
})

# Operations that must never be called. Listed explicitly so a review can
# see the boundary, and so tests can assert the client never reaches them.
FORBIDDEN_OPS = frozenset({
    "create", "update", "delete", "patch", "copy", "export", "watch",
    "emptyTrash", "generateIds", "move", "remove", "insert", "stop",
})


class ReadOnlyViolationError(RuntimeError):
    """Raised when code tries to use a Drive operation outside the read-only set."""


class DriveReadOnly:
    """Read-only view over the user's Google Drive.

    ``service`` is an object shaped like a googleapiclient Drive
    service: ``service.files().list(...)`` and ``.get(...)`` must exist
    and return objects with an ``execute()`` method. Anything else the
    service offers is ignored — this class never calls it.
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

    def list_files(self, query=None, page_size=10, order_by=None,
                   fields=None):
        """Return files in Drive, optionally filtered by a Drive query.

        ``query`` is a Drive search string, e.g.
        ``"mimeType = 'application/pdf'"`` or
        ``"'<folder-id>' in parents"``. Returns a list of file
        metadata dicts (id + name + mimeType by default).
        """
        if page_size < 1:
            raise ValueError("page_size must be at least 1")
        kwargs = {
            "pageSize": page_size,
            "fields": fields or "files(id,name,mimeType,modifiedTime)",
        }
        if query is not None:
            kwargs["q"] = query
        if order_by is not None:
            kwargs["orderBy"] = order_by
        result = self._call("files", "list", **kwargs)
        return list(result.get("files", []))

    def list_files_in_folder(self, folder_id, page_size=10):
        """Return the files directly inside one folder, by folder id."""
        if not folder_id:
            raise ValueError("folder_id must not be empty")
        return self.list_files(
            query="'%s' in parents and trashed = false" % folder_id,
            page_size=page_size,
        )

    def get_file(self, file_id, fields=None):
        """Return one file's metadata by id, as the Drive API returns it."""
        if not file_id:
            raise ValueError("file_id must not be empty")
        return self._call(
            "files", "get", fileId=file_id,
            fields=fields or "id,name,mimeType,size,modifiedTime",
        )


def build_service(credentials_path=None, credentials=None):
    """Build a real Google Drive API service with the read-only scope.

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
    return build("drive", "v3", credentials=credentials)
