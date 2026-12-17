"""Google Slides read-only client.

Only two Google API operations are ever used:
- ``presentations.get`` — read one presentation's full content
- ``presentations.pages.get`` — read one slide (page) of a presentation

The client never creates, updates or deletes any presentation. It talks
to the Google APIs through a *service object* that the caller injects
(``googleapiclient`` service built with the read-only scope, or a fake
in tests). The allowed operations are enforced in one place: ``_call``
rejects any (resource, operation) pair that is not in ``_ALLOWED_OPS``.

Reading a presentation's *text* (``get_presentation_text``) is pure
local parsing of the presentation returned by ``presentations.get`` —
it makes no extra API call.

No credentials, tokens or passwords live in this repository. The caller
supplies credentials at runtime (see ``build_service``).
"""

from __future__ import annotations

READONLY_SCOPE = "https://www.googleapis.com/auth/presentations.readonly"

# The only (resource, operation) pairs this module is allowed to use.
_ALLOWED_OPS = frozenset({
    ("presentations", "get"),
    ("pages", "get"),
})

# Operations that must never be called. Listed explicitly so a review can
# see the boundary, and so tests can assert the client never reaches them.
FORBIDDEN_OPS = frozenset({
    "create", "batchUpdate", "update", "delete", "patch", "copy",
    "export", "watch", "insert", "move", "remove", "emptyTrash",
    "generateIds", "stop",
})


class ReadOnlyViolationError(RuntimeError):
    """Raised when code tries to use a Slides operation outside the read-only set."""


class SlidesReadOnly:
    """Read-only view over the user's Google Slides presentations.

    ``service`` is an object shaped like a googleapiclient Slides
    service: ``service.presentations().get(...)`` and
    ``service.presentations().pages().get(...)`` must exist and return
    objects with an ``execute()`` method. Anything else the service
    offers is ignored — this class never calls it.
    """

    def __init__(self, service):
        self._service = service

    def _call(self, resource, operation, **kwargs):
        if (resource, operation) not in _ALLOWED_OPS:
            raise ReadOnlyViolationError(
                "operation %r.%r is not allowed: this client is read-only"
                % (resource, operation)
            )
        if resource == "presentations":
            resource_obj = self._service.presentations()
        elif resource == "pages":
            resource_obj = self._service.presentations().pages()
        else:  # pragma: no cover - _ALLOWED_OPS already excludes this
            raise ReadOnlyViolationError(
                "resource %r is not allowed" % (resource,)
            )
        method = getattr(resource_obj, operation)
        return method(**kwargs).execute()

    def get_presentation(self, presentation_id, fields=None):
        """Return one presentation by id, as the Slides API returns it."""
        if not presentation_id:
            raise ValueError("presentation_id must not be empty")
        kwargs = {"presentationId": presentation_id}
        if fields is not None:
            kwargs["fields"] = fields
        return self._call("presentations", "get", **kwargs)

    def get_page(self, presentation_id, page_object_id):
        """Return one slide (page) of a presentation, by page object id."""
        if not presentation_id:
            raise ValueError("presentation_id must not be empty")
        if not page_object_id:
            raise ValueError("page_object_id must not be empty")
        return self._call("pages", "get", presentationId=presentation_id,
                          pageObjectId=page_object_id)

    def get_presentation_text(self, presentation_id):
        """Return the plain text of one presentation.

        Fetches the presentation once (``presentations.get``) and
        extracts the text of its slides locally — no extra API call.
        Returns the slides' text joined with newlines.
        """
        presentation = self.get_presentation(presentation_id)
        return extract_text(presentation)


def extract_text(presentation):
    """Extract plain text from a Slides API presentation dict (local, no I/O).

    Walks every slide: shapes contribute their text runs, tables are
    walked cell by cell. Anything without text is skipped.
    """
    lines = []
    for slide in (presentation or {}).get("slides", []) or []:
        _walk_page_elements(slide.get("pageElements", []), lines)
    return "\n".join(lines)


def _walk_page_elements(elements, lines):
    for element in elements or []:
        if "shape" in element:
            text = _text_from_text_content(
                (element["shape"] or {}).get("text", {})
            )
            if text.strip():
                lines.append(text.rstrip("\n"))
        elif "table" in element:
            for row in element["table"].get("tableRows", []):
                for cell in row.get("tableCells", []):
                    text = _text_from_text_content(
                        (cell or {}).get("text", {})
                    )
                    if text.strip():
                        lines.append(text.rstrip("\n"))


def _text_from_text_content(text_content):
    return "".join(
        (el.get("textRun") or {}).get("content", "")
        for el in (text_content or {}).get("textElements", [])
    )


def build_service(credentials_path=None, credentials=None):
    """Build a real Google Slides API service with the read-only scope.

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
    return build("slides", "v1", credentials=credentials)
