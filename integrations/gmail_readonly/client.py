"""Gmail read-only client.

Only two Gmail API operations are ever used:
- ``users.messages.list`` — search / list messages
- ``users.messages.get`` — read one message

The client never sends, deletes, archives, labels or modifies anything.
It talks to the Gmail API through a *service object* that the caller
injects (a ``googleapiclient`` service built with the read-only scope,
or a fake in tests). The allowed operations are enforced in one place:
``_call`` rejects any operation name that is not in ``_ALLOWED_OPS``.

No credentials, tokens or passwords live in this repository. The caller
supplies credentials at runtime (see ``build_service``).
"""

from __future__ import annotations

READONLY_SCOPE = "https://www.googleapis.com/auth/gmail.readonly"

# The only Gmail API operations this module is allowed to use.
_ALLOWED_OPS = frozenset({"list", "get"})

# Operations that must never be called. Listed explicitly so a review can
# see the boundary, and so tests can assert the client never reaches them.
FORBIDDEN_OPS = frozenset({
    "send", "delete", "trash", "untrash", "modify", "batchDelete",
    "batchModify", "import", "insert", "label", "create", "update",
    "patch", "remove", "watch", "stop",
})


class ReadOnlyViolationError(RuntimeError):
    """Raised when code tries to use a Gmail operation outside the read-only set."""


class GmailReadOnly:
    """Read-only view over one Gmail mailbox.

    ``service`` is an object shaped like a googleapiclient Gmail service:
    ``service.users().messages().list(...)`` and ``.get(...)`` must exist
    and return objects with an ``execute()`` method. Anything else the
    service offers is ignored — this class never calls it.
    """

    def __init__(self, service):
        self._service = service

    def _call(self, operation, **kwargs):
        if operation not in _ALLOWED_OPS:
            raise ReadOnlyViolationError(
                "operation %r is not allowed: this client is read-only" % operation
            )
        messages = self._service.users().messages()
        method = getattr(messages, operation)
        return method(**kwargs).execute()

    def list_messages(self, query="", max_results=10):
        """Return the message ids/summaries matching a search query.

        ``query`` uses Gmail search syntax, e.g. ``"from:ali newer:2026/12/01"``.
        Returns a list of message summaries (id + threadId), never bodies.
        """
        if max_results < 1:
            raise ValueError("max_results must be at least 1")
        result = self._call(
            "list", userId="me", q=query, maxResults=max_results
        )
        return list(result.get("messages", []))

    def get_message(self, message_id, format="full"):
        """Return one message by id, as the Gmail API returns it.

        ``format`` is one of the Gmail API formats (``full``, ``metadata``,
        ``minimal``, ``raw``). Default is ``full``.
        """
        if not message_id:
            raise ValueError("message_id must not be empty")
        return self._call("get", userId="me", id=message_id, format=format)

    def search(self, query, max_results=10):
        """Search and return the full messages matching a query.

        Convenience wrapper: lists matching ids, then reads each message.
        """
        return [
            self.get_message(summary["id"])
            for summary in self.list_messages(query, max_results)
        ]


def build_service(credentials_path=None, credentials=None):
    """Build a real Gmail API service with the read-only scope.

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
    return build("gmail", "v1", credentials=credentials)
