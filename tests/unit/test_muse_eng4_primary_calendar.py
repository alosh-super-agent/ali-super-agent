"""Local-only proof of the narrow Muse Calendar read boundary."""

from datetime import datetime, timezone
from urllib.parse import parse_qs, urlsplit
from unittest.mock import Mock

import pytest

from app.services.calendar_readonly import read_primary_events

START = datetime(2026, 12, 18, tzinfo=timezone.utc)
END = datetime(2026, 12, 19, tzinfo=timezone.utc)


def read(fetch, **kwargs):
    return read_primary_events(fetch=fetch, start=START, end=END, **kwargs)


def test_missing_connection_provider_error_and_empty_are_distinct():
    assert read(None).status == "not_connected"
    assert read(Mock(side_effect=OSError("synthetic failure detail"))).status == "provider_error"
    empty = read(Mock(return_value={"items": []}))
    assert empty.status == "ok"
    assert empty.events == ()


def test_one_get_for_primary_with_only_requested_fields_and_date_window():
    fetch = Mock(return_value={"items": [
        {"id": "date", "summary": "Fixture day", "description": "Do not keep",
         "start": {"date": "2026-12-18"}, "end": {"date": "2026-12-19"}},
        {"id": "timed", "summary": "Fixture event", "attendees": [{"displayName": "Fixture"}],
         "start": {"dateTime": "2026-12-18T10:00:00+03:00"},
         "end": {"dateTime": "2026-12-18T11:00:00+03:00"}},
    ]})
    result = read(fetch, max_results=2)
    fetch.assert_called_once()
    req = fetch.call_args.args[0]
    url = urlsplit(req.full_url)
    query = parse_qs(url.query)
    assert req.get_method() == "GET"
    assert (url.scheme, url.netloc, url.path) == (
        "https", "www.googleapis.com", "/calendar/v3/calendars/primary/events",
    )
    assert not req.headers
    assert query["timeMin"] == [START.isoformat()]
    assert query["timeMax"] == [END.isoformat()]
    assert query["maxResults"] == ["2"]
    assert query["fields"] == ["items(id,summary,start,end),nextPageToken"]
    assert result.status == "ok"
    all_day, timed = result.events
    assert (all_day.all_day, all_day.start, all_day.end) == (True, "2026-12-18", "2026-12-19")
    assert (timed.all_day, timed.start, timed.end) == (
        False, "2026-12-18T10:00:00+03:00", "2026-12-18T11:00:00+03:00",
    )
    assert "Do not keep" not in repr(result)
    assert "attendees" not in repr(result)


@pytest.mark.parametrize("payload", [{"error": {}}, {"items": {}}, {"items": [{"id": "broken"}]}])
def test_invalid_response_is_not_misreported_as_empty(payload):
    result = read(Mock(return_value=payload))
    assert result.status == "provider_error"
    assert result.events == ()


def test_pagination_flag_does_not_perform_a_second_request():
    fetch = Mock(return_value={"items": [], "nextPageToken": "fixture-cursor"})
    result = read(fetch)
    fetch.assert_called_once()
    assert result.status == "ok" and result.has_more
    assert "fixture-cursor" not in repr(result)


@pytest.mark.parametrize("start,end", [(END, START), (START.replace(tzinfo=None), END)])
def test_invalid_window_never_calls_transport(start, end):
    fetch = Mock()
    with pytest.raises(ValueError, match="date window"):
        read_primary_events(fetch=fetch, start=start, end=end)
    fetch.assert_not_called()
