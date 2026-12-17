"""Tests for the Google Contacts (People API) read-only client.

No network, no credentials, no real Google account: every test uses a
fake service that records every (resource, operation) pair it is asked
to perform. The tests prove the read-only boundary in three ways:

1. Normal use only ever calls ``people.connections.list`` and
   ``people.get``.
2. The client refuses any other operation (``_call`` raises
   ``ReadOnlyViolationError``), even if the fake service offers it.
3. The recorded call log of a full session contains no forbidden
   operation — create, update, delete, contact-group changes, batch
   get, search, directory listing, photo changes, etc. — at all.

Run: ``python3 -m unittest discover -s integrations/contacts_readonly -v``
from the repository root.
"""

import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent.parent))

from integrations.contacts_readonly import (
    FORBIDDEN_OPS,
    READONLY_SCOPE,
    ContactsReadOnly,
    ReadOnlyViolationError,
    person_display_name,
)

_FAKE_CONNECTIONS = [
    {"resourceName": "people/c1",
     "names": [{"displayName": "Ali",
                "metadata": {"primary": True}}],
     "emailAddresses": [{"value": "ali@example.com"}]},
    {"resourceName": "people/c2",
     "names": [{"displayName": "Sara"}],
     "emailAddresses": [{"value": "sara@example.com"}]},
    {"resourceName": "people/c3",
     "emailAddresses": [{"value": "no-name@example.com"}]},
]

