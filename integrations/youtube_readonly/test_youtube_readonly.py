"""Tests for the YouTube Data API read-only client.

No network, no credentials, no real Google account: every test uses a
fake service that records every (resource, operation) pair it is asked
to perform. The tests prove the read-only boundary in three ways:

1. Normal use only ever calls ``list`` on videos, channels, playlists,
   playlistItems and search.
2. The client refuses any other operation (``_call`` raises
   ``ReadOnlyViolationError``), even if the fake service offers it.
3. The recorded call log of a full session contains no forbidden
   operation — insert, update, delete, rate, etc. — at all.

Run: ``python3 -m unittest discover -s integrations/youtube_readonly -v``
from the repository root.
"""

import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent.parent))

from integrations.youtube_readonly import (
    FORBIDDEN_OPS,
    READONLY_SCOPE,
    ReadOnlyViolationError,
    YouTubeReadOnly,
    extract_titles,
)

_FAKE_VIDEO = {
    "id": "vid-1",
    "snippet": {"title": "Test video", "channelId": "ch-1"},
    "contentDetails": {"duration": "PT1M30S"},
    "statistics": {"viewCount": "123"},
}

_FAKE_CHANNEL = {
    "id": "ch-1",
    "snippet": {"title": "Test channel"},
    "statistics": {"subscriberCount": "456"},
}

_FAKE_PLAYLIST = {
    "id": "pl-1",
    "snippet": {"title": "Test playlist", "channelId": "ch-1"},
}

_FAKE_PLAYLIST_ITEM = {
    "id": "pli-1",
    "snippet": {"title": "Playlist video", "playlistId": "pl-1"},
}

