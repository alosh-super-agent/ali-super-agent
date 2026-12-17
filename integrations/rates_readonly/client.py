"""Exchange rates read-only client (Frankfurter API).

Only three Frankfurter API endpoints are ever used, all plain HTTP GET:
- ``/latest`` — latest exchange rates for a base currency
- ``/YYYY-MM-DD`` — historical exchange rates for one date
- ``/currencies`` — the list of supported currency codes

The client never writes anything anywhere — the Frankfurter API is
read-only by nature (it publishes European Central Bank reference
rates), and this module additionally enforces the boundary in one
place: ``_call`` rejects any method other than GET and any endpoint
outside the allowed set, before any HTTP is sent.

No API key is needed at all: Frankfurter is free and keyless. There
are no credentials of any kind in this module — nothing to store, log
or leak.

Currency conversion (``convert``) is pure local math: one
``/latest`` call, then ``amount * rate``. Converting a currency to
itself returns the amount unchanged without any request.

The transport is a plain ``urllib`` GET by default; tests (and callers
that need a different transport) inject a fake transport that records
every request.

No network is used by the tests: they use a fake transport only.
"""

from __future__ import annotations

import json
import re
import urllib.error
import urllib.parse
import urllib.request

BASE_URL = "https://api.frankfurter.app"

LATEST_PATH = "/latest"
CURRENCIES_PATH = "/currencies"

# The only fixed endpoints this module is allowed to call. Historical
# rates use a date path (``/YYYY-MM-DD``) — see ``_HISTORICAL_RE``.
_ALLOWED_ENDPOINTS = frozenset({
    LATEST_PATH,
    CURRENCIES_PATH,
})

# Historical rates live under a date path: /2023-01-01 etc.
_HISTORICAL_RE = re.compile(r"^/\d{4}-\d{2}-\d{2}$")

# Methods that must never be used. The client only ever sends GET.
FORBIDDEN_METHODS = frozenset({
    "POST", "PUT", "PATCH", "DELETE", "HEAD", "OPTIONS",
})

# Frankfurter has no write endpoints at all, but the names below are
# listed explicitly so a review can see the boundary, and so tests can
# assert the client never reaches them.
FORBIDDEN_ENDPOINTS = frozenset({
    "/convert",
    "/rates",
    "/exchange",
    "/submit",
    "/admin",
})

# A currency code is three ASCII letters, e.g. "USD", "EUR", "SYP".
_CURRENCY_RE = re.compile(r"^[A-Za-z]{3}$")

# A date must be YYYY-MM-DD.
_DATE_RE = re.compile(r"^\d{4}-\d{2}-\d{2}$")

USER_AGENT = "ali-super-agent-rates/1.0 (read-only client)"


class ReadOnlyViolationError(RuntimeError):
    """Raised when code tries to use an endpoint or method outside the read-only set."""


class RatesApiError(RuntimeError):
    """Raised when Frankfurter answers with an error or an unreadable response."""


def _default_transport(method, url, headers, body):
    """Send one HTTP request with urllib and return (status, body_bytes).

    Refuses any method other than GET before anything is sent, so even
    a caller that bypasses ``_call`` cannot write through the default
    transport.
    """
    if method != "GET":
        raise ReadOnlyViolationError(
            "method %r is not allowed: this transport only sends GET"
            % (method,)
        )
    request = urllib.request.Request(
        url, data=body, headers=headers, method=method
    )
    try:
        with urllib.request.urlopen(request, timeout=30) as response:
            return response.status, response.read()
    except urllib.error.HTTPError as exc:
        return exc.code, exc.read()


