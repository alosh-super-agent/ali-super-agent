"""Google Admin SDK Directory read-only client.

Only four Google API operations are ever used:
- ``users.list`` — list users in the Workspace domain
- ``users.get`` — read one user's profile
- ``groups.list`` — list groups in the Workspace domain
- ``groups.get`` — read one group's profile

The client never creates, updates or deletes any user or group. It
talks to the Google Admin SDK Directory API through a *service object*
that the caller injects (a ``googleapiclient`` service built with
read-only scopes, or a fake in tests). The allowed operations are
enforced in one place: ``_call`` rejects any (resource, operation)
pair that is not in ``_ALLOWED_OPS``.

Listing user email addresses (``list_user_emails``) is pure local
parsing of the result returned by ``users.list`` — it makes no extra
API call.

No credentials, tokens or passwords live in this repository. The caller
supplies credentials at runtime (see ``build_service``).
"""

from __future__ import annotations

USER_READONLY_SCOPE = (
    "https://www.googleapis.com/auth/admin.directory.user.readonly"
)
GROUP_READONLY_SCOPE = (
    "https://www.googleapis.com/auth/admin.directory.group.readonly"
)
READONLY_SCOPES = (USER_READONLY_SCOPE, GROUP_READONLY_SCOPE)

# The only (resource, operation) pairs this module is allowed to use.
_ALLOWED_OPS = frozenset({
    ("users", "list"),
    ("users", "get"),
    ("groups", "list"),
    ("groups", "get"),
})

# Operations that must never be called. Listed explicitly so a review can
# see the boundary, and so tests can assert the client never reaches them.
FORBIDDEN_OPS = frozenset({
    "insert", "create", "update", "patch", "delete", "remove",
    "makeAdmin", "undelete", "watch", "move", "signOut", "delete",
    "add", "stop",
})


class ReadOnlyViolationError(RuntimeError):
    """Raised when code tries to use a Directory operation outside the read-only set."""


class DirectoryReadOnly:
    """Read-only view over a Google Workspace directory.

    ``service`` is an object shaped like a googleapiclient Admin SDK
    Directory service: ``service.users().list(...)``,
    ``service.users().get(...)``, ``service.groups().list(...)`` and
    ``service.groups().get(...)`` must exist and return objects with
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

    def list_users(self, domain=None, max_results=10, order_by=None,
                   query=None):
        """Return users in the domain, optionally filtered by a query.

        ``domain`` is the Workspace domain (e.g. ``"example.com"``).
        Returns a list of user dicts (id + primaryEmail + name by
        default).
        """
        if max_results < 1:
            raise ValueError("max_results must be at least 1")
        kwargs = {
            "maxResults": max_results,
            "fields": "users(id,primaryEmail,name)",
        }
        if domain is not None:
            kwargs["domain"] = domain
        if order_by is not None:
            kwargs["orderBy"] = order_by
        if query is not None:
            kwargs["query"] = query
        result = self._call("users", "list", **kwargs)
        return list(result.get("users", []))

    def get_user(self, user_key, fields=None):
        """Return one user by key (primary email or user id)."""
        if not user_key:
            raise ValueError("user_key must not be empty")
        kwargs = {"userKey": user_key}
        if fields is not None:
            kwargs["fields"] = fields
        return self._call("users", "get", **kwargs)

    def list_user_emails(self, domain=None, max_results=10):
        """Return the primary emails of users in the domain.

        Lists users once (``users.list``) and extracts the emails
        locally — no extra API call.
        """
        users = self.list_users(domain=domain, max_results=max_results)
        return [user.get("primaryEmail") for user in users
                if user.get("primaryEmail")]

    def list_groups(self, domain=None, max_results=10, query=None):
        """Return groups in the domain, optionally filtered by a query.

        Returns a list of group dicts (id + email + name by default).
        """
        if max_results < 1:
            raise ValueError("max_results must be at least 1")
        kwargs = {
            "maxResults": max_results,
            "fields": "groups(id,email,name)",
        }
        if domain is not None:
            kwargs["domain"] = domain
        if query is not None:
            kwargs["query"] = query
        result = self._call("groups", "list", **kwargs)
        return list(result.get("groups", []))

    def get_group(self, group_key, fields=None):
        """Return one group by key (group email or group id)."""
        if not group_key:
            raise ValueError("group_key must not be empty")
        kwargs = {"groupKey": group_key}
        if fields is not None:
            kwargs["fields"] = fields
        return self._call("groups", "get", **kwargs)


def build_service(credentials_path=None, credentials=None):
    """Build a real Admin SDK Directory service with read-only scopes.

    Either pass an already-authorised ``credentials`` object, or a path to
    a credentials file (``credentials_path``). The caller is responsible
    for obtaining credentials (OAuth flow, service account with domain-wide
    delegation, etc.) — this module never reads, stores or logs them.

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
            credentials_path, scopes=list(READONLY_SCOPES)
        )

    # The scopes are fixed to read-only here; the service is never built
    # with a wider scope.
    return build("admin", "directory_v1", credentials=credentials)
