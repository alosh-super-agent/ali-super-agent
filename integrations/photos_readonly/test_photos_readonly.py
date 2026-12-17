"""Tests for the Google Photos read-only client.

No network, no credentials, no real Google account: every test uses a
fake service that records every (resource, operation) pair it is asked
to perform. The tests prove the read-only boundary in three ways:

1. Normal use only ever calls ``mediaItems.list``, ``mediaItems.search``,
   ``mediaItems.get`` and ``albums.list``.
2. The client refuses any other operation (``_call`` raises
   ``ReadOnlyViolationError``), even if the fake service offers it.
3. The recorded call log of a full session contains no forbidden
   operation — create, batchCreate, delete, share, join, etc. — at all.

Run: ``python3 -m unittest discover -s integrations/photos_readonly -v``
from the repository root.
"""

import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent.parent))

from integrations.photos_readonly import (
    FORBIDDEN_OPS,
    READONLY_SCOPE,
    PhotosReadOnly,
    ReadOnlyViolationError,
)

_FAKE_MEDIA_ITEMS = [
    {"id": "m1", "filename": "beach.jpg", "mimeType": "image/jpeg",
     "mediaMetadata": {"creationTime": "2026-12-01T10:00:00Z"}},
    {"id": "m2", "filename": "clip.mp4", "mimeType": "video/mp4",
     "mediaMetadata": {"creationTime": "2026-12-02T11:00:00Z"}},
]

_FAKE_ALBUMS = [
    {"id": "a1", "title": "Holiday", "productUrl": "https://photos.example/a1"},
    {"id": "a2", "title": "Family", "productUrl": "https://photos.example/a2"},
]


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


class _FakeMediaItems:
    """A mediaItems resource that offers read AND write operations."""

    def __init__(self, log):
        self._log = log
        self.last_list_kwargs = None
        self.last_search_body = None
        self.last_get_kwargs = None

    def _method(self, name, response):
        return _FakeMethod(self._log, "mediaItems." + name, response)

    def list(self, **kwargs):
        self.last_list_kwargs = kwargs
        return self._method(
            "list", {"mediaItems": _FAKE_MEDIA_ITEMS}
        )(**kwargs)

    def search(self, **kwargs):
        self.last_search_body = (kwargs or {}).get("body")
        return self._method(
            "search", {"mediaItems": _FAKE_MEDIA_ITEMS}
        )(**kwargs)

    def get(self, **kwargs):
        self.last_get_kwargs = kwargs
        return self._method("get", _FAKE_MEDIA_ITEMS[0])(**kwargs)

    def batchGet(self, **kwargs):
        return self._method("batchGet", {})(**kwargs)

    def batchCreate(self, **kwargs):
        return self._method("batchCreate", {})(**kwargs)

    def create(self, **kwargs):
        return self._method("create", {})(**kwargs)

    def delete(self, **kwargs):
        return self._method("delete", {})(**kwargs)


class _FakeAlbums:
    """An albums resource that offers read AND write operations."""

    def __init__(self, log):
        self._log = log
        self.last_list_kwargs = None

    def _method(self, name, response):
        return _FakeMethod(self._log, "albums." + name, response)

    def list(self, **kwargs):
        self.last_list_kwargs = kwargs
        return self._method("list", {"albums": _FAKE_ALBUMS})(**kwargs)

    def get(self, **kwargs):
        return self._method("get", _FAKE_ALBUMS[0])(**kwargs)

    def create(self, **kwargs):
        return self._method("create", {})(**kwargs)

    def share(self, **kwargs):
        return self._method("share", {})(**kwargs)

    def unshare(self, **kwargs):
        return self._method("unshare", {})(**kwargs)

    def addEnrichment(self, **kwargs):
        return self._method("addEnrichment", {})(**kwargs)


class _FakeSharedAlbums:
    """A sharedAlbums resource — entirely out of the read-only set."""

    def __init__(self, log):
        self._log = log

    def _method(self, name, response):
        return _FakeMethod(self._log, "sharedAlbums." + name, response)

    def list(self, **kwargs):
        return self._method("list", {"sharedAlbums": []})(**kwargs)

    def get(self, **kwargs):
        return self._method("get", {})(**kwargs)

    def join(self, **kwargs):
        return self._method("join", {})(**kwargs)

    def leave(self, **kwargs):
        return self._method("leave", {})(**kwargs)


class _FakeService:
    def __init__(self):
        self.calls = []
        self._media_items = _FakeMediaItems(self.calls)
        self._albums = _FakeAlbums(self.calls)

    def mediaItems(self):
        return self._media_items

    def albums(self):
        return self._albums

    def sharedAlbums(self):
        return _FakeSharedAlbums(self.calls)


