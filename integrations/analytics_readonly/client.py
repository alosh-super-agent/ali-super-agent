"""Google Analytics Data API read-only client.

Only three Google Analytics operations are ever used:
- ``properties.get`` — read one GA4 property's metadata (Admin API)
- ``properties.runReport`` — run a standard report on a GA4 property
- ``properties.batchRunReports`` — run several reports in one call

The client never creates, updates or deletes any property, report or
data. It talks to the Google APIs through *service objects* that the
caller injects (``googleapiclient`` services built with read-only
scopes, or fakes in tests). The allowed operations are enforced in one
place: ``_call`` rejects any (resource, operation) pair that is not in
``_ALLOWED_OPS``.

``run_report`` builds the report request body locally from dimensions,
metrics and date ranges — no extra API call. ``get_property`` needs the
Admin API service (see ``build_admin_service``); the report methods
need the Data API service (see ``build_service``).

No credentials, tokens or passwords live in this repository. The caller
supplies credentials at runtime (see ``build_service``).
"""

from __future__ import annotations

READONLY_SCOPE = "https://www.googleapis.com/auth/analytics.readonly"

# The only (resource, operation) pairs this module is allowed to use.
_ALLOWED_OPS = frozenset({
    ("properties", "get"),
    ("properties", "runReport"),
    ("properties", "batchRunReports"),
})

# Operations that must never be called. Listed explicitly so a review can
# see the boundary, and so tests can assert the client never reaches them.
FORBIDDEN_OPS = frozenset({
    "create", "update", "delete", "patch", "batchUpdate",
    "getMetadata", "createDataStream", "deleteDataStream",
    "updateDataStream", "createMeasurementProtocolSecret",
    "deleteMeasurementProtocolSecret", "archive", "createConversionEvent",
    "deleteConversionEvent", "createAudience", "updateAudience",
    "archiveAudience", "createCustomDimension", "updateCustomDimension",
    "archiveCustomDimension", "createCustomMetric", "updateCustomMetric",
    "archiveCustomMetric",
})


class ReadOnlyViolationError(RuntimeError):
    """Raised when code tries to use an Analytics operation outside the read-only set."""


class AnalyticsReadOnly:
    """Read-only view over the user's Google Analytics data.

    ``service`` is an object shaped like a googleapiclient Analytics
    Data API service: ``service.properties().runReport(...)`` and
    ``service.properties().batchRunReports(...)`` must exist and return
    objects with an ``execute()`` method. ``admin_service`` is an
    optional object shaped like an Analytics Admin API service
    (``service.properties().get(...)``); it is only needed to read a
    property's metadata — pass the service built by
    ``build_admin_service``. Anything else either service offers is
    ignored — this class never calls it.
    """

    def __init__(self, service, admin_service=None):
        self._service = service
        self._admin_service = admin_service

    def _call(self, resource, operation, **kwargs):
        if (resource, operation) not in _ALLOWED_OPS:
            raise ReadOnlyViolationError(
                "operation %r.%r is not allowed: this client is read-only"
                % (resource, operation)
            )
        if operation == "get":
            if self._admin_service is None:
                raise ValueError(
                    "reading a property needs an Admin API service: pass "
                    "admin_service= (built with the analytics.readonly scope)"
                )
            service = self._admin_service
        else:
            service = self._service
        resource_obj = getattr(service, resource)()
        method = getattr(resource_obj, operation)
        return method(**kwargs).execute()

    def get_property(self, name):
        """Return one GA4 property by resource name, e.g. ``properties/123``."""
        if not name:
            raise ValueError("name must not be empty")
        return self._call("properties", "get", name=name)

    def run_report(self, property_name, body):
        """Run a standard report on one GA4 property.

        ``property_name`` is the resource name, e.g. ``properties/123``.
        ``body`` is the report request dict exactly as the Data API
        expects it (dimensions, metrics, dateRanges, ...).
        """
        if not property_name:
            raise ValueError("property_name must not be empty")
        if not isinstance(body, dict) or not body:
            raise ValueError("body must be a non-empty dict")
        return self._call(
            "properties", "runReport", property=property_name, body=body
        )

    def run_report_simple(self, property_name, dimensions, metrics,
                          start_date, end_date, limit=None):
        """Run a report built locally from dimensions, metrics and a date range.

        Builds the request body locally — no extra API call — then runs
        ``properties.runReport``. ``dimensions`` and ``metrics`` are lists
        of API names, e.g. ``["country"]`` and ``["sessions"]``.
        ``start_date``/``end_date`` are ``YYYY-MM-DD`` strings (or the
        relative values the API accepts, e.g. ``"7daysAgo"``).
        """
        if not dimensions and not metrics:
            raise ValueError("at least one dimension or metric is required")
        body = {
            "dimensions": [{"name": name} for name in dimensions],
            "metrics": [{"name": name} for name in metrics],
            "dateRanges": [{"startDate": start_date, "endDate": end_date}],
        }
        if limit is not None:
            if limit < 1:
                raise ValueError("limit must be at least 1")
            body["limit"] = limit
        return self.run_report(property_name, body)

    def batch_run_reports(self, property_name, requests):
        """Run several reports on one GA4 property in a single call.

        ``requests`` is a list of report request dicts, exactly as the
        Data API expects them.
        """
        if not property_name:
            raise ValueError("property_name must not be empty")
        if not requests:
            raise ValueError("requests must not be empty")
        return self._call(
            "properties", "batchRunReports",
            property=property_name, body={"requests": list(requests)},
        )


def build_service(credentials_path=None, credentials=None):
    """Build a real Google Analytics Data API service with the read-only scope.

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
    return build("analyticsdata", "v1beta", credentials=credentials)


def build_admin_service(credentials_path=None, credentials=None):
    """Build an Analytics Admin API service with the read-only scope.

    Same credential handling as ``build_service``, but builds the Admin
    API service — used only for ``properties.get`` to read a property's
    metadata. The read-only scope covers it as well.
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

    return build("analyticsadmin", "v1alpha", credentials=credentials)
