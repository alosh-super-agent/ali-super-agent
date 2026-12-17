"""Tests for the Google Cloud Storage read-only client.

No network, no credentials, no real Google account: every test uses a
fake service that records every (resource, operation) pair it is asked
to perform. The tests prove the read-only boundary in three ways:

1. Normal use only ever calls ``buckets.list``, ``buckets.get``,
   ``objects.list`` and ``objects.get``.
2. The client refuses any other operation (``_call`` raises
   ``ReadOnlyViolationError``), even if the fake service offers it.
3. The recorded call log of a full session contains no forbidden
   operation — insert, update, delete, patch, rewrite, compose, copy,
   etc. — at all.

Run: ``python3 -m unittest discover -s integrations/storage_readonly -v``
from the repository root (here: the snapshot directory).
"""

import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent.parent))

from integrations.storage_readonly import (
    FORBIDDEN_OPS,
    READONLY_SCOPE,
    ReadOnlyViolationError,
    StorageReadOnly,
)

_FAKE_BUCKETS = {
    "items": [
        {"id": "b1", "name": "photos", "location": "EU"},
        {"id": "b2", "name": "backups", "location": "US"},
    ]
}

_FAKE_BUCKET = {
    "id": "b1",
    "name": "photos",
    "location": "EU",
    "storageClass": "STANDARD",
}

_FAKE_OBJECTS = {
    "items": [
        {"id": "o1", "name": "img/001.jpg", "size": "1024",
         "contentType": "image/jpeg"},
        {"id": "o2", "name": "img/002.jpg", "size": "2048",
         "contentType": "image/jpeg"},
    ]
}

