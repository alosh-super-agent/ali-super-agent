"""Google Sheets read-only client.

Only three Google API operations are ever used:
- ``spreadsheets.get`` — read a spreadsheet's metadata (sheets, titles)
- ``spreadsheets.values.get`` — read the values of one range
- ``spreadsheets.values.batchGet`` — read the values of several ranges

The client never creates, updates or deletes any spreadsheet or value.
It talks to the Google Sheets API through a *service object* that the
caller injects (a ``googleapiclient`` service built with the read-only
scope, or a fake in tests). The allowed operations are enforced in one
place: ``_call`` rejects any (resource, operation) pair that is not in
``_ALLOWED_OPS``.

Reading a spreadsheet's sheet names (``get_sheet_names``) and turning
values into records (``values_to_records``) is pure local parsing of
data already returned by ``spreadsheets.get`` / ``values.get`` — it
makes no extra API call.

No credentials, tokens or passwords live in this repository. The caller
supplies credentials at runtime (see ``build_service``).
"""

from __future__ import annotations

READONLY_SCOPE = "https://www.googleapis.com/auth/spreadsheets.readonly"

# The only (resource, operation) pairs this module is allowed to use.
_ALLOWED_OPS = frozenset({
    ("spreadsheets", "get"),
    ("values", "get"),
    ("values", "batchGet"),
})

# Operations that must never be called. Listed explicitly so a review can
# see the boundary, and so tests can assert the client never reaches them.
FORBIDDEN_OPS = frozenset({
    "create", "update", "batchUpdate", "append", "clear", "batchClear",
    "delete", "copy", "copyTo", "move", "insert", "remove", "watch",
    "batchUpdateValues", "updateValues",
})


class ReadOnlyViolationError(RuntimeError):
    """Raised when code tries to use a Sheets operation outside the read-only set."""


class SheetsReadOnly:
    """Read-only view over the user's Google Sheets.

    ``service`` is an object shaped like a googleapiclient Sheets service:
    ``service.spreadsheets().get(...)`` and
    ``service.spreadsheets().values().get(...)`` /
    ``service.spreadsheets().values().batchGet(...)`` must exist and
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
        if resource == "spreadsheets":
            resource_obj = self._service.spreadsheets()
        elif resource == "values":
            resource_obj = self._service.spreadsheets().values()
        else:  # pragma: no cover - _ALLOWED_OPS already excludes this
            raise ReadOnlyViolationError(
                "resource %r is not allowed" % (resource,)
            )
        method = getattr(resource_obj, operation)
        return method(**kwargs).execute()

    def get_spreadsheet(self, spreadsheet_id, fields=None,
                        include_grid_data=False):
        """Return one spreadsheet's metadata (sheets, titles, properties)."""
        if not spreadsheet_id:
            raise ValueError("spreadsheet_id must not be empty")
        kwargs = {"spreadsheetId": spreadsheet_id}
        if fields is not None:
            kwargs["fields"] = fields
        if include_grid_data:
            kwargs["includeGridData"] = True
        return self._call("spreadsheets", "get", **kwargs)

    def get_sheet_names(self, spreadsheet_id):
        """Return the titles of the sheets in one spreadsheet.

        Fetches the metadata once (``spreadsheets.get``) and extracts
        the sheet titles locally — no extra API call.
        """
        spreadsheet = self.get_spreadsheet(
            spreadsheet_id, fields="sheets.properties.title"
        )
        return extract_sheet_names(spreadsheet)

    def get_values(self, spreadsheet_id, range_name,
                   value_render_option="FORMATTED_VALUE",
                   date_time_render_option=None,
                   major_dimension="ROWS"):
        """Return the values of one range, as the Sheets API returns them.

        ``range_name`` is an A1 range such as ``"Sheet1!A1:C10"`` or
        just ``"Sheet1"``. Returns a dict with a ``"values"`` key (a
        list of rows, each a list of cells).
        """
        if not spreadsheet_id:
            raise ValueError("spreadsheet_id must not be empty")
        if not range_name:
            raise ValueError("range_name must not be empty")
        kwargs = {
            "spreadsheetId": spreadsheet_id,
            "range": range_name,
            "valueRenderOption": value_render_option,
            "majorDimension": major_dimension,
        }
        if date_time_render_option is not None:
            kwargs["dateTimeRenderOption"] = date_time_render_option
        return self._call("values", "get", **kwargs)

    def get_values_batch(self, spreadsheet_id, ranges,
                         value_render_option="FORMATTED_VALUE",
                         date_time_render_option=None,
                         major_dimension="ROWS"):
        """Return the values of several ranges in one call.

        ``ranges`` is a list of A1 ranges. Returns a dict with a
        ``"valueRanges"`` key, one entry per requested range.
        """
        if not spreadsheet_id:
            raise ValueError("spreadsheet_id must not be empty")
        if not ranges:
            raise ValueError("ranges must not be empty")
        kwargs = {
            "spreadsheetId": spreadsheet_id,
            "ranges": list(ranges),
            "valueRenderOption": value_render_option,
            "majorDimension": major_dimension,
        }
        if date_time_render_option is not None:
            kwargs["dateTimeRenderOption"] = date_time_render_option
        return self._call("values", "batchGet", **kwargs)

    def get_range_records(self, spreadsheet_id, range_name):
        """Return one range as a list of dicts, using its first row as headers.

        Fetches the range once (``values.get``) and converts it locally
        with ``values_to_records`` — no extra API call.
        """
        result = self.get_values(spreadsheet_id, range_name)
        return values_to_records(result.get("values", []))


def extract_sheet_names(spreadsheet):
    """Extract sheet titles from a Sheets API spreadsheet dict (local, no I/O)."""
    names = []
    for sheet in (spreadsheet or {}).get("sheets", []) or []:
        title = ((sheet or {}).get("properties") or {}).get("title")
        if title:
            names.append(title)
    return names


def values_to_records(values):
    """Turn a values grid into a list of dicts (local, no I/O).

    The first row is the header; every following row becomes a dict
    mapping each header to its cell. Short rows are padded with empty
    strings; extra cells beyond the header are ignored.
    """
    rows = list(values or [])
    if not rows:
        return []
    headers = [str(cell) for cell in rows[0]]
    records = []
    for row in rows[1:]:
        record = {}
        for index, header in enumerate(headers):
            record[header] = row[index] if index < len(row) else ""
        records.append(record)
    return records


def build_service(credentials_path=None, credentials=None):
    """Build a real Google Sheets API service with the read-only scope.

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
    return build("sheets", "v4", credentials=credentials)
