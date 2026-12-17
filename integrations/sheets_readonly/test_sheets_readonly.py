"""Tests for the Google Sheets read-only client.

No network, no credentials, no real Google account: every test uses a
fake service that records every (resource, operation) pair it is asked
to perform. The tests prove the read-only boundary in three ways:

1. Normal use only ever calls ``spreadsheets.get``, ``values.get``
   and ``values.batchGet``.
2. The client refuses any other operation (``_call`` raises
   ``ReadOnlyViolationError``), even if the fake service offers it.
3. The recorded call log of a full session contains no forbidden
   operation — create, batchUpdate, update, append, clear, delete,
   etc. — at all.

Run: ``python3 -m unittest discover -s integrations/sheets_readonly -v``
from the repository root.
"""

import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent.parent))

from integrations.sheets_readonly import (
    FORBIDDEN_OPS,
    READONLY_SCOPE,
    ReadOnlyViolationError,
    SheetsReadOnly,
)

_FAKE_SPREADSHEET = {
    "spreadsheetId": "sheet-1",
    "properties": {"title": "Budget"},
    "sheets": [
        {"properties": {"title": "Sheet1"}},
        {"properties": {"title": "Data"}},
    ],
}

_FAKE_VALUES = {
    "range": "Sheet1!A1:C3",
    "majorDimension": "ROWS",
    "values": [
        ["name", "amount", "note"],
        ["rent", "500", "monthly"],
        ["food", "120"],
    ],
}

_FAKE_BATCH_VALUES = {
    "spreadsheetId": "sheet-1",
    "valueRanges": [
        {"range": "Sheet1!A1:B2", "values": [["a", "b"]]},
        {"range": "Data!A1:A1", "values": [["x"]]},
    ],
}


class _FakeMethod:
    """Records one call and returns a canned response."""

    def __init__(self, log, name, response):
        self._log = log
        self._name = name
        self._response = response
        self.kwargs = None

    def __call__(self, **kwargs):
        self.kwargs = kwargs
        return self

    def execute(self):
        self._log.append(self._name)
        return self._response


class _FakeValues:
    """A values resource that offers read AND write operations."""

    def __init__(self, log):
        self._log = log
        self.last_get_kwargs = None
        self.last_batch_get_kwargs = None

    def _method(self, name, response):
        return _FakeMethod(self._log, "values." + name, response)

    def get(self, **kwargs):
        self.last_get_kwargs = kwargs
        return self._method("get", _FAKE_VALUES)(**kwargs)

    def batchGet(self, **kwargs):
        self.last_batch_get_kwargs = kwargs
        return self._method("batchGet", _FAKE_BATCH_VALUES)(**kwargs)

    def update(self, **kwargs):
        return self._method("update", {})(**kwargs)

    def batchUpdate(self, **kwargs):
        return self._method("batchUpdate", {})(**kwargs)

    def append(self, **kwargs):
        return self._method("append", {})(**kwargs)

    def clear(self, **kwargs):
        return self._method("clear", {})(**kwargs)

    def batchClear(self, **kwargs):
        return self._method("batchClear", {})(**kwargs)


class _FakeSpreadsheets:
    """A spreadsheets resource that offers read AND write operations."""

    def __init__(self, log):
        self._log = log
        self._values = _FakeValues(log)
        self.last_get_kwargs = None

    def _method(self, name, response):
        return _FakeMethod(self._log, "spreadsheets." + name, response)

    def get(self, **kwargs):
        self.last_get_kwargs = kwargs
        return self._method("get", _FAKE_SPREADSHEET)(**kwargs)

    def values(self):
        return self._values

    def create(self, **kwargs):
        return self._method("create", {})(**kwargs)

    def batchUpdate(self, **kwargs):
        return self._method("batchUpdate", {})(**kwargs)


class _FakeService:
    def __init__(self):
        self.calls = []
        self._spreadsheets = _FakeSpreadsheets(self.calls)

    def spreadsheets(self):
        return self._spreadsheets


