"""Google Drive Activity read-only client.

Only one Google API operation is ever used:
- ``activity.query`` — read Drive activity (who did what, when)

The client never creates, updates or deletes anything. It talks to the
Google API through a *service object* that the caller injects (a
``googleapiclient`` service built with a read-only scope, or a fake in
tests). The allowed operation is enforced in one place: ``_call``
rejects any (resource, operation) pair that is not in ``_ALLOWED_OPS``.

Turning a query response into plain activity summaries
(``extract_activities``) is pure local parsing — it makes no extra
API call.

No credentials, tokens or passwords live in this repository. The caller
supplies credentials at runtime (see ``build_service``).
"""

from __future__ import annotations

READONLY_SCOPE = "https://www.googleapis.com/auth/drive.activity.readonly"

# The only (resource, operation) pair this module is allowed to use.
_ALLOWED_OPS = frozenset({
    ("activity", "query"),
})

# Operations that must never be called. The Drive Activity API only
# offers ``query`` in the first place; the set is listed explicitly so
# a review can see the boundary, and so tests can assert the client
# never reaches them — including operations of the neighbouring Drive
# APIs, which this client must never touch.
FORBIDDEN_OPS = frozenset({
    "create", "update", "batchUpdate", "delete", "patch", "copy",
    "export", "watch", "insert", "move", "remove", "emptyTrash",
    "generateIds", "stop", "list", "get",
})


class ReadOnlyViolationError(RuntimeError):
    """Raised when code tries to use an operation outside the read-only set."""


class DriveActivityReadOnly:
    """Read-only view over the user's Google Drive activity.

    ``service`` is an object shaped like a googleapiclient Drive
    Activity service: ``service.activity().query(body={...})`` must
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
        resource_obj = getattr(self._service, resource)()
        method = getattr(resource_obj, operation)
        return method(**kwargs).execute()

    def query_activity(self, ancestor_name=None, item_name=None,
                       page_size=10, page_token=None, filter=None,
                       consolidation_strategy=None):
        """Query Drive activity, optionally filtered.

        ``ancestor_name`` is a Drive item (``items/<id>``) whose
        subtree the activity is about; ``item_name`` is one Drive item
        (``items/<id>``). ``filter`` is a Drive Activity filter string,
        e.g. ``"detail.action_detail_case:EDIT"``. Returns the raw
        ``activity.query`` response dict.
        """
        if page_size < 1:
            raise ValueError("page_size must be at least 1")
        body = {"pageSize": page_size}
        if ancestor_name is not None:
            body["ancestorName"] = ancestor_name
        if item_name is not None:
            body["itemName"] = item_name
        if page_token is not None:
            body["pageToken"] = page_token
        if filter is not None:
            body["filter"] = filter
        if consolidation_strategy is not None:
            body["consolidationStrategy"] = consolidation_strategy
        return self._call("activity", "query", body=body)

    def list_recent_activity(self, page_size=10):
        """Return the most recent Drive activity, newest first."""
        result = self.query_activity(page_size=page_size)
        return list((result or {}).get("activities", []))

    def get_activity_for_item(self, item_name, page_size=10):
        """Return activity for one Drive item, by item name (``items/<id>``)."""
        if not item_name:
            raise ValueError("item_name must not be empty")
        result = self.query_activity(item_name=item_name, page_size=page_size)
        return list((result or {}).get("activities", []))

    def get_activity_summaries(self, page_size=10, **kwargs):
        """Return recent activity as plain local summaries.

        One ``activity.query`` call, then local parsing — no extra
        API call. Each summary has ``time``, ``actors`` (display
        names), ``action`` (e.g. ``EDIT``) and ``targets`` (item
        names).
        """
        result = self.query_activity(page_size=page_size, **kwargs)
        return extract_activities(result)


def extract_activities(response):
    """Extract plain activity summaries from a query response (local, no I/O).

    Walks ``response["activities"]``: each activity contributes its
    timestamp, the display names of its actors, the action detail type
    (e.g. ``EDIT``, ``CREATE``, ``COMMENT``) and the names of its
    targets. Anything missing is skipped, never assumed.
    """
    summaries = []
    for activity in (response or {}).get("activities", []) or []:
        actors = []
        for actor in (activity.get("actors") or []):
            user = (actor.get("user") or {}).get("knownUser") or {}
            name = user.get("personName") or user.get("displayName")
            if name:
                actors.append(name)
        action = None
        detail = activity.get("primaryActionDetail") or {}
        for key in detail:
            action = key
            break
        targets = []
        for target in (activity.get("targets") or []):
            drive_item = target.get("driveItem") or {}
            name = drive_item.get("name") or drive_item.get("title")
            if name:
                targets.append(name)
        summaries.append({
            "time": activity.get("timestamp"),
            "actors": actors,
            "action": action,
            "targets": targets,
        })
    return summaries


def build_service(credentials_path=None, credentials=None):
    """Build a real Drive Activity API service with the read-only scope.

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
    return build("driveactivity", "v2", credentials=credentials)
