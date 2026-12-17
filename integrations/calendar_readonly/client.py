"""Google Calendar read-only client.

Only three Google Calendar API operations are ever used:
- ``calendarList.list`` — list the user's calendars
- ``events.list`` — list events on one calendar
- ``events.get`` — read one event

The client never creates, updates, moves, deletes or watches anything.
It talks to the Calendar API through a *service object* that the caller
injects (a ``googleapiclient`` service built with the read-only scope,
or a fake in tests). The allowed operations are enforced in one place:
``_call`` rejects any (resource, operation) pair that is not in
``_ALLOWED_OPS``.

No credentials, tokens or passwords live in this repository. The caller
supplies credentials at runtime (see ``build_service``).
"""

from __future__ import annotations

READONLY_SCOPE = "https://www.googleapis.com/auth/calendar.readonly"

# The only (resource, operation) pairs this module is allowed to use.
_ALLOWED_OPS = frozenset({
    ("calendarList", "list"),
    ("events", "list"),
    ("events", "get"),
})

# Operations that must never be called. Listed explicitly so a review can
# see the boundary, and so tests can assert the client never reaches them.
FORBIDDEN_OPS = frozenset({
    "insert", "update", "delete", "patch", "move", "watch", "stop",
    "clear", "import", "quickAdd", "create", "remove",
})


class ReadOnlyViolationError(RuntimeError):
    """Raised when code tries to use a Calendar operation outside the read-only set."""


class CalendarReadOnly:
    """Read-only view over the user's Google Calendars.

    ``service`` is an object shaped like a googleapiclient Calendar
    service: ``service.calendarList().list(...)``,
    ``service.events().list(...)`` and ``.get(...)`` must exist and
    return objects with an ``execute()`` method. Anything else the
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

    def list_calendars(self, max_results=10):
        """Return the user's calendars (id + summary), newest first.

        Returns a list of calendar summaries, never events or settings.
        """
        if max_results < 1:
            raise ValueError("max_results must be at least 1")
        result = self._call(
            "calendarList", "list", maxResults=max_results
        )
        return list(result.get("items", []))

    def list_events(self, calendar_id="primary", time_min=None,
                    time_max=None, max_results=10):
        """Return the events on one calendar, in start-time order.

        ``time_min`` / ``time_max`` are RFC 3339 timestamps bounding the
        window, e.g. ``"2026-12-17T00:00:00+03:00"``. Returns a list of
        event summaries (id + summary + start/end).
        """
        if not calendar_id:
            raise ValueError("calendar_id must not be empty")
        if max_results < 1:
            raise ValueError("max_results must be at least 1")
        kwargs = {
            "calendarId": calendar_id,
            "maxResults": max_results,
            "singleEvents": True,
            "orderBy": "startTime",
        }
        if time_min is not None:
            kwargs["timeMin"] = time_min
        if time_max is not None:
            kwargs["timeMax"] = time_max
        result = self._call("events", "list", **kwargs)
        return list(result.get("items", []))

    def get_event(self, calendar_id, event_id):
        """Return one event by id, as the Calendar API returns it."""
        if not calendar_id:
            raise ValueError("calendar_id must not be empty")
        if not event_id:
            raise ValueError("event_id must not be empty")
        return self._call(
            "events", "get", calendarId=calendar_id, eventId=event_id
        )


def build_service(credentials_path=None, credentials=None):
    """Build a real Google Calendar API service with the read-only scope.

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
    return build("calendar", "v3", credentials=credentials)