_FAKE_OBJECT = {
    "id": "o1",
    "name": "img/001.jpg",
    "size": "1024",
    "contentType": "image/jpeg",
    "bucket": "photos",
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


class _FakeBuckets:
    """A buckets resource that offers read AND write operations."""

    def __init__(self, log):
        self._log = log
        self.last_list_kwargs = None
        self.last_get_kwargs = None

    def _method(self, name, response):
        return _FakeMethod(self._log, "buckets." + name, response)

    def list(self, **kwargs):
        self.last_list_kwargs = kwargs
        return self._method("list", _FAKE_BUCKETS)(**kwargs)

    def get(self, **kwargs):
        self.last_get_kwargs = kwargs
        return self._method("get", _FAKE_BUCKET)(**kwargs)

    def insert(self, **kwargs):
        return self._method("insert", {})(**kwargs)

    def update(self, **kwargs):
        return self._method("update", {})(**kwargs)

    def patch(self, **kwargs):
        return self._method("patch", {})(**kwargs)

    def delete(self, **kwargs):
        return self._method("delete", {})(**kwargs)

    def lockRetentionPolicy(self, **kwargs):
        return self._method("lockRetentionPolicy", {})(**kwargs)


class _FakeObjects:
    """An objects resource that offers read AND write operations."""

    def __init__(self, log):
        self._log = log
        self.last_list_kwargs = None
        self.last_get_kwargs = None

    def _method(self, name, response):
        return _FakeMethod(self._log, "objects." + name, response)

    def list(self, **kwargs):
        self.last_list_kwargs = kwargs
        return self._method("list", _FAKE_OBJECTS)(**kwargs)

    def get(self, **kwargs):
        self.last_get_kwargs = kwargs
        return self._method("get", _FAKE_OBJECT)(**kwargs)

    def insert(self, **kwargs):
        return self._method("insert", {})(**kwargs)

    def update(self, **kwargs):
        return self._method("update", {})(**kwargs)

    def patch(self, **kwargs):
        return self._method("patch", {})(**kwargs)

    def delete(self, **kwargs):
        return self._method("delete", {})(**kwargs)

    def copy(self, **kwargs):
        return self._method("copy", {})(**kwargs)

    def rewrite(self, **kwargs):
        return self._method("rewrite", {})(**kwargs)

    def compose(self, **kwargs):
        return self._method("compose", {})(**kwargs)

    def move(self, **kwargs):
        return self._method("move", {})(**kwargs)


class _FakeBucketAccessControls:
    """A bucketAccessControls resource — entirely out of the read-only set."""

    def __init__(self, log):
        self._log = log

    def _method(self, name, response):
        return _FakeMethod(
            self._log, "bucketAccessControls." + name, response
        )

    def list(self, **kwargs):
        return self._method("list", {"items": []})(**kwargs)

    def get(self, **kwargs):
        return self._method("get", {})(**kwargs)

    def insert(self, **kwargs):
        return self._method("insert", {})(**kwargs)

    def delete(self, **kwargs):
        return self._method("delete", {})(**kwargs)

    def update(self, **kwargs):
        return self._method("update", {})(**kwargs)


class _FakeNotifications:
    """A notifications resource — entirely out of the read-only set."""

    def __init__(self, log):
        self._log = log

    def _method(self, name, response):
        return _FakeMethod(self._log, "notifications." + name, response)

    def list(self, **kwargs):
        return self._method("list", {"items": []})(**kwargs)

    def insert(self, **kwargs):
        return self._method("insert", {})(**kwargs)

    def delete(self, **kwargs):
        return self._method("delete", {})(**kwargs)


class _FakeService:
    def __init__(self):
        self.calls = []
        self._buckets = _FakeBuckets(self.calls)
        self._objects = _FakeObjects(self.calls)

    def buckets(self):
        return self._buckets

    def objects(self):
        return self._objects

    def bucketAccessControls(self):
        return _FakeBucketAccessControls(self.calls)

    def objectAccessControls(self):
        return _FakeBucketAccessControls(self.calls)

    def notifications(self):
        return _FakeNotifications(self.calls)


class TestReadOnlyBoundary(unittest.TestCase):
    def setUp(self):
        self.service = _FakeService()
        self.client = StorageReadOnly(self.service)

    def test_list_buckets_only_calls_buckets_list(self):
        buckets = self.client.list_buckets("project-1")
        self.assertEqual(len(buckets), 2)
        self.assertEqual(buckets[0]["name"], "photos")
        self.assertEqual(self.service.calls, ["buckets.list"])
        self.assertEqual(
            self.service._buckets.last_list_kwargs,
            {"project": "project-1", "maxResults": 100},
        )

    def test_get_bucket_only_calls_buckets_get(self):
        bucket = self.client.get_bucket("photos")
        self.assertEqual(bucket["location"], "EU")
        self.assertEqual(self.service.calls, ["buckets.get"])
        self.assertEqual(
            self.service._buckets.last_get_kwargs, {"bucket": "photos"}
        )

    def test_list_objects_only_calls_objects_list(self):
        objects = self.client.list_objects("photos")
        self.assertEqual(len(objects), 2)
        self.assertEqual(objects[0]["name"], "img/001.jpg")
        self.assertEqual(self.service.calls, ["objects.list"])
        self.assertEqual(
            self.service._objects.last_list_kwargs,
            {"bucket": "photos", "maxResults": 100},
        )

    def test_list_objects_with_prefix_and_delimiter(self):
        objects = self.client.list_objects(
            "photos", prefix="img/", delimiter="/"
        )
        self.assertEqual(len(objects), 2)
        self.assertEqual(self.service.calls, ["objects.list"])
        self.assertEqual(
            self.service._objects.last_list_kwargs,
            {"bucket": "photos", "maxResults": 100,
             "prefix": "img/", "delimiter": "/"},
        )

    def test_get_object_only_calls_objects_get(self):
        obj = self.client.get_object("photos", "img/001.jpg")
        self.assertEqual(obj["size"], "1024")
        self.assertEqual(self.service.calls, ["objects.get"])
        self.assertEqual(
            self.service._objects.last_get_kwargs,
            {"bucket": "photos", "object": "img/001.jpg"},
        )

    def test_no_forbidden_operation_is_ever_called(self):
        # A full session: list buckets, read a bucket, list objects
        # with a prefix, read one object's metadata.
        self.client.list_buckets("project-1")
        self.client.get_bucket("photos")
        self.client.list_objects("photos", prefix="img/")
        self.client.get_object("photos", "img/001.jpg")
        forbidden_called = {
            call.split(".", 1)[1] for call in self.service.calls
        } & set(FORBIDDEN_OPS)
        self.assertEqual(forbidden_called, set())
        self.assertTrue(set(self.service.calls) <= {
            "buckets.list", "buckets.get",
            "objects.list", "objects.get",
        })

    def test_call_rejects_write_operations(self):
        for resource, op in (("buckets", "insert"),
                             ("buckets", "update"),
                             ("buckets", "patch"),
                             ("buckets", "delete"),
                             ("buckets", "lockRetentionPolicy"),
                             ("objects", "insert"),
                             ("objects", "update"),
                             ("objects", "patch"),
                             ("objects", "delete"),
                             ("objects", "copy"),
                             ("objects", "rewrite"),
                             ("objects", "compose"),
                             ("objects", "move"),
                             ("bucketAccessControls", "list"),
                             ("bucketAccessControls", "insert"),
                             ("bucketAccessControls", "delete"),
                             ("objectAccessControls", "update"),
                             ("notifications", "list"),
                             ("notifications", "insert"),
                             ("notifications", "delete")):
            with self.assertRaises(ReadOnlyViolationError,
                                  msg="%s.%s" % (resource, op)):
                self.client._call(resource, op, bucket="photos")
        self.assertEqual(self.service.calls, [])

    def test_scope_is_readonly(self):
        self.assertEqual(
            READONLY_SCOPE,
            "https://www.googleapis.com/auth/devstorage.read_only",
        )
        self.assertNotIn("full", READONLY_SCOPE)
        self.assertNotIn("modify", READONLY_SCOPE)

    def test_empty_project_bucket_and_object_rejected(self):
        with self.assertRaises(ValueError):
            self.client.list_buckets("")
        with self.assertRaises(ValueError):
            self.client.get_bucket("")
        with self.assertRaises(ValueError):
            self.client.list_objects("")
        with self.assertRaises(ValueError):
            self.client.get_object("", "img/001.jpg")
        with self.assertRaises(ValueError):
            self.client.get_object("photos", "")
        self.assertEqual(self.service.calls, [])

    def test_invalid_page_size_rejected(self):
        with self.assertRaises(ValueError):
            self.client.list_buckets("project-1", page_size=0)
        with self.assertRaises(ValueError):
            self.client.list_objects("photos", page_size=0)
        self.assertEqual(self.service.calls, [])


if __name__ == "__main__":
    unittest.main()