class TestReadOnlyBoundary(unittest.TestCase):
    def setUp(self):
        self.service = _FakeService()
        self.client = PhotosReadOnly(self.service)

    def test_list_media_items_only_calls_media_items_list(self):
        items = self.client.list_media_items(page_size=5)
        self.assertEqual(len(items), 2)
        self.assertEqual(items[0]["id"], "m1")
        self.assertEqual(self.service.calls, ["mediaItems.list"])
        self.assertEqual(
            self.service._media_items.last_list_kwargs["pageSize"], 5
        )

    def test_search_media_items_only_calls_media_items_search(self):
        items = self.client.search_media_items(
            filters={"mediaTypeFilter": {"mediaTypes": ["PHOTO"]}}
        )
        self.assertEqual(len(items), 2)
        self.assertEqual(self.service.calls, ["mediaItems.search"])
        self.assertEqual(
            self.service._media_items.last_search_body["filters"],
            {"mediaTypeFilter": {"mediaTypes": ["PHOTO"]}},
        )

    def test_get_media_item_only_calls_media_items_get(self):
        item = self.client.get_media_item("m1")
        self.assertEqual(item["filename"], "beach.jpg")
        self.assertEqual(self.service.calls, ["mediaItems.get"])
        self.assertEqual(
            self.service._media_items.last_get_kwargs,
            {"mediaItemId": "m1"},
        )

    def test_list_albums_only_calls_albums_list(self):
        albums = self.client.list_albums(page_size=5)
        self.assertEqual(len(albums), 2)
        self.assertEqual(albums[0]["title"], "Holiday")
        self.assertEqual(self.service.calls, ["albums.list"])
        self.assertEqual(
            self.service._albums.last_list_kwargs["pageSize"], 5
        )

    def test_list_media_items_in_album_only_calls_media_items_search(self):
        items = self.client.list_media_items_in_album("a1")
        self.assertEqual(len(items), 2)
        self.assertEqual(self.service.calls, ["mediaItems.search"])
        self.assertEqual(
            self.service._media_items.last_search_body["albumId"], "a1"
        )

    def test_no_forbidden_operation_is_ever_called(self):
        # A full session: list items, search by filter, read one item,
        # list albums, list one album's items.
        self.client.list_media_items()
        self.client.search_media_items(
            filters={"mediaTypeFilter": {"mediaTypes": ["VIDEO"]}}
        )
        self.client.get_media_item("m1")
        self.client.list_albums()
        self.client.list_media_items_in_album("a1")
        forbidden_called = {
            call.split(".", 1)[1] for call in self.service.calls
        } & set(FORBIDDEN_OPS)
        self.assertEqual(forbidden_called, set())
        self.assertTrue(set(self.service.calls) <= {
            "mediaItems.list", "mediaItems.search", "mediaItems.get",
            "albums.list",
        })

    def test_call_rejects_write_operations(self):
        for resource, op in (("mediaItems", "create"),
                             ("mediaItems", "batchCreate"),
                             ("mediaItems", "batchGet"),
                             ("mediaItems", "delete"),
                             ("albums", "create"),
                             ("albums", "get"),
                             ("albums", "share"),
                             ("albums", "unshare"),
                             ("albums", "addEnrichment"),
                             ("sharedAlbums", "list"),
                             ("sharedAlbums", "get"),
                             ("sharedAlbums", "join"),
                             ("sharedAlbums", "leave")):
            with self.assertRaises(ReadOnlyViolationError, msg="%s.%s" % (resource, op)):
                self.client._call(resource, op, mediaItemId="m1")
        self.assertEqual(self.service.calls, [])

    def test_scope_is_readonly(self):
        self.assertEqual(
            READONLY_SCOPE,
            "https://www.googleapis.com/auth/photoslibrary.readonly",
        )
        self.assertNotIn("full", READONLY_SCOPE)
        self.assertNotIn("modify", READONLY_SCOPE)

    def test_empty_media_item_and_album_ids_rejected(self):
        with self.assertRaises(ValueError):
            self.client.get_media_item("")
        with self.assertRaises(ValueError):
            self.client.list_media_items_in_album("")
        self.assertEqual(self.service.calls, [])

    def test_invalid_page_size_rejected(self):
        with self.assertRaises(ValueError):
            self.client.list_media_items(page_size=0)
        with self.assertRaises(ValueError):
            self.client.search_media_items(page_size=0)
        with self.assertRaises(ValueError):
            self.client.list_albums(page_size=0)
        with self.assertRaises(ValueError):
            self.client.list_media_items_in_album("a1", page_size=0)
        self.assertEqual(self.service.calls, [])


if __name__ == "__main__":
    unittest.main()
