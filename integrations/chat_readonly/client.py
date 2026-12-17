"""Google Chat read-only client.

Only three Google API operations are ever used:
- ``spaces.list`` — list the user's Google Chat spaces
- ``spaces.messages.list`` — list the messages of one space
- ``spaces.messages.get`` — read one message by name

The client never creates, updates or deletes any space or message.
It talks to the Google Chat API through a *service object* that the
caller injects (a ``googleapiclient`` service built with the
read-only scope, or a fake in tests). The allowed operations are
enforced in one place: ``_call`` rejects any (resource, operation)
pair that is not in ``_ALLOWED_OPS``.

Reading a message's *text* (``get_message_text``) is pure local
parsing of the message returned by ``spaces.messages.get`` — it makes
no extra API call.

No credentials, tokens or passwords live in this repository. The caller
supplies credentials at runtime (see ``build_service``).
"""

from __future__ import annotations

READONLY_SCOPE = "https://www.googleapis.com/auth/chat.spaces.readonly"

# The only (resource, operation) pairs this module is allowed to use.
_ALLOWED_OPS = frozenset({
    ("spaces", "list"),
    ("messages", "list"),
    ("messages", "get"),
})

# Operations that must never be called. Listed explicitly so a review can
# see the boundary, and so tests can assert the client never reaches them.
FORBIDDEN_OPS = frozenset({
    "create", "update", "delete", "patch", "getMembership",
    "createMembership", "deleteMembership", "listMemberships",
    "findDirectMessage", "upload", "download",
})


class ReadOnlyViolationError(RuntimeError):
    """Raised when code tries to use a Chat operation outside the read-only set."""


class ChatReadOnly:
    """Read-only view over the user's Google Chat spaces and messages.

    ``service`` is an object shaped like a googleapiclient Chat
    service: ``service.spaces().list(...)`` and
    ``service.spaces().messages().list(...)`` / ``.get(...)`` must
    exist and return an object with an ``execute()`` method. Anything
    else the service offers is ignored — this class never calls it.
    """

    def __init__(self, service):
        self._service = service

    def _call(self, resource, operation, **kwargs):
        if (resource, operation) not in _ALLOWED_OPS:
            raise ReadOnlyViolationError(
                "operation %r.%r is not allowed: this client is read-only"
                % (resource, operation)
            )
        if resource == "spaces":
            resource_obj = self._service.spaces()
        elif resource == "messages":
            resource_obj = self._service.spaces().messages()
        else:  # pragma: no cover - _ALLOWED_OPS already excludes this
            raise ReadOnlyViolationError(
                "resource %r is not allowed" % (resource,)
            )
        method = getattr(resource_obj, operation)
        return method(**kwargs).execute()

    def list_spaces(self, page_size=10, page_token=None, filter=None):
        """Return the user's Google Chat spaces.

        Returns a list of space dicts (name + displayName by default).
        """
        if page_size < 1:
            raise ValueError("page_size must be at least 1")
        kwargs = {
            "pageSize": page_size,
            "fields": "spaces(name,displayName,spaceType)",
        }
        if page_token is not None:
            kwargs["pageToken"] = page_token
        if filter is not None:
            kwargs["filter"] = filter
        result = self._call("spaces", "list", **kwargs)
        return list(result.get("spaces", []))

    def list_messages(self, space_name, page_size=10, page_token=None,
                      filter=None, order_by=None):
        """Return the messages of one space, by space resource name.

        ``space_name`` looks like ``spaces/AAAA...``. Returns a list
        of message dicts (name + text + sender + createTime by default).
        """
        if not space_name:
            raise ValueError("space_name must not be empty")
        if page_size < 1:
            raise ValueError("page_size must be at least 1")
        kwargs = {
            "parent": space_name,
            "pageSize": page_size,
            "fields": "messages(name,text,sender,createTime)",
        }
        if page_token is not None:
            kwargs["pageToken"] = page_token
        if filter is not None:
            kwargs["filter"] = filter
        if order_by is not None:
            kwargs["orderBy"] = order_by
        result = self._call("messages", "list", **kwargs)
        return list(result.get("messages", []))

    def get_message(self, message_name):
        """Return one message by its resource name.

        ``message_name`` looks like ``spaces/AAAA.../messages/BBBB...``.
        """
        if not message_name:
            raise ValueError("message_name must not be empty")
        return self._call("messages", "get", name=message_name)

    def get_message_text(self, message_name):
        """Return the plain text of one message.

        Fetches the message once (``spaces.messages.get``) and extracts
        its ``text`` field locally — no extra API call.
        """
        message = self.get_message(message_name)
        return (message or {}).get("text", "")


def build_service(credentials_path=None, credentials=None):
    """Build a real Google Chat API service with the read-only scope.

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
    return build("hangoutsChat", "v1", credentials=credentials)