_FAKE_PERSON = {
    "resourceName": "people/c1",
    "names": [{"displayName": "Ali",
               "metadata": {"primary": True}}],
    "emailAddresses": [{"value": "ali@example.com"}],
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


class _FakeConnections:
    """A connections resource that offers read AND write operations."""

    def __init__(self, log):
        self._log = log
        self.last_list_kwargs = None

    def _method(self, name, response):
        return _FakeMethod(self._log, "connections." + name, response)

    def list(self, **kwargs):
        self.last_list_kwargs = kwargs
        return self._method(
            "list", {"connections": list(_FAKE_CONNECTIONS)})(**kwargs)

    def create(self, **kwargs):
        return self._method("create", {})(**kwargs)


class _FakePeople:
    """A people resource that offers read AND write operations."""

    def __init__(self, log):
        self._log = log
        self.last_get_kwargs = None
        self._connections = _FakeConnections(log)

    def _method(self, name, response):
        return _FakeMethod(self._log, "people." + name, response)

    def connections(self):
        return self._connections

    def get(self, **kwargs):
        self.last_get_kwargs = kwargs
        return self._method("get", dict(_FAKE_PERSON))(**kwargs)

    def getBatchGet(self, **kwargs):
        return self._method("getBatchGet", {})(**kwargs)

    def searchContacts(self, **kwargs):
        return self._method("searchContacts", {})(**kwargs)

    def listDirectoryPeople(self, **kwargs):
        return self._method("listDirectoryPeople", {})(**kwargs)

    def createContact(self, **kwargs):
        return self._method("createContact", {})(**kwargs)

    def updateContact(self, **kwargs):
        return self._method("updateContact", {})(**kwargs)

    def deleteContact(self, **kwargs):
        return self._method("deleteContact", {})(**kwargs)

    def createContactGroup(self, **kwargs):
        return self._method("createContactGroup", {})(**kwargs)

    def updateContactGroup(self, **kwargs):
        return self._method("updateContactGroup", {})(**kwargs)

    def deleteContactGroup(self, **kwargs):
        return self._method("deleteContactGroup", {})(**kwargs)

    def updateContactPhoto(self, **kwargs):
        return self._method("updateContactPhoto", {})(**kwargs)

    def deleteContactPhoto(self, **kwargs):
        return self._method("deleteContactPhoto", {})(**kwargs)


class _FakeService:
    def __init__(self):
        self.calls = []
        self._people = _FakePeople(self.calls)

    def people(self):
        return self._people


class TestReadOnlyBoundary(unittest.TestCase):
    def setUp(self):
        self.service = _FakeService()
        self.client = ContactsReadOnly(self.service)

    def test_list_connections_only_calls_connections_list(self):
        connections = self.client.list_connections(page_size=5)
        self.assertEqual(len(connections), 3)
        self.assertEqual(connections[0]["resourceName"], "people/c1")
        self.assertEqual(self.service.calls, ["connections.list"])
        kwargs = self.service._people._connections.last_list_kwargs
        self.assertEqual(kwargs["resourceName"], "people/me")
        self.assertEqual(kwargs["pageSize"], 5)

    def test_list_connections_with_page_token(self):
        self.client.list_connections(page_size=2, page_token="tok-1")
        self.assertEqual(self.service.calls, ["connections.list"])
        kwargs = self.service._people._connections.last_list_kwargs
        self.assertEqual(kwargs["pageToken"], "tok-1")

    def test_get_person_only_calls_people_get(self):
        person = self.client.get_person("people/c1")
        self.assertEqual(person["resourceName"], "people/c1")
        self.assertEqual(self.service.calls, ["people.get"])
        self.assertEqual(
            self.service._people.last_get_kwargs,
            {"resourceName": "people/c1"},
        )

    def test_get_person_name_extracts_name_locally(self):
        name = self.client.get_person_name("people/c1")
        self.assertEqual(name, "Ali")
        # Name extraction is local parsing: still exactly one API call.
        self.assertEqual(self.service.calls, ["people.get"])

    def test_list_connection_names_extracts_names_locally(self):
        names = self.client.list_connection_names(page_size=10)
        self.assertEqual(names, ["Ali", "Sara", "no-name@example.com"])
        self.assertEqual(self.service.calls, ["connections.list"])

    def test_person_display_name_prefers_primary_then_email(self):
        self.assertEqual(person_display_name(_FAKE_PERSON), "Ali")
        self.assertEqual(
            person_display_name({"names": [{"displayName": "Sara"}]}),
            "Sara",
        )
        self.assertEqual(
            person_display_name(
                {"emailAddresses": [{"value": "x@example.com"}]}),
            "x@example.com",
        )
        self.assertEqual(person_display_name({}), "")
        self.assertEqual(person_display_name(None), "")

    def test_no_forbidden_operation_is_ever_called(self):
        # A full session: list contacts, read one, extract its name,
        # list names, page through the list.
        self.client.list_connections()
        self.client.get_person("people/c1")
        self.client.get_person_name("people/c1")
        self.client.list_connection_names()
        self.client.list_connections(page_size=2, page_token="tok-1")
        forbidden_called = {
            call.split(".", 1)[1] for call in self.service.calls
        } & set(FORBIDDEN_OPS)
        self.assertEqual(forbidden_called, set())
        self.assertTrue(set(self.service.calls) <= {
            "connections.list", "people.get",
        })

    def test_call_rejects_write_operations(self):
        for resource, op in (("people", "createContact"),
                             ("people", "updateContact"),
                             ("people", "deleteContact"),
                             ("people", "createContactGroup"),
                             ("people", "updateContactGroup"),
                             ("people", "deleteContactGroup"),
                             ("people", "getBatchGet"),
                             ("people", "searchContacts"),
                             ("people", "listDirectoryPeople"),
                             ("people", "updateContactPhoto"),
                             ("people", "deleteContactPhoto"),
                             ("connections", "create")):
            with self.assertRaises(ReadOnlyViolationError,
                                   msg="%s.%s" % (resource, op)):
                self.client._call(resource, op, resourceName="people/c1")
        self.assertEqual(self.service.calls, [])

    def test_scope_is_readonly(self):
        self.assertEqual(
            READONLY_SCOPE,
            "https://www.googleapis.com/auth/contacts.readonly",
        )
        self.assertNotIn("full", READONLY_SCOPE)
        self.assertNotIn("modify", READONLY_SCOPE)

    def test_empty_resource_name_rejected(self):
        with self.assertRaises(ValueError):
            self.client.get_person("")
        with self.assertRaises(ValueError):
            self.client.get_person_name("")
        self.assertEqual(self.service.calls, [])

    def test_invalid_page_size_rejected(self):
        with self.assertRaises(ValueError):
            self.client.list_connections(page_size=0)
        with self.assertRaises(ValueError):
            self.client.list_connection_names(page_size=0)
        self.assertEqual(self.service.calls, [])


if __name__ == "__main__":
    unittest.main()
