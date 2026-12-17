"""Tests for the Google Forms read-only client.

No network, no credentials, no real Google account: every test uses a
fake service that records every operation path it is asked to
perform. The tests prove the read-only boundary in three ways:

1. Normal use only ever calls ``forms.get`` and
   ``forms.responses.list``.
2. The client refuses any other operation (``_call`` raises
   ``ReadOnlyViolationError``), even if the fake service offers it.
3. The recorded call log of a full session contains no forbidden
   operation — create, batchUpdate, update, delete, submit, etc. —
   at all.

Run: ``python3 -m unittest discover -s integrations/forms_readonly -v``
from the repository root.
"""

import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent.parent))

from integrations.forms_readonly import (
    FORBIDDEN_OPS,
    READONLY_SCOPE,
    RESPONSES_READONLY_SCOPE,
    FormsReadOnly,
    ReadOnlyViolationError,
)

_FAKE_FORM = {
    "formId": "form-1",
    "info": {
        "title": "Feedback form",
        "description": "Tell us what you think",
    },
    "items": [
        {"title": "Your name", "questionItem": {"question": {
            "textQuestion": {},
        }}},
        {"title": "Rating", "questionItem": {"question": {
            "scaleQuestion": {"low": 1, "high": 5},
        }}},
        {"title": "Favourite colour", "questionItem": {"question": {
            "choiceQuestion": {"options": [{"value": "Red"}, {"value": "Blue"}]},
        }}},
        {"title": "Visit date", "questionItem": {"question": {
            "dateQuestion": {},
        }}},
        {"title": "Notes", "questionItem": {"question": {}}},
    ],
}

_FAKE_RESPONSES_PAGE_1 = {
    "responses": [
        {"responseId": "r1", "answers": {"q1": {"textAnswers": {"answers": [{"value": "Ali"}]}}}},
        {"responseId": "r2", "answers": {}},
    ],
    "nextPageToken": "tok-2",
}

_FAKE_RESPONSES_PAGE_2 = {
    "responses": [
        {"responseId": "r3", "answers": {}},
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


class _FakeResponses:
    """A responses resource that offers read AND write operations."""

    def __init__(self, log):
        self._log = log
        self.last_list_kwargs = None
        self._list_calls = 0

    def _method(self, name, response):
        return _FakeMethod(self._log, "forms.responses." + name, response)

    def list(self, **kwargs):
        self._list_calls += 1
        self.last_list_kwargs = kwargs
        response = _FAKE_RESPONSES_PAGE_1 if self._list_calls == 1 else _FAKE_RESPONSES_PAGE_2
        return self._method("list", response)(**kwargs)

    def get(self, **kwargs):
        return self._method("get", {})(**kwargs)

    def delete(self, **kwargs):
        return self._method("delete", {})(**kwargs)


class _FakeForms:
    """A forms resource that offers read AND write operations."""

    def __init__(self, log):
        self._log = log
        self.last_get_kwargs = None
        self._responses = _FakeResponses(log)

    def _method(self, name, response):
        return _FakeMethod(self._log, "forms." + name, response)

    def get(self, **kwargs):
        self.last_get_kwargs = kwargs
        return self._method("get", _FAKE_FORM)(**kwargs)

    def responses(self):
        return self._responses

    def create(self, **kwargs):
        return self._method("create", {})(**kwargs)

    def batchUpdate(self, **kwargs):
        return self._method("batchUpdate", {})(**kwargs)

    def delete(self, **kwargs):
        return self._method("delete", {})(**kwargs)


class _FakeService:
    def __init__(self):
        self.calls = []
        self._forms = _FakeForms(self.calls)

    def forms(self):
        return self._forms


class TestReadOnlyBoundary(unittest.TestCase):
    def setUp(self):
        self.service = _FakeService()
        self.client = FormsReadOnly(self.service)

    def test_get_form_only_calls_forms_get(self):
        form = self.client.get_form("form-1")
        self.assertEqual(form["info"]["title"], "Feedback form")
        self.assertEqual(self.service.calls, ["forms.get"])
        self.assertEqual(
            self.service._forms.last_get_kwargs,
            {"formId": "form-1"},
        )

    def test_get_form_info_is_local_parsing(self):
        info = self.client.get_form_info("form-1")
        self.assertEqual(info, {
            "title": "Feedback form",
            "description": "Tell us what you think",
        })
        # Info extraction is local parsing: still exactly one API call.
        self.assertEqual(self.service.calls, ["forms.get"])

    def test_list_questions_is_local_parsing(self):
        questions = self.client.list_questions("form-1")
        self.assertEqual(questions, [
            ("Your name", "text"),
            ("Rating", "scale"),
            ("Favourite colour", "choice"),
            ("Visit date", "date"),
            ("Notes", "unknown"),
        ])
        self.assertEqual(self.service.calls, ["forms.get"])

    def test_list_responses_follows_pagination(self):
        responses = self.client.list_responses("form-1")
        self.assertEqual(
            [r["responseId"] for r in responses], ["r1", "r2", "r3"]
        )
        self.assertEqual(
            self.service.calls,
            ["forms.responses.list", "forms.responses.list"],
        )
        self.assertEqual(
            self.service._forms._responses.last_list_kwargs["formId"],
            "form-1",
        )

    def test_no_forbidden_operation_is_ever_called(self):
        # A full session: read a form, extract info and questions,
        # list all responses (two pages).
        self.client.get_form("form-1")
        self.client.get_form_info("form-1")
        self.client.list_questions("form-1")
        self.client.list_responses("form-1")
        forbidden_called = {
            call.rsplit(".", 1)[-1] for call in self.service.calls
        } & set(FORBIDDEN_OPS)
        self.assertEqual(forbidden_called, set())
        self.assertTrue(set(self.service.calls) <= {
            "forms.get", "forms.responses.list",
        })

    def test_call_rejects_write_operations(self):
        for operation in ("forms.create", "forms.batchUpdate",
                          "forms.delete", "forms.update",
                          "forms.responses.get",
                          "forms.responses.delete",
                          "forms.responses.submit"):
            with self.assertRaises(ReadOnlyViolationError, msg=operation):
                self.client._call(operation, formId="form-1")
        self.assertEqual(self.service.calls, [])

    def test_scopes_are_readonly(self):
        self.assertEqual(
            READONLY_SCOPE,
            "https://www.googleapis.com/auth/forms.body.readonly",
        )
        self.assertEqual(
            RESPONSES_READONLY_SCOPE,
            "https://www.googleapis.com/auth/forms.responses.readonly",
        )
        self.assertNotIn("full", READONLY_SCOPE)
        self.assertNotIn("modify", READONLY_SCOPE)
        self.assertNotIn("full", RESPONSES_READONLY_SCOPE)

    def test_empty_form_id_rejected(self):
        with self.assertRaises(ValueError):
            self.client.get_form("")
        with self.assertRaises(ValueError):
            self.client.get_form_info("")
        with self.assertRaises(ValueError):
            self.client.list_questions("")
        with self.assertRaises(ValueError):
            self.client.list_responses("")

    def test_invalid_page_size_rejected(self):
        with self.assertRaises(ValueError):
            self.client.list_responses("form-1", page_size=0)
        self.assertEqual(self.service.calls, [])


if __name__ == "__main__":
    unittest.main()
