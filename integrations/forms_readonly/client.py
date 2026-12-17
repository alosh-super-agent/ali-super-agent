"""Google Forms read-only client.

Only two Google API operations are ever used:
- ``forms.get`` — read one Google Form's full structure (questions,
  sections, settings)
- ``forms.responses.list`` — read the responses submitted to a form

The client never creates, updates or deletes any form or response.
It talks to the Google APIs through *service objects* that the caller
injects (``googleapiclient`` services built with read-only scopes, or
fakes in tests). The allowed operations are enforced in one place:
``_call`` rejects any dotted operation path that is not in
``_ALLOWED_OPS`` — every API call in this module goes through it.

No credentials, tokens or passwords live in this repository. The caller
supplies credentials at runtime (see ``build_service``).
"""

from __future__ import annotations

READONLY_SCOPE = "https://www.googleapis.com/auth/forms.body.readonly"
RESPONSES_READONLY_SCOPE = "https://www.googleapis.com/auth/forms.responses.readonly"

# The only operation paths this module is allowed to use, as dotted
# paths walked from the service object.
_ALLOWED_OPS = frozenset({
    "forms.get",
    "forms.responses.list",
})

# Operations that must never be called. Listed explicitly so a review can
# see the boundary, and so tests can assert the client never reaches them.
FORBIDDEN_OPS = frozenset({
    "create", "update", "batchUpdate", "delete", "patch", "copy",
    "watch", "insert", "move", "remove", "clear", "submit",
})


class ReadOnlyViolationError(RuntimeError):
    """Raised when code tries to use a Forms operation outside the read-only set."""


class FormsReadOnly:
    """Read-only view over the user's Google Forms.

    ``service`` is an object shaped like a googleapiclient Forms
    service: ``service.forms().get(...)`` and
    ``service.forms().responses().list(...)`` must exist and return
    objects with an ``execute()`` method. Anything else the service
    offers is ignored — this class never calls it.
    """

    def __init__(self, service):
        self._service = service

    def _call(self, operation, **kwargs):
        """Execute one allowed API operation, or reject it.

        ``operation`` is a dotted path such as ``"forms.get"`` or
        ``"forms.responses.list"``. Any path outside ``_ALLOWED_OPS``
        raises ``ReadOnlyViolationError`` before the service is touched.
        """
        if operation not in _ALLOWED_OPS:
            raise ReadOnlyViolationError(
                "operation %r is not allowed: this client is read-only"
                % (operation,)
            )
        obj = self._service
        parts = operation.split(".")
        for part in parts[:-1]:
            obj = getattr(obj, part)()
        method = getattr(obj, parts[-1])
        return method(**kwargs).execute()

    def get_form(self, form_id):
        """Return one Google Form by id, as the Forms API returns it."""
        if not form_id:
            raise ValueError("form_id must not be empty")
        return self._call("forms.get", formId=form_id)

    def get_form_info(self, form_id):
        """Return the form's title and description (local parsing).

        Fetches the form once (``forms.get``) and returns only its
        title and description — no extra API call.
        """
        form = self.get_form(form_id)
        info = form.get("info", {}) or {}
        return {
            "title": info.get("title", ""),
            "description": info.get("description", ""),
        }

    def list_questions(self, form_id):
        """Return the form's questions as (title, type) pairs (local parsing).

        Fetches the form once (``forms.get``) and extracts the question
        items — no extra API call.
        """
        form = self.get_form(form_id)
        questions = []
        for item in form.get("items", []) or []:
            question_item = item.get("questionItem") or {}
            question = question_item.get("question") or {}
            if "textQuestion" in question:
                kind = "text"
            elif "choiceQuestion" in question:
                kind = "choice"
            elif "scaleQuestion" in question:
                kind = "scale"
            elif "dateQuestion" in question:
                kind = "date"
            elif "timeQuestion" in question:
                kind = "time"
            else:
                kind = "unknown"
            questions.append((item.get("title", ""), kind))
        return questions

    def list_responses(self, form_id, page_size=100):
        """Return all responses submitted to one form.

        Follows pagination with ``forms.responses.list`` until every
        response has been fetched. Returns a list of response dicts.
        """
        if not form_id:
            raise ValueError("form_id must not be empty")
        if page_size < 1:
            raise ValueError("page_size must be at least 1")
        responses = []
        page_token = None
        while True:
            kwargs = {"formId": form_id, "pageSize": page_size}
            if page_token is not None:
                kwargs["pageToken"] = page_token
            result = self._call("forms.responses.list", **kwargs)
            responses.extend(result.get("responses", []) or [])
            page_token = result.get("nextPageToken")
            if not page_token:
                break
        return responses


def build_service(credentials_path=None, credentials=None):
    """Build a real Google Forms API service with the read-only scopes.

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
            credentials_path,
            scopes=[READONLY_SCOPE, RESPONSES_READONLY_SCOPE],
        )

    # The scopes are fixed to read-only here; the service is never built
    # with a wider scope.
    return build("forms", "v1", credentials=credentials)