class TestReadOnlyBoundary(unittest.TestCase):
    def setUp(self):
        self.service = _FakeService()
        self.client = SheetsReadOnly(self.service)

    def test_get_spreadsheet_only_calls_spreadsheets_get(self):
        sheet = self.client.get_spreadsheet("sheet-1")
        self.assertEqual(sheet["properties"]["title"], "Budget")
        self.assertEqual(self.service.calls, ["spreadsheets.get"])
        self.assertEqual(
            self.service._spreadsheets.last_get_kwargs,
            {"spreadsheetId": "sheet-1"},
        )

    def test_get_sheet_names_uses_one_get_call(self):
        names = self.client.get_sheet_names("sheet-1")
        self.assertEqual(names, ["Sheet1", "Data"])
        # Name extraction is local parsing: still exactly one API call.
        self.assertEqual(self.service.calls, ["spreadsheets.get"])

    def test_get_values_only_calls_values_get(self):
        result = self.client.get_values("sheet-1", "Sheet1!A1:C3")
        self.assertEqual(result["values"][0], ["name", "amount", "note"])
        self.assertEqual(self.service.calls, ["values.get"])
        self.assertEqual(
            self.service._spreadsheets._values.last_get_kwargs["range"],
            "Sheet1!A1:C3",
        )

    def test_get_values_batch_only_calls_values_batch_get(self):
        result = self.client.get_values_batch(
            "sheet-1", ["Sheet1!A1:B2", "Data!A1:A1"]
        )
        self.assertEqual(len(result["valueRanges"]), 2)
        self.assertEqual(self.service.calls, ["values.batchGet"])
        self.assertEqual(
            self.service._spreadsheets._values.last_batch_get_kwargs["ranges"],
            ["Sheet1!A1:B2", "Data!A1:A1"],
        )

    def test_get_range_records_is_local_parsing(self):
        records = self.client.get_range_records("sheet-1", "Sheet1!A1:C3")
        self.assertEqual(records, [
            {"name": "rent", "amount": "500", "note": "monthly"},
            {"name": "food", "amount": "120", "note": ""},
        ])
        # Records are built locally from one values.get call.
        self.assertEqual(self.service.calls, ["values.get"])

    def test_no_forbidden_operation_is_ever_called(self):
        # A full session: metadata, sheet names, one range, a batch,
        # and records from a range.
        self.client.get_spreadsheet("sheet-1")
        self.client.get_sheet_names("sheet-1")
        self.client.get_values("sheet-1", "Sheet1!A1:C3")
        self.client.get_values_batch("sheet-1", ["Sheet1!A1:B2"])
        self.client.get_range_records("sheet-1", "Sheet1!A1:C3")
        forbidden_called = {
            call.split(".", 1)[1] for call in self.service.calls
        } & set(FORBIDDEN_OPS)
        self.assertEqual(forbidden_called, set())
        self.assertTrue(set(self.service.calls) <= {
            "spreadsheets.get", "values.get", "values.batchGet",
        })

    def test_call_rejects_write_operations(self):
        for resource, op in (("spreadsheets", "create"),
                             ("spreadsheets", "batchUpdate"),
                             ("values", "update"),
                             ("values", "batchUpdate"),
                             ("values", "append"),
                             ("values", "clear"),
                             ("values", "batchClear")):
            with self.assertRaises(ReadOnlyViolationError, msg="%s.%s" % (resource, op)):
                self.client._call(resource, op, spreadsheetId="sheet-1")
        self.assertEqual(self.service.calls, [])

    def test_scope_is_readonly(self):
        self.assertEqual(
            READONLY_SCOPE, "https://www.googleapis.com/auth/spreadsheets.readonly"
        )
        self.assertNotIn("full", READONLY_SCOPE)
        self.assertNotIn("modify", READONLY_SCOPE)

    def test_empty_spreadsheet_id_and_range_rejected(self):
        with self.assertRaises(ValueError):
            self.client.get_spreadsheet("")
        with self.assertRaises(ValueError):
            self.client.get_values("", "Sheet1!A1")
        with self.assertRaises(ValueError):
            self.client.get_values("sheet-1", "")
        with self.assertRaises(ValueError):
            self.client.get_values_batch("sheet-1", [])
        with self.assertRaises(ValueError):
            self.client.get_range_records("sheet-1", "")
        self.assertEqual(self.service.calls, [])

    def test_values_to_records_handles_empty_and_ragged(self):
        from integrations.sheets_readonly import values_to_records

        self.assertEqual(values_to_records([]), [])
        self.assertEqual(values_to_records([["a", "b"]]), [])
        self.assertEqual(
            values_to_records([["a", "b"], ["1"], ["2", "3", "extra"]]),
            [{"a": "1", "b": ""}, {"a": "2", "b": "3"}],
        )
        self.assertEqual(self.service.calls, [])


if __name__ == "__main__":
    unittest.main()
