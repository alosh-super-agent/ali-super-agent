"""Tests for the Google Drive read-only client.

No network, no credentials, no real Google account: every test uses a
fake service that records every (resource, operation) pair it is asked
to perform. The tests prove the read-only boundary in three ways:

1. Normal use only ever calls ``files.list`` and ``files.get``.
2. The client refuses any other operation (``_call`` raises
   ``ReadOnlyViolationError``), even if the fake service offers it.
3. The recorded call log of a full session contains no forbidden
   operation — create, update, delete, copy, export, permissions
   changes, etc. — at all.

Run: ``python3 -m unittest discover -s integrations/drive_readonly -v``
from the repository root.
"""

import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent.parent))

from integrations.drive_readonly import (
    FORBIDDEN_OPS,
    READONLY_SCOPE,
    DriveReadOnly,
    ReadOnlyViolationError,
)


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


class _FakeFiles:
    """A files resource that offers read AND write operations."""

    def __init__(self, log):
        self._log = log
        self._list_response = {"files": [
            {"id": "f1", "name": "notes.txt", "mimeType": "text/plain"},
            {"id": "f2", "name": "report.pdf", "mimeType": "application/pdf"},
        ]}
        self._get_response = {"id": "f1", "name": "notes.txt",
                              "mimeType": "text/plain"}

    def _method(self, name, response):
        return _FakeMethod(self._log, "files." + name, response)

    def list(self, **kwargs):
        return self._method("list", self._list_response)(**kwargs)

    def get(self, **kwargs):
        return self._method("get", self._get_response)(**kwargs)

    def create(self, **kwargs):
        return self._method("create", {})(**kwargs)

    def update(self, **kwargs):
        return self._method("update", {})(**kwargs)

    def delete(self, **kwargs):
        return self._method("delete", {})(**kwargs)

    def copy(self, **kwargs):
        return self._method("copy", {})(**kwargs)

    def export(self, **kwargs):
        return self._method("export", {})(**kwargs)

    def watch(self, **kwargs):
        return self._method("watch", {})(**kwargs)

    def emptyTrash(self, **kwargs):
        return self._method("emptyTrash", {})(**kwargs)

    def generateIds(self, **kwargs):
        return self._method("generateIds", {})(**kwargs)


class _FakePermissions:
    """A permissions resource — entirely out of the read-only set."""

    def __init__(self, log):
        self._log = log

    def _method(self, name, response):
        return _FakeMethod(self._log, "permissions." + name, response)

    def list(self, **kwargs):
        return self._method("list", {"permissions": []})(**kwargs)

    def get(self, **kwargs):
        return self._method("get", {})(**kwargs)

    def create(self, **kwargs):
        return self._method("create", {})(**kwargs)

    def update(self, **kwargs):
        return self._method("update", {})(**kwargs)

    def delete(self, **kwargs):
        return self._method("delete", {})(**kwargs)


class _FakeDrives:
    """A drives resource — entirely out of the read-only set."""

    def __init__(self, log):
        self._log = log

    def _method(self, name, response):
        return _FakeMethod(self._log, "drives." + name, response)

    def list(self, **kwargs):
        return self._method("list", {"drives": []})(**kwargs)

    def get(self, **kwargs):
        return self._method("get", {})(**kwargs)

    def create(self, **kwargs):
        return self._method("create", {})(**kwargs)

    def delete(self, **kwargs):
        return self._method("delete", {})(**kwargs)


class _FakeService:
    def __init__(self):
        self.calls = []

    def files(self):
        return _FakeFiles(self.calls)

    def permissions(self):
        return _FakePermissions(self.calls)

    def drives(self):
        return _FakeDrives(self.calls)


class TestReadOnlyBoundary(unittest.TestCase):
    def setUp(self):
        self.service = _FakeService()
        self.client = DriveReadOnly(self.service)

    def test_list_files_only_calls_files_list(self):
        files = self.client.list_files(page_size=5)
        self.assertEqual(len(files), 2)
        self.assertEqual(files[0]["id"], "f1")
        self.assertEqual(self.service.calls, ["files.list"])

    def test_list_files_with_query_only_calls_files_list(self):
        files = self.client.list_files(
            query="mimeType = 'application/pdf'", page_size=5
        )
        self.assertEqual(len(files), 2)
        self.assertEqual(self.service.calls, ["files.list"])

    def test_get_file_only_calls_files_get(self):
        meta = self.client.get_file("f1")
        self.assertEqual(meta["id"], "f1")
        self.assertEqual(self.service.calls, ["files.get"])

    def test_no_forbidden_operation_is_ever_called(self):
        # A full session: list files, filter by query, list a folder,
        # read one file's metadata.
        self.client.list_files()
        self.client.list_files(query="mimeType = 'application/pdf'")
        self.client.list_files_in_folder("folder-1")
        self.client.get_file("f1")
        forbidden_called = {
            call.split(".", 1)[1] for call in self.service.calls
        } & set(FORBIDDEN_OPS)
        self.assertEqual(forbidden_called, set())
        self.assertTrue(set(self.service.calls) <= {
            "files.list", "files.get",
        })

    def test_call_rejects_write_operations(self):
        for resource, op in (("files", "create"), ("files", "update"),
                             ("files", "delete"), ("files", "copy"),
                             ("files", "export"), ("files", "watch"),
                             ("files", "emptyTrash"),
                             ("files", "generateIds"),
                             ("permissions", "create"),
                             ("permissions", "update"),
                             ("permissions", "delete"),
                             ("permissions", "list"),
                             ("drives", "create"), ("drives", "delete")):
            with self.assertRaises(ReadOnlyViolationError, msg="%s.%s" % (resource, op)):
                self.client._call(resource, op, fileId="f1")
        self.assertEqual(self.service.calls, [])

    def test_scope_is_readonly(self):
        self.assertEqual(
            READONLY_SCOPE, "https://www.googleapis.com/auth/drive.readonly"
        )
        self.assertNotIn("full", READONLY_SCOPE)
        self.assertNotIn("modify", READONLY_SCOPE)

    def test_empty_file_id_rejected(self):
        with self.assertRaises(ValueError):
            self.client.get_file("")

    def test_empty_folder_id_rejected(self):
        with self.assertRaises(ValueError):
            self.client.list_files_in_folder("")

    def test_invalid_page_size_rejected(self):
        with self.assertRaises(ValueError):
            self.client.list_files(page_size=0)
        with self.assertRaises(ValueError):
            self.client.list_files_in_folder("folder-1", page_size=0)


if __name__ == "__main__":
    unittest.main()
