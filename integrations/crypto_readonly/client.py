"""CoinGecko read-only client.

Only four CoinGecko public API v3 endpoints are ever used, all plain
HTTP GET, no API key needed:
- ``/simple/price`` — current price of coins in chosen currencies
- ``/coins/markets`` — market data (price, market cap, 24h change)
- ``/coins/{id}`` — details of one coin
- ``/search`` — search coins by name or symbol

The client never writes anything — the CoinGecko public API is
read-only by nature, and this module additionally enforces the
boundary in one place: ``_call`` rejects any path outside the
allowed set and any method other than GET, before any HTTP is sent.

No API key is required for the public endpoints. The client sends a
``User-Agent`` header (as CoinGecko requests) and an
``Accept: application/json`` header. The free tier is limited
(roughly 5–15 requests per minute and about 10,000 calls per month);
the client makes one HTTP request per public method call and never
retries, so callers stay inside the limit by calling sparingly.

The transport is a plain ``urllib`` GET by default; tests (and
callers that need a different transport) inject a fake transport
that records every request.

No network is used by the tests: they use a fake transport only.
"""

from __future__ import annotations

import json
import urllib.error
import urllib.parse
import urllib.request

BASE_URL = "https://api.coingecko.com/api/v3"

SIMPLE_PRICE_PATH = "/simple/price"
COINS_MARKETS_PATH = "/coins/markets"
SEARCH_PATH = "/search"
COINS_PATH_PREFIX = "/coins/"

# The only endpoints this module is allowed to call. All are GET-only.
# ``/coins/{id}`` is a path template: exactly one non-empty id segment
# after ``/coins/`` (see ``_is_allowed_path``).
_ALLOWED_PATHS = frozenset({
    SIMPLE_PRICE_PATH,
    COINS_MARKETS_PATH,
    SEARCH_PATH,
})

# Endpoints that must never be called. Listed explicitly so a review can
# see the boundary, and so tests can assert the client never reaches
# them. They include other read-only CoinGecko endpoints that are
# deliberately out of scope for this integration.
FORBIDDEN_PATHS = frozenset({
    "/ping",
    "/simple/supported_vs_currencies",
    "/simple/token_price/ethereum",
    "/coins/list",
    "/coins/{id}/market_chart",
    "/coins/{id}/market_chart/range",
    "/coins/{id}/ohlc",
    "/coins/{id}/tickers",
    "/coins/{id}/history",
    "/exchanges",
    "/exchanges/list",
    "/global",
    "/global/decentralized_finance_defi",
})

# Methods that must never be used. The client only ever sends GET.
FORBIDDEN_METHODS = frozenset({
    "POST", "PUT", "PATCH", "DELETE", "HEAD", "OPTIONS",
})

# CoinGecko asks callers to identify themselves; the free tier is
# limited to roughly 5-15 requests per minute, ~10,000 per month.
USER_AGENT = "ali-super-agent/1.0 (read-only; +https://github.com/alosh-super-agent/ali-super-agent)"

_VALID_ORDERS = frozenset({
    "market_cap_desc", "market_cap_asc",
    "volume_desc", "volume_asc",
    "id_desc", "id_asc",
    "gecko_desc", "gecko_asc",
})


class ReadOnlyViolationError(RuntimeError):
    """Raised when code tries to use an endpoint or method outside the read-only set."""


class CryptoApiError(RuntimeError):
    """Raised when CoinGecko answers with an error or an unreadable response."""


def _default_transport(method, url, headers, body):
    """Send one HTTP request with urllib and return (status, body_bytes)."""
    request = urllib.request.Request(
        url, data=body, headers=headers, method=method
    )
    try:
        with urllib.request.urlopen(request, timeout=30) as response:
            return response.status, response.read()
    except urllib.error.HTTPError as exc:
        return exc.code, exc.read()


def _is_allowed_path(path):
    """Return True when ``path`` is one of the allowed CoinGecko paths.

    ``/coins/{id}`` matches exactly one non-empty id segment after
    ``/coins/`` — deeper paths such as ``/coins/bitcoin/market_chart``
    are not allowed.
    """
    if path in _ALLOWED_PATHS:
        return True
    if path.startswith(COINS_PATH_PREFIX):
        rest = path[len(COINS_PATH_PREFIX):]
        return bool(rest) and "/" not in rest
    return False


