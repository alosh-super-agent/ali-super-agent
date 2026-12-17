"""Fixture-only adapter for a primary-calendar owned-events read.

This module is not an OAuth client or a grant issuer. No application route
loads it. A real adapter would have to verify the selected authenticated
account and the actual granted scope before using this boundary.
"""

from collections.abc import Callable, Set
from dataclasses import dataclass
from datetime import datetime
from typing import Any
from urllib.request import Request

from app.services.calendar_readonly import PrimaryCalendarResult, read_primary_events

OWNED_EVENTS_READONLY = "https://www.googleapis.com/auth/calendar.events.owned.readonly"
_REQUIRED_SCOPE = frozenset({OWNED_EVENTS_READONLY})


@dataclass(frozen=True)
class FixtureGrant:
    tenant: str
    account: str
    scopes: Set[str]

    def __post_init__(self):
        object.__setattr__(self, "scopes", frozenset(self.scopes))


class CalendarFixtureAdapter:
    def __init__(self, responder: Callable[[Request], Any]) -> None:
        self._responder = responder

    def upcoming(
        self, *, tenant: str, account: str, grant: FixtureGrant | None,
        start: datetime, end: datetime, max_results: int = 10,
    ) -> PrimaryCalendarResult:
        if grant is None:
            return PrimaryCalendarResult("not_connected")
        if (
            not tenant or not account or grant.tenant != tenant or grant.account != account
            or grant.scopes != _REQUIRED_SCOPE
        ):
            return PrimaryCalendarResult("scope_denied")
        return read_primary_events(fetch=self._responder, start=start, end=end, max_results=max_results)