class RatesReadOnly:
    """Read-only view over Frankfurter exchange rates.

    No key, no account, no credentials of any kind. Pass ``transport``
    only to replace the HTTP layer (tests inject a fake that records
    requests); otherwise the client sends ``urllib`` GET requests to
    the Frankfurter API.
    """

    def __init__(self, transport=None):
        self._transport = transport or _default_transport

    def _call(self, endpoint, params, method="GET"):
        """Validate and send one request to an allowed endpoint.

        The gate: the method must be GET and the endpoint must be in
        the allowed set (``/latest``, ``/currencies`` or a
        ``/YYYY-MM-DD`` date path) — otherwise nothing is sent.
        Returns the parsed JSON response dict.
        """
        if method != "GET":
            raise ReadOnlyViolationError(
                "method %r is not allowed: this client only sends GET"
                % (method,)
            )
        if endpoint not in _ALLOWED_ENDPOINTS and not _HISTORICAL_RE.match(endpoint):
            raise ReadOnlyViolationError(
                "endpoint %r is not allowed: this client is read-only "
                "and only calls /latest, /currencies and /YYYY-MM-DD"
                % (endpoint,)
            )
        query = dict(params or {})
        url = BASE_URL + endpoint
        if query:
            url += "?" + urllib.parse.urlencode(query)
        status, raw = self._transport(
            "GET", url, {"User-Agent": USER_AGENT}, None
        )
        if status != 200:
            raise RatesApiError(
                "Frankfurter request failed with HTTP %s: %s"
                % (status, raw.decode("utf-8", "replace")[:500])
            )
        try:
            return json.loads(raw.decode("utf-8"))
        except ValueError as exc:
            raise RatesApiError("Frankfurter returned unreadable JSON") from exc

    def _check_currency(self, code):
        if not isinstance(code, str) or not _CURRENCY_RE.match(code):
            raise ValueError(
                "currency code must be three letters, got %r" % (code,)
            )
        return code.upper()

    def _check_symbols(self, symbols):
        if symbols is None:
            return None
        if isinstance(symbols, str):
            symbols = [symbols]
        return ",".join(self._check_currency(code) for code in symbols)

    def _check_date(self, date):
        if not isinstance(date, str) or not _DATE_RE.match(date):
            raise ValueError(
                "date must be YYYY-MM-DD, got %r" % (date,)
            )
        year, month, day = (int(part) for part in date.split("-"))
        if not 1999 <= year <= 2100 or not 1 <= month <= 12 or not 1 <= day <= 31:
            raise ValueError("date out of range: %r" % (date,))
        return date

    def get_latest(self, base="EUR", symbols=None):
        """Return the latest exchange rates for a base currency.

        ``base`` is a three-letter currency code (default ``"EUR"``,
        Frankfurter's default). ``symbols`` is a list of three-letter
        codes to limit the result, or ``None`` for all currencies.
        Returns the Frankfurter response dict (``amount``, ``base``,
        ``date``, ``rates``).
        """
        params = {"from": self._check_currency(base)}
        to = self._check_symbols(symbols)
        if to is not None:
            params["to"] = to
        return self._call(LATEST_PATH, params)

    def get_historical(self, date, base="EUR", symbols=None):
        """Return the exchange rates for one past date.

        ``date`` is ``YYYY-MM-DD``. Same ``base``/``symbols`` handling
        as ``get_latest``. Returns the Frankfurter response dict.
        """
        params = {"from": self._check_currency(base)}
        to = self._check_symbols(symbols)
        if to is not None:
            params["to"] = to
        return self._call("/" + self._check_date(date), params)

    def list_currencies(self):
        """Return the supported currencies as a {code: name} dict.

        One ``/currencies`` GET call, no parameters.
        """
        return self._call(CURRENCIES_PATH, {})

    def convert(self, amount, from_currency, to_currency):
        """Convert an amount from one currency to another.

        One ``/latest`` call (base = ``from_currency``), then local
        math: ``amount * rate``. Converting a currency to itself
        returns the amount unchanged without any request. Returns a
        dict with ``amount``, ``from``, ``to``, ``rate`` and
        ``converted``.
        """
        if not isinstance(amount, (int, float)) or isinstance(amount, bool):
            raise ValueError("amount must be a number, got %r" % (amount,))
        from_code = self._check_currency(from_currency)
        to_code = self._check_currency(to_currency)
        if from_code == to_code:
            return {
                "amount": amount,
                "from": from_code,
                "to": to_code,
                "rate": 1.0,
                "converted": amount,
            }
        payload = self.get_latest(base=from_code, symbols=[to_code])
        rates = payload.get("rates") or {}
        if to_code not in rates:
            raise RatesApiError(
                "Frankfurter returned no rate for %s -> %s"
                % (from_code, to_code)
            )
        rate = rates[to_code]
        return {
            "amount": amount,
            "from": from_code,
            "to": to_code,
            "rate": rate,
            "converted": amount * rate,
        }


def extract_rates(payload):
    """Extract the {currency: rate} dict from a rates response.

    Pure local parsing of the response dict — no I/O. Missing rates
    become an empty dict.
    """
    return dict((payload or {}).get("rates") or {})


def build_client(transport=None):
    """Build a RatesReadOnly client.

    Frankfurter needs no key and no account — there is nothing to
    configure. Pass ``transport`` only to replace the HTTP layer
    (tests inject a fake); otherwise the client uses ``urllib`` GET.
    """
    return RatesReadOnly(transport=transport)


# Alias matching the other integrations' naming.
build_service = build_client