class CryptoReadOnly:
    """Read-only view over CoinGecko public market data.

    No API key is needed. Pass ``transport`` only to replace the HTTP
    layer (tests inject a fake that records requests); otherwise the
    client sends ``urllib`` GET requests to the CoinGecko API.
    """

    def __init__(self, transport=None):
        self._transport = transport or _default_transport

    def _call(self, path, params, method="GET"):
        """Validate and send one request to an allowed endpoint.

        The gate: the method must be GET and the path must be in the
        allowed set — otherwise nothing is sent. Returns the parsed
        JSON response (dict or list).
        """
        if method != "GET":
            raise ReadOnlyViolationError(
                "method %r is not allowed: this client only sends GET"
                % (method,)
            )
        if not _is_allowed_path(path):
            raise ReadOnlyViolationError(
                "endpoint %r is not allowed: this client is read-only "
                "and only calls /simple/price, /coins/markets, "
                "/coins/{id} and /search" % (path,)
            )
        query = dict(params or {})
        url = BASE_URL + path + "?" + urllib.parse.urlencode(query)
        headers = {
            "User-Agent": USER_AGENT,
            "Accept": "application/json",
        }
        status, raw = self._transport("GET", url, headers, None)
        if status != 200:
            raise CryptoApiError(
                "CoinGecko request failed with HTTP %s: %s"
                % (status, raw.decode("utf-8", "replace")[:500])
            )
        try:
            return json.loads(raw.decode("utf-8"))
        except ValueError as exc:
            raise CryptoApiError("CoinGecko returned unreadable JSON") from exc

    def get_price(self, ids, vs_currencies="usd"):
        """Return current prices for coins, keyed by coin id.

        ``ids`` is a coin id or a list of coin ids (e.g. ``"bitcoin"``
        or ``["bitcoin", "ethereum"]``); ``vs_currencies`` is a
        currency or a list (e.g. ``"usd"`` or ``["usd", "eur"]``).
        Returns the raw ``/simple/price`` response dict.
        """
        ids_value = _join_list(ids, "ids")
        currencies_value = _join_list(vs_currencies, "vs_currencies")
        return self._call(SIMPLE_PRICE_PATH, {
            "ids": ids_value,
            "vs_currencies": currencies_value,
        })

    def get_price_value(self, coin_id, currency="usd"):
        """Return the current price of one coin in one currency.

        One ``/simple/price`` call, then local parsing — see
        ``extract_price``. Returns the price number, or ``None`` when
        the coin or currency is missing from the response.
        """
        if not coin_id:
            raise ValueError("coin_id must not be empty")
        payload = self.get_price(coin_id, currency)
        return extract_price(payload, coin_id, currency)

    def get_market(self, vs_currency="usd", ids=None, per_page=10,
                   page=1, order="market_cap_desc"):
        """Return market data for coins, ordered by market cap.

        ``ids`` optionally limits the result to coin ids (a string or
        a list); ``per_page`` is 1..250, ``page`` is 1 or more.
        Returns the raw ``/coins/markets`` response list.
        """
        if not vs_currency:
            raise ValueError("vs_currency must not be empty")
        if order not in _VALID_ORDERS:
            raise ValueError(
                "order must be one of %s, got %r"
                % (sorted(_VALID_ORDERS), order)
            )
        if not 1 <= per_page <= 250:
            raise ValueError("per_page must be between 1 and 250")
        if page < 1:
            raise ValueError("page must be at least 1")
        params = {
            "vs_currency": vs_currency,
            "per_page": per_page,
            "page": page,
            "order": order,
        }
        if ids is not None:
            params["ids"] = _join_list(ids, "ids")
        return self._call(COINS_MARKETS_PATH, params)

    def get_market_summary(self, vs_currency="usd", ids=None,
                           per_page=10, page=1):
        """Return short summaries of the market data.

        One ``/coins/markets`` call, then local parsing — see
        ``extract_market_summary``. Returns a list of dicts with id,
        symbol, name, current price, market cap and 24h price change.
        """
        payload = self.get_market(
            vs_currency=vs_currency, ids=ids,
            per_page=per_page, page=page,
        )
        return extract_market_summary(payload)

    def get_coin(self, coin_id):
        """Return the details of one coin, as the API returns them."""
        if not coin_id:
            raise ValueError("coin_id must not be empty")
        return self._call(COINS_PATH_PREFIX + coin_id, {})

    def search(self, query):
        """Search coins by name or symbol.

        Returns the raw ``/search`` response dict (``coins`` list and
        other categories). Use ``search_coins`` for a short parsed list.
        """
        if not query or not str(query).strip():
            raise ValueError("query must not be empty")
        return self._call(SEARCH_PATH, {"query": query})

    def search_coins(self, query):
        """Search coins and return a short parsed list.

        One ``/search`` call, then local parsing — see
        ``extract_search_coins``. Returns a list of dicts with id,
        name, symbol and market cap rank.
        """
        payload = self.search(query)
        return extract_search_coins(payload)


def _join_list(value, name):
    """Normalise a string or a list of strings to a comma-joined string."""
    if isinstance(value, str):
        if not value.strip():
            raise ValueError("%s must not be empty" % (name,))
        return value
    items = [str(item) for item in (value or [])]
    if not items or any(not item.strip() for item in items):
        raise ValueError("%s must not be empty" % (name,))
    return ",".join(items)


def extract_price(payload, coin_id, currency="usd"):
    """Extract one coin price from a ``/simple/price`` response.

    Pure local parsing of the response dict — no I/O. Returns the
    price number, or ``None`` when the coin or currency is missing.
    """
    entry = (payload or {}).get(coin_id) or {}
    return entry.get(currency)


def extract_market_summary(payload):
    """Extract short summaries from a ``/coins/markets`` response.

    Pure local parsing of the response list — no I/O. Returns a list
    of dicts, one per coin, with id, symbol, name, current price,
    market cap and 24h price change (missing fields become ``None``).
    """
    summaries = []
    for entry in payload or []:
        summaries.append({
            "id": entry.get("id"),
            "symbol": entry.get("symbol"),
            "name": entry.get("name"),
            "current_price": entry.get("current_price"),
            "market_cap": entry.get("market_cap"),
            "price_change_24h": entry.get("price_change_percentage_24h"),
        })
    return summaries


def extract_search_coins(payload):
    """Extract the coin list from a ``/search`` response.

    Pure local parsing of the response dict — no I/O. Returns a list
    of dicts with id, name, symbol and market cap rank (missing
    fields become ``None``).
    """
    coins = []
    for entry in (payload or {}).get("coins", []) or []:
        coins.append({
            "id": entry.get("id"),
            "name": entry.get("name"),
            "symbol": entry.get("symbol"),
            "market_cap_rank": entry.get("market_cap_rank"),
        })
    return coins


def build_service():
    """Build a CryptoReadOnly client.

    No API key is needed for the CoinGecko public endpoints, and no
    credentials are read or stored anywhere by this module.
    """
    return CryptoReadOnly()


# Alias matching the other read-only clients, for callers that prefer it.
build_client = build_service
