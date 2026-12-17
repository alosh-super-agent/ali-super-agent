"""Tests for the Google Docs read-only client.

No network, no credentials, no real Google account: every test uses a
fake service that records every (resource, operation) pair it is asked
to perform. The tests prove the read-only boundary in three ways:

1. Normal use only ever calls ``documents.get`` and ``files.list``.
2. The client refuses any other operation (``_call`` raises
   ``ReadOnlyViolationError``), even if the fake service offers it.
3. The recorded call log of a full session contains no forbidden
   operation — create, batchUpdate, update, delete, copy, export,
   permissions changes, etc. — at all.

Run: ``python3 -m unittest discover -s integrations/docs_readonly -v``
from the repository root.
"""

import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent.parent))

from integrations.docs_readonly import (
    DOCS_MIME_TYPE,
    FORBIDDEN_OPS,
    READONLY_SCOPE,
    DocsReadOnly,
    ReadOnlyViolationError,
)

_FAKE_DOCUMENT = {
    "title": "Test doc",
    "body": {"content": [
        {"paragraph": {"elements": [
            {"textRun": {"content": "Hello "}},
            {"textRun": {"content": "world"}},
        ]}},
        {"paragraph": {"elements": [
            {"textRun": {"content": "Second line"}},
        ]}},
        {"table": {"tableRows": [
            {"tableCells": [{"content": [
                {"paragraph": {"elements": [
                    {"textRun": {"content": "cell one"}},
                ]}},
            ]}]},
        ]}},
    ]},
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


class _FakeDocuments:
    """A documents resource that offers read AND write operations."""

    def __init__(self, log):
        self._log = log
        self.last_get_kwargs = None

    def _method(self, name, response):
        return _FakeMethod(self._log, "documents." + name, response)

    def get(self, **kwargs):
        method = self._method("get", _FAKE_DOCUMENT)
        self.last_get_kwargs = kwargs
        return method(**kwargs)

    def create(self, **kwargs):
        return self._method("create", {})(**kwargs)

    def batchUpdate(self, **kwargs):
        return self._method("batchUpdate", {})(**kwargs)


class _FakeFiles:
    """A files resource that offers read AND write operations."""

    def __init__(self, log):
        self._log = log
        self.last_list_kwargs = None
        self._list_response = {"files": [
            {"id": "d1", "name": "notes", "mimeType": DOCS_MIME_TYPE},
            {"id": "d2", "name": "report", "mimeType": DOCS_MIME_TYPE},
        ]}

    def _method(self, name, response):
        return _FakeMethod(self._log, "files." + name, response)

    def list(self, **kwargs):
        self.last_list_kwargs = kwargs
        return self._method("list", self._list_response)(**kwargs)

    def get(self, **kwargs):
        return self._method("get", {})(**kwargs)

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


class _FakeComments:
    """A comments resource — entirely out of the read-only set."""

    def __init__(self, log):
        self._log = log

    def _method(self, name, response):
        return _FakeMethod(self._log, "comments." + name, response)

    def list(self, **kwargs):
        return self._method("list", {"comments": []})(**kwargs)

    def create(self, **kwargs):
        return self._method("create", {})(**kwargs)

    def delete(self, **kwargs):
        return self._method("delete", {})(**kwargs)


class _FakeService:
    def __init__(self):
        self.calls = []
        self._documents = _FakeDocuments(self.calls)
        self._files = _FakeFiles(self.calls)

    def documents(self):
        return self._documents

    def files(self):
        return self._files

    def permissions(self):
        return _FakePermissions(self.calls)

    def comments(self):
        return _FakeComments(self.calls)


class TestReadOnlyBoundary(unittest.TestCase):
    def setUp(self):
        self.service = _FakeService()
        # Same fake plays both roles: it exposes documents() and files().
        self.client = DocsReadOnly(self.service, drive_service=self.service)

    def test_get_document_only_calls_documents_get(self):
        doc = self.client.get_document("doc-1")
        self.assertEqual(doc["title"], "Test doc")
        self.assertEqual(self.service.calls, ["documents.get"])
        self.assertEqual(
            self.service._documents.last_get_kwargs,
            {"documentId": "doc-1"},
        )

    def test_get_document_text_extracts_text(self):
        text = self.client.get_document_text("doc-1")
        self.assertEqual(text, "Hello world\nSecond line\ncell one")
        # Text extraction is local parsing: still exactly one API call.
        self.assertEqual(self.service.calls, ["documents.get"])

    def test_list_documents_only_calls_files_list(self):
        docs = self.client.list_documents(page_size=5)
        self.assertEqual(len(docs), 2)
        self.assertEqual(docs[0]["id"], "d1")
        self.assertEqual(self.service.calls, ["files.list"])
        self.assertIn(
            DOCS_MIME_TYPE, self.service._files.last_list_kwargs["q"]
        )

    def test_list_documents_in_folder_only_calls_files_list(self):
        docs = self.client.list_documents_in_folder("folder-1")
        self.assertEqual(len(docs), 2)
        self.assertEqual(self.service.calls, ["files.list"])
        self.assertIn(
            "folder-1", self.service._files.last_list_kwargs["q"]
        )

    def test_no_forbidden_operation_is_ever_called(self):
        # A full session: read a document, extract its text, list docs,
        # filter by query, list a folder's docs.
        self.client.get_document("doc-1")
        self.client.get_document_text("doc-1")
        self.client.list_documents()
        self.client.list_documents(query="name contains 'report'")
        self.client.list_documents_in_folder("folder-1")
        forbidden_called = {
            call.split(".", 1)[1] for call in self.service.calls
        } & set(FORBIDDEN_OPS)
        self.assertEqual(forbidden_called, set())
        self.assertTrue(set(self.service.calls) <= {
            "documents.get", "files.list",
        })

    def test_call_rejects_write_operations(self):
        for resource, op in (("documents", "create"),
                             ("documents", "batchUpdate"),
                             ("files", "create"), ("files", "update"),
                             ("files", "delete"), ("files", "copy"),
                             ("files", "export"), ("files", "get"),
                             ("permissions", "create"),
                             ("permissions", "update"),
                             ("permissions", "delete"),
                             ("permissions", "list"),
                             ("comments", "create"),
                             ("comments", "delete")):
            with self.assertRaises(ReadOnlyViolationError, msg="%s.%s" % (resource, op)):
                self.client._call(resource, op, documentId="doc-1")
        self.assertEqual(self.service.calls, [])

    def test_scope_is_readonly(self):
        self.assertEqual(
            READONLY_SCOPE, "https://www.googleapis.com/auth/documents.readonly"
        )
        self.assertNotIn("full", READONLY_SCOPE)
        self.assertNotIn("modify", READONLY_SCOPE)

    def test_empty_document_id_rejected(self):
        with self.assertRaises(ValueError):
            self.client.get_document("")
        with self.assertRaises(ValueError):
            self.client.get_document_text("")

    def test_list_documents_without_drive_service_rejected(self):
        client = DocsReadOnly(self.service)  # no drive_service
        with self.assertRaises(ValueError):
            client.list_documents()
        self.assertEqual(self.service.calls, [])

    def test_invalid_page_size_and_folder_rejected(self):
        with self.assertRaises(ValueError):
            self.client.list_documents(page_size=0)
        with self.assertRaises(ValueError):
            self.client.list_documents_in_folder("")
        with self.assertRaises(ValueError):
            self.client.list_documents_in_folder("folder-1", page_size=0)
        self.assertEqual(self.service.calls, [])


if __name__ == "__main__":
    unittest.main()