_FAKE_SEARCH = {
    "items": [
        {"id": {"videoId": "vid-1"},
         "snippet": {"title": "First hit"}},
        {"id": {"videoId": "vid-2"},
         "snippet": {"title": "Second hit"}},
    ]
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


class _FakeResource:
    """A resource offering read AND write operations."""

    def __init__(self, log, name, list_response):
        self._log = log
        self._name = name
        self._list_response = list_response
        self.last_list_kwargs = None

    def _method(self, op, response):
        return _FakeMethod(self._log, self._name + "." + op, response)

    def list(self, **kwargs):
        self.last_list_kwargs = kwargs
        return self._method("list", self._list_response)(**kwargs)

    def insert(self, **kwargs):
        return self._method("insert", {})(**kwargs)

    def update(self, **kwargs):
        return self._method("update", {})(**kwargs)

    def delete(self, **kwargs):
        return self._method("delete", {})(**kwargs)

    def rate(self, **kwargs):
        return self._method("rate", {})(**kwargs)


class _FakeCommentThreads:
    """A commentThreads resource — entirely out of the read-only set."""

    def __init__(self, log):
        self._log = log

    def _method(self, name, response):
        return _FakeMethod(self._log, "commentThreads." + name, response)

    def list(self, **kwargs):
        return self._method("list", {"items": []})(**kwargs)

    def insert(self, **kwargs):
        return self._method("insert", {})(**kwargs)


class _FakeService:
    def __init__(self):
        self.calls = []
        self._videos = _FakeResource(
            self.calls, "videos", {"items": [_FAKE_VIDEO]})
        self._channels = _FakeResource(
            self.calls, "channels", {"items": [_FAKE_CHANNEL]})
        self._playlists = _FakeResource(
            self.calls, "playlists", {"items": [_FAKE_PLAYLIST]})
        self._playlist_items = _FakeResource(
            self.calls, "playlistItems", {"items": [_FAKE_PLAYLIST_ITEM]})
        self._search = _FakeResource(
            self.calls, "search", _FAKE_SEARCH)

    def videos(self):
        return self._videos

    def channels(self):
        return self._channels

    def playlists(self):
        return self._playlists

    def playlistItems(self):
        return self._playlist_items

    def search(self):
        return self._search

    def commentThreads(self):
        return _FakeCommentThreads(self.calls)


class TestReadOnlyBoundary(unittest.TestCase):
    def setUp(self):
        self.service = _FakeService()
        self.client = YouTubeReadOnly(self.service)

    def test_get_video_only_calls_videos_list(self):
        result = self.client.get_video("vid-1")
        self.assertEqual(result["items"][0]["id"], "vid-1")
        self.assertEqual(self.service.calls, ["videos.list"])
        self.assertEqual(
            self.service._videos.last_list_kwargs,
            {"part": "snippet,contentDetails,statistics", "id": "vid-1"},
        )

    def test_list_videos_only_calls_videos_list(self):
        videos = self.client.list_videos(["vid-1", "vid-2"])
        self.assertEqual(len(videos), 1)
        self.assertEqual(self.service.calls, ["videos.list"])
        self.assertEqual(
            self.service._videos.last_list_kwargs["id"], "vid-1,vid-2"
        )

    def test_get_channel_only_calls_channels_list(self):
        result = self.client.get_channel(channel_id="ch-1")
        self.assertEqual(result["items"][0]["id"], "ch-1")
        self.assertEqual(self.service.calls, ["channels.list"])

    def test_get_channel_by_username_only_calls_channels_list(self):
        self.client.get_channel(for_username="testuser")
        self.assertEqual(self.service.calls, ["channels.list"])
        self.assertEqual(
            self.service._channels.last_list_kwargs["forUsername"],
            "testuser",
        )

    def test_list_channel_playlists_only_calls_playlists_list(self):
        playlists = self.client.list_channel_playlists("ch-1", page_size=5)
        self.assertEqual(len(playlists), 1)
        self.assertEqual(self.service.calls, ["playlists.list"])
        self.assertEqual(
            self.service._playlists.last_list_kwargs["channelId"], "ch-1"
        )

    def test_list_playlist_items_only_calls_playlist_items_list(self):
        items = self.client.list_playlist_items("pl-1", page_size=5)
        self.assertEqual(len(items), 1)
        self.assertEqual(self.service.calls, ["playlistItems.list"])
        self.assertEqual(
            self.service._playlist_items.last_list_kwargs["playlistId"],
            "pl-1",
        )

    def test_search_only_calls_search_list(self):
        result = self.client.search("cats", max_results=5)
        self.assertEqual(len(result["items"]), 2)
        self.assertEqual(self.service.calls, ["search.list"])
        self.assertEqual(
            self.service._search.last_list_kwargs["q"], "cats"
        )

    def test_search_video_titles_extracts_titles_locally(self):
        titles = self.client.search_video_titles("cats")
        self.assertEqual(titles, ["First hit", "Second hit"])
        # Title extraction is local parsing: still exactly one API call.
        self.assertEqual(self.service.calls, ["search.list"])

    def test_extract_titles_skips_items_without_title(self):
        self.assertEqual(
            extract_titles({"items": [
                {"snippet": {"title": "A"}},
                {"snippet": {}},
                {},
                {"snippet": {"title": "B"}},
            ]}),
            ["A", "B"],
        )
        self.assertEqual(extract_titles({}), [])
        self.assertEqual(extract_titles(None), [])

    def test_no_forbidden_operation_is_ever_called(self):
        # A full session: read a video, list videos, read a channel,
        # list its playlists, list a playlist's items, search, extract titles.
        self.client.get_video("vid-1")
        self.client.list_videos(["vid-1", "vid-2"])
        self.client.get_channel(channel_id="ch-1")
        self.client.get_channel(for_username="testuser")
        self.client.list_channel_playlists("ch-1")
        self.client.list_playlist_items("pl-1")
        self.client.search("cats")
        self.client.search_video_titles("cats")
        forbidden_called = {
            call.split(".", 1)[1] for call in self.service.calls
        } & set(FORBIDDEN_OPS)
        self.assertEqual(forbidden_called, set())
        self.assertTrue(set(self.service.calls) <= {
            "videos.list", "channels.list", "playlists.list",
            "playlistItems.list", "search.list",
        })

    def test_call_rejects_write_operations(self):
        for resource, op in (("videos", "insert"),
                             ("videos", "update"),
                             ("videos", "delete"),
                             ("videos", "rate"),
                             ("channels", "insert"),
                             ("channels", "update"),
                             ("channels", "delete"),
                             ("playlists", "insert"),
                             ("playlists", "update"),
                             ("playlists", "delete"),
                             ("playlistItems", "insert"),
                             ("playlistItems", "update"),
                             ("playlistItems", "delete"),
                             ("search", "insert"),
                             ("commentThreads", "list"),
                             ("commentThreads", "insert")):
            with self.assertRaises(ReadOnlyViolationError, msg="%s.%s" % (resource, op)):
                self.client._call(resource, op, part="snippet")
        self.assertEqual(self.service.calls, [])

    def test_scope_is_readonly(self):
        self.assertEqual(
            READONLY_SCOPE, "https://www.googleapis.com/auth/youtube.readonly"
        )
        self.assertNotIn("full", READONLY_SCOPE)
        self.assertNotIn("modify", READONLY_SCOPE)
        self.assertNotIn("upload", READONLY_SCOPE)

    def test_invalid_arguments_rejected(self):
        with self.assertRaises(ValueError):
            self.client.get_video("")
        with self.assertRaises(ValueError):
            self.client.list_videos([])
        with self.assertRaises(ValueError):
            self.client.list_videos(["v%d" % i for i in range(51)])
        with self.assertRaises(ValueError):
            self.client.get_channel()
        with self.assertRaises(ValueError):
            self.client.get_channel(channel_id="ch-1", for_username="u")
        with self.assertRaises(ValueError):
            self.client.list_channel_playlists("")
        with self.assertRaises(ValueError):
            self.client.list_channel_playlists("ch-1", page_size=0)
        with self.assertRaises(ValueError):
            self.client.list_playlist_items("")
        with self.assertRaises(ValueError):
            self.client.list_playlist_items("pl-1", page_size=0)
        with self.assertRaises(ValueError):
            self.client.search("")
        with self.assertRaises(ValueError):
            self.client.search("cats", max_results=0)
        with self.assertRaises(ValueError):
            self.client.search_video_titles("")
        self.assertEqual(self.service.calls, [])


if __name__ == "__main__":
    unittest.main()
