"""Google Tasks read-only client.

Only four Google API operations are ever used:
- ``tasklists.list`` — list the user's task lists
- ``tasklists.get`` — read one task list
- ``tasks.list`` — list the tasks in one task list
- ``tasks.get`` — read one task

The client never creates, updates, moves or deletes any task list or
task. It talks to the Google Tasks API through a *service object* that
the caller injects (a ``googleapiclient`` service built with the
read-only scope, or a fake in tests). The allowed operations are
enforced in one place: ``_call`` rejects any (resource, operation)
pair that is not in ``_ALLOWED_OPS``.

No credentials, tokens or passwords live in this repository. The caller
supplies credentials at runtime (see ``build_service``).
"""

from __future__ import annotations

READONLY_SCOPE = "https://www.googleapis.com/auth/tasks.readonly"

# The only (resource, operation) pairs this module is allowed to use.
_ALLOWED_OPS = frozenset({
    ("tasklists", "list"),
    ("tasklists", "get"),
    ("tasks", "list"),
    ("tasks", "get"),
})

# Operations that must never be called. Listed explicitly so a review can
# see the boundary, and so tests can assert the client never reaches them.
FORBIDDEN_OPS = frozenset({
    "insert", "update", "patch", "delete", "move", "clear",
})


class ReadOnlyViolationError(RuntimeError):
    """Raised when code tries to use a Tasks operation outside the read-only set."""


class TasksReadOnly:
    """Read-only view over the user's Google Tasks.

    ``service`` is an object shaped like a googleapiclient Tasks
    service: ``service.tasklists().list(...)`` and
    ``service.tasks().list(...)`` must exist and return objects with an
    ``execute()`` method. Anything else the service offers is ignored —
    this class never calls it.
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

    def list_tasklists(self, max_results=100, page_token=None):
        """Return the user's task lists (id + title by default)."""
        if max_results < 1:
            raise ValueError("max_results must be at least 1")
        kwargs = {"maxResults": max_results}
        if page_token is not None:
            kwargs["pageToken"] = page_token
        result = self._call("tasklists", "list", **kwargs)
        return list(result.get("items", []))

    def get_tasklist(self, tasklist_id):
        """Return one task list by id, as the Tasks API returns it."""
        if not tasklist_id:
            raise ValueError("tasklist_id must not be empty")
        return self._call("tasklists", "get", tasklist=tasklist_id)

    def list_tasks(self, tasklist_id, show_completed=None,
                   show_deleted=None, show_hidden=None,
                   max_results=100, page_token=None):
        """Return the tasks in one task list.

        ``show_completed``, ``show_deleted`` and ``show_hidden`` are
        passed through to the API only when given; the API defaults
        apply otherwise. Returns a list of task dicts.
        """
        if not tasklist_id:
            raise ValueError("tasklist_id must not be empty")
        if max_results < 1:
            raise ValueError("max_results must be at least 1")
        kwargs = {"tasklist": tasklist_id, "maxResults": max_results}
        if show_completed is not None:
            kwargs["showCompleted"] = show_completed
        if show_deleted is not None:
            kwargs["showDeleted"] = show_deleted
        if show_hidden is not None:
            kwargs["showHidden"] = show_hidden
        if page_token is not None:
            kwargs["pageToken"] = page_token
        result = self._call("tasks", "list", **kwargs)
        return list(result.get("items", []))

    def list_open_tasks(self, tasklist_id, max_results=100):
        """Return the not-yet-completed tasks in one task list.

        Fetches the list once (``tasks.list`` with
        ``showCompleted=False``) and returns it — no extra API call.
        """
        return self.list_tasks(
            tasklist_id, show_completed=False, max_results=max_results
        )

    def get_task(self, tasklist_id, task_id):
        """Return one task by id, as the Tasks API returns it."""
        if not tasklist_id:
            raise ValueError("tasklist_id must not be empty")
        if not task_id:
            raise ValueError("task_id must not be empty")
        return self._call(
            "tasks", "get", tasklist=tasklist_id, task=task_id
        )


def build_service(credentials_path=None, credentials=None):
    """Build a real Google Tasks API service with the read-only scope.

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
    return build("tasks", "v1", credentials=credentials)
