"""Google Search Console read-only client.

Only four Google API operations are ever used:
- ``sites.list`` — list the sites verified in Search Console
- ``sites.get`` — read one site's details
- ``searchanalytics.query`` — read search performance (queries, clicks,
  impressions) for a site
- ``sitemaps.list`` — list a site's submitted sitemaps

The client never adds, deletes or updates any site, sitemap or setting.
It talks to the Google API through a *service object* that the caller
injects (a ``googleapiclient`` service built with the read-only scope,
or a fake in tests). The allowed operations are enforced in one place:
``_call`` rejects any (resource, operation) pair that is not in
``_ALLOWED_OPS``.

Ranking the top queries (``extract_top_queries``) is pure local parsing
of the response returned by ``searchanalytics.query`` — it makes no
extra API call.

No credentials, tokens or passwords live in this repository. The caller
supplies credentials at runtime (see ``build_service``).
"""

from __future__ import annotations

READONLY_SCOPE = "https://www.googleapis.com/auth/webmasters.readonly"

# The only (resource, operation) pairs this module is allowed to use.
_ALLOWED_OPS = frozenset({
    ("sites", "list"),
    ("sites", "get"),
    ("searchanalytics", "query"),
    ("sitemaps", "list"),
})

# Operations that must never be called. Listed explicitly so a review can
# see the boundary, and so tests can assert the client never reaches them.
FORBIDDEN_OPS = frozenset({
    "add", "delete", "update", "submit", "insert", "patch", "create",
    "remove", "watch", "stop",
})


class ReadOnlyViolationError(RuntimeError):
    """Raised when code tries to use a Search Console operation outside the read-only set."""


class SearchConsoleReadOnly:
    """Read-only view over the user's Google Search Console data.

    ``service`` is an object shaped like a googleapiclient Search
    Console (webmasters) service: ``service.sites().list(...)``,
    ``service.searchanalytics().query(...)`` and
    ``service.sitemaps().list(...)`` must exist and return objects
    with an ``execute()`` method. Anything else the service offers is
    ignored — this class never calls it.
    """

    def __init__(self, service):
        self._service = service

    def _call(self, resource, operation, **kwargs):
        if (resource, operation) not in _ALLOWED_OPS:
            raise ReadOnlyViolationError(
                "operation %r.%r is not allowed: this client is read-only"
                % (resource, operation)
            )
        resource_obj = getattr(self._service, resource)()
        method = getattr(resource_obj, operation)
        return method(**kwargs).execute()

    def list_sites(self):
        """Return the sites verified in Search Console."""
        result = self._call("sites", "list")
        return list(result.get("siteEntry", []))

    def get_site(self, site_url):
        """Return one site's details, by site URL."""
        if not site_url:
            raise ValueError("site_url must not be empty")
        return self._call("sites", "get", siteUrl=site_url)

    def query_search_analytics(self, site_url, start_date, end_date,
                               dimensions=None, row_limit=10):
        """Return search performance rows for a site in a date range.

        ``dimensions`` is a list like ``["query"]`` or
        ``["query", "page"]``; defaults to ``["query"]``. ``row_limit``
        caps the returned rows. Returns the raw API response dict.
        """
        if not site_url:
            raise ValueError("site_url must not be empty")
        if not start_date or not end_date:
            raise ValueError("start_date and end_date must not be empty")
        if row_limit < 1:
            raise ValueError("row_limit must be at least 1")
        body = {
            "startDate": start_date,
            "endDate": end_date,
            "dimensions": list(dimensions) if dimensions else ["query"],
            "rowLimit": row_limit,
        }
        return self._call(
            "searchanalytics", "query", siteUrl=site_url, body=body
        )

    def top_queries(self, site_url, start_date, end_date, limit=10):
        """Return the top search queries for a site, ranked by clicks.

        One ``searchanalytics.query`` call, then local ranking — no
        extra API call. Returns a list of dicts with keys ``query``,
        ``clicks`` and ``impressions``, most clicks first.
        """
        response = self.query_search_analytics(
            site_url, start_date, end_date,
            dimensions=["query"], row_limit=limit,
        )
        return extract_top_queries(response, limit=limit)

    def list_sitemaps(self, site_url):
        """Return the submitted sitemaps of one site."""
        if not site_url:
            raise ValueError("site_url must not be empty")
        result = self._call("sitemaps", "list", siteUrl=site_url)
        return list(result.get("sitemap", []))


def extract_top_queries(response, limit=10):
    """Rank search-analytics rows by clicks (local, no I/O).

    Each row in the API response carries ``keys`` (the dimension
    values, first one is the query), ``clicks`` and ``impressions``.
    Returns at most ``limit`` rows as ``{"query", "clicks",
    "impressions"}`` dicts, most clicks first.
    """
    rows = []
    for row in (response or {}).get("rows", []) or []:
        keys = row.get("keys", []) or []
        rows.append({
            "query": keys[0] if keys else "",
            "clicks": row.get("clicks", 0),
            "impressions": row.get("impressions", 0),
        })
    rows.sort(key=lambda r: r["clicks"], reverse=True)
    return rows[:limit]


def build_service(credentials_path=None, credentials=None):
    """Build a real Google Search Console API service with the read-only scope.

    Either pass an already-authorised ``credentials`` object, or a path to
    a credentials file (``credentials_path``). The caller is responsible
    for obtaining credentials (OAuth flow, service account, etc.) — this
    module never reads, stores or logs them.

    Requires ``google-api-python-client`` and ``google-auth`` installed.
    Raises ``RuntimeError`` with setup instructions if they are missing.
    """
    try:
        from googleapiclient.discovery import build
    except ImportError as exc:  # pragma: no cover - environment dependent
        raise RuntimeError(
            "google-api-python-client is not installed. "
            "Install it with: pip install google-api-python-client google-auth"
        ) from exc

    if credentials is None:
        from google.oauth2 import service_account

        if not credentials_path:
            raise ValueError(
                "pass credentials= or credentials_path= "
                "(a service-account JSON file path)"
            )
        credentials = service_account.Credentials.from_service_account_file(
            credentials_path, scopes=[READONLY_SCOPE]
        )

    # The scope is fixed to read-only here; the service is never built
    # with a wider scope.
    return build("webmasters", "v3", credentials=credentials)
