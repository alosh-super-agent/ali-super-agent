"""Google Docs read-only client.

Only two Google API operations are ever used:
- ``documents.get`` — read one Google Doc's full content
- ``files.list`` — find Google Docs in Drive (via the Drive API)

The client never creates, updates or deletes any document. It talks to
the Google APIs through *service objects* that the caller injects
(``googleapiclient`` services built with read-only scopes, or fakes in
tests). The allowed operations are enforced in one place: ``_call``
rejects any (resource, operation) pair that is not in ``_ALLOWED_OPS``.

Reading a document's *text* (``get_document_text``) is pure local
parsing of the document returned by ``documents.get`` — it makes no
extra API call.

No credentials, tokens or passwords live in this repository. The caller
supplies credentials at runtime (see ``build_service``).
"""

from __future__ import annotations

READONLY_SCOPE = "https://www.googleapis.com/auth/documents.readonly"
# Drive scope needed only to list documents (files.list); still read-only.
DRIVE_READONLY_SCOPE = "https://www.googleapis.com/auth/drive.readonly"

# Google Docs MIME type, used to filter Drive listings to documents only.
DOCS_MIME_TYPE = "application/vnd.google-apps.document"

# The only (resource, operation) pairs this module is allowed to use.
_ALLOWED_OPS = frozenset({
    ("documents", "get"),
    ("files", "list"),
})

# Operations that must never be called. Listed explicitly so a review can
# see the boundary, and so tests can assert the client never reaches them.
FORBIDDEN_OPS = frozenset({
    "create", "update", "batchUpdate", "delete", "patch", "copy",
    "export", "watch", "insert", "move", "remove", "emptyTrash",
    "generateIds", "stop",
})


class ReadOnlyViolationError(RuntimeError):
    """Raised when code tries to use a Docs operation outside the read-only set."""


class DocsReadOnly:
    """Read-only view over the user's Google Docs.

    ``service`` is an object shaped like a googleapiclient Docs service:
    ``service.documents().get(...)`` must exist and return an object
    with an ``execute()`` method. ``drive_service`` is an optional
    object shaped like a Drive service (``service.files().list(...)``);
    it is only needed to *find* documents — pass the service built by
    ``build_drive_service`` (or ``integrations.drive_readonly``).
    Anything else either service offers is ignored — this class never
    calls it.
    """

    def __init__(self, service, drive_service=None):
        self._service = service
        self._drive_service = drive_service

    def _call(self, resource, operation, **kwargs):
        if (resource, operation) not in _ALLOWED_OPS:
            raise ReadOnlyViolationError(
                "operation %r.%r is not allowed: this client is read-only"
                % (resource, operation)
            )
        if resource == "documents":
            service = self._service
        elif resource == "files":
            if self._drive_service is None:
                raise ValueError(
                    "listing documents needs a Drive service: pass "
                    "drive_service= (built with the drive.readonly scope)"
                )
            service = self._drive_service
        else:  # pragma: no cover - _ALLOWED_OPS already excludes this
            raise ReadOnlyViolationError(
                "resource %r is not allowed" % (resource,)
            )
        resource_obj = getattr(service, resource)()
        method = getattr(resource_obj, operation)
        return method(**kwargs).execute()

    def get_document(self, document_id, fields=None):
        """Return one Google Doc by id, as the Docs API returns it."""
        if not document_id:
            raise ValueError("document_id must not be empty")
        kwargs = {"documentId": document_id}
        if fields is not None:
            kwargs["fields"] = fields
        return self._call("documents", "get", **kwargs)

    def get_document_text(self, document_id):
        """Return the plain text of one Google Doc.

        Fetches the document once (``documents.get``) and extracts the
        text of its paragraphs locally — no extra API call. Returns the
        paragraphs joined with newlines.
        """
        document = self.get_document(document_id)
        return extract_text(document)

    def list_documents(self, query=None, page_size=10, order_by=None):
        """Return Google Docs in Drive, optionally filtered by a query.

        ``query`` is an extra Drive search string appended to the
        documents-only filter, e.g. ``"name contains 'report'"``.
        Returns a list of file metadata dicts (id + name + mimeType by
        default). Needs a Drive service (see the constructor).
        """
        if page_size < 1:
            raise ValueError("page_size must be at least 1")
        q = "mimeType = '%s' and trashed = false" % DOCS_MIME_TYPE
        if query is not None:
            q = "(%s) and (%s)" % (q, query)
        kwargs = {
            "q": q,
            "pageSize": page_size,
            "fields": "files(id,name,mimeType,modifiedTime)",
        }
        if order_by is not None:
            kwargs["orderBy"] = order_by
        result = self._call("files", "list", **kwargs)
        return list(result.get("files", []))

    def list_documents_in_folder(self, folder_id, page_size=10):
        """Return the Google Docs directly inside one folder, by folder id."""
        if not folder_id:
            raise ValueError("folder_id must not be empty")
        return self.list_documents(
            query="'%s' in parents" % folder_id,
            page_size=page_size,
        )


def extract_text(document):
    """Extract plain text from a Docs API document dict (local, no I/O).

    Walks the document body: paragraphs contribute their text runs,
    tables are walked cell by cell. Anything without text is skipped.
    """
    body = (document or {}).get("body", {}) or {}
    lines = []
    _walk_content(body.get("content", []), lines)
    return "\n".join(lines)


def _walk_content(elements, lines):
    for element in elements or []:
        if "paragraph" in element:
            text = "".join(
                (el.get("textRun") or {}).get("content", "")
                for el in element["paragraph"].get("elements", [])
            )
            if text.strip():
                lines.append(text.rstrip("\n"))
        elif "table" in element:
            for row in element["table"].get("tableRows", []):
                for cell in row.get("tableCells", []):
                    _walk_content(cell.get("content", []), lines)


def build_service(credentials_path=None, credentials=None):
    """Build a real Google Docs API service with the read-only scope.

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
    return build("docs", "v1", credentials=credentials)


def build_drive_service(credentials_path=None, credentials=None):
    """Build a Drive API service with the read-only scope (for listing docs).

    Same credential handling as ``build_service``, but builds the Drive
    v3 service with ``drive.readonly`` — used only for ``files.list``
    to find documents. A service built by
    ``integrations.drive_readonly.build_service`` works too.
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
            credentials_path, scopes=[DRIVE_READONLY_SCOPE]
        )

    return build("drive", "v3", credentials=credentials)
