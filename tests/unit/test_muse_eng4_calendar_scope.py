"""Scope and account checks for an adapter with only synthetic fixtures."""

from datetime import datetime, timezone
from unittest.mock import Mock

import pytest

from app.services.muse_calendar_fixture import CalendarFixtureAdapter, FixtureGrant, OWNED_EVENTS_READONLY


START = datetime(2026, 12, 18, tzinfo=timezone.utc)
END = datetime(2026, 12, 19, tzinfo=timezone.utc)


def invoke(adapter, grant, *, tenant="fixture-tenant", account="fixture-account"):
    return adapter.upcoming(tenant=tenant, account=account, grant=grant, start=START, end=END)


def test_exact_read_scope_and_bound_fixture_account_get_one_read():
    responder = Mock(return_value={"items": [{"id": "fixture-one", "summary": "موعد تجريبي",
        "start": {"dateTime": "2026-12-18T09:00:00+03:00"},
        "end": {"dateTime": "2026-12-18T09:30:00+03:00"}}]})
    result = invoke(CalendarFixtureAdapter(responder), FixtureGrant("fixture-tenant", "fixture-account", {OWNED_EVENTS_READONLY}))
    assert result.status == "ok" and result.events[0].summary == "موعد تجريبي"
    req = responder.call_args.args[0]
    assert req.get_method() == "GET" and "/calendars/primary/events?" in req.full_url
    assert responder.call_count == 1
    assert not req.headers


@pytest.mark.parametrize("scopes", [set(), {"https://www.googleapis.com/auth/calendar.readonly"},
                                   {OWNED_EVENTS_READONLY, "https://www.googleapis.com/auth/calendar"}])
def test_only_exact_narrow_scope_can_reach_adapter(scopes):
    responder = Mock()
    grant = FixtureGrant("fixture-tenant", "fixture-account", scopes)
    assert invoke(CalendarFixtureAdapter(responder), grant).status == "scope_denied"
    responder.assert_not_called()


@pytest.mark.parametrize("tenant,account", [("other-tenant", "fixture-account"), ("fixture-tenant", "other-account")])
def test_wrong_binding_never_calls_fixture(tenant, account):
    responder = Mock()
    grant = FixtureGrant("fixture-tenant", "fixture-account", {OWNED_EVENTS_READONLY})
    assert invoke(CalendarFixtureAdapter(responder), grant, tenant=tenant, account=account).status == "scope_denied"
    responder.assert_not_called()


def test_absent_fixture_grant_is_not_an_empty_read():
    responder = Mock()
    assert invoke(CalendarFixtureAdapter(responder), None).status == "not_connected"
    responder.assert_not_called()


def test_provider_fixture_failure_keeps_a_separate_state():
    grant = FixtureGrant("fixture-tenant", "fixture-account", {OWNED_EVENTS_READONLY})
    assert invoke(CalendarFixtureAdapter(Mock(side_effect=OSError("synthetic"))), grant).status == "provider_error"
    assert invoke(CalendarFixtureAdapter(Mock(return_value={"items": []})), grant).status == "ok"
