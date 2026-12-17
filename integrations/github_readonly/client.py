"""GitHub REST API read-only client.

Only five GitHub REST endpoints are ever used, all by HTTP GET:

- ``repos.get`` — ``GET /repos/{owner}/{repo}``
- ``issues.list`` — ``GET /repos/{owner}/{repo}/issues``
- ``pulls.list`` — ``GET /repos/{owner}/{repo}/pulls``
- ``commits.list`` — ``GET /repos/{owner}/{repo}/commits``
- ``contents.get`` — ``GET /repos/{owner}/{repo}/contents/{path}``

The client never writes anything: no issues, pull requests, comments,
merges, forks, stars, releases or settings changes. The boundary is
enforced in one place — ``_call`` rejects any (resource, operation)
pair that is not in ``_ALLOWED_OPS`` before any HTTP request is made,
and the default transport itself refuses any method other than GET.

Transport is injected: by default the client uses the standard library
(``urllib``) to issue a GET against ``https://api.github.com``; tests
inject a fake that records every call. A personal access token is
optional (public repositories need none) and is supplied at runtime
only (``build_service`` reads it from the ``GITHUB_TOKEN`` environment
variable or from an explicit argument) — it never lives in a file, is
never logged, and never appears in ``repr`` of the client.

No credentials, tokens or passwords live in this repository.
"""

from __future__ import annotations

import json
import os
import urllib.parse
import urllib.request

API_BASE = "https://api.github.com"

# The only (resource, operation) pairs this module is allowed to use.
_ALLOWED_OPS = frozenset({
    ("repos", "get"),
    ("issues", "list"),
    ("pulls", "list"),
    ("commits", "list"),
    ("contents", "get"),
})

# Operations that must never be called. Listed explicitly so a review
# can see the boundary, and so tests can assert the client never
# reaches them.
FORBIDDEN_OPS = frozenset({
    "post", "patch", "put", "delete", "create", "update", "merge",
    "fork", "star", "unstar", "watch", "comment", "review",
    "close", "reopen", "label", "assign", "milestone", "release",
})

# Valid issue / pull-request states for list filters.
ALLOWED_STATES = frozenset({"open", "closed", "all"})


class ReadOnlyViolationError(RuntimeError):
    """Raised when code tries to use a GitHub operation outside the
    read-only set."""


def _default_request(method, path, token):
    """Issue one HTTP request with the standard library (GET only).

    ``path`` is the API path, e.g. ``/repos/owner/repo``. ``token`` is
    an optional personal access token, sent as a ``Bearer`` header when
    present. Returns the parsed JSON response. Only GET is ever issued;
    any other method raises ``ValueError`` without touching the
    network. Nothing is printed or logged here — the token stays out
    of logs.
    """
    if method != "GET":
        raise ValueError(
            "this client only issues GET requests, not %r" % (method,)
        )
    url = API_BASE + path
    request = urllib.request.Request(url, method="GET")
    request.add_header("Accept", "application/vnd.github+json")
    if token:
        request.add_header("Authorization", "Bearer " + token)
    with urllib.request.urlopen(request, timeout=30) as response:
        return json.loads(response.read().decode("utf-8"))


class GitHubReadOnly:
    """Read-only view over the GitHub REST API.

    ``token`` is an optional personal access token, supplied at runtime
    only (see ``build_service``). ``request`` is an injectable
    transport ``request(method, path, token) -> dict``; the default
    uses ``urllib`` and only ever issues GET.
    """

    def __init__(self, token=None, request=None):
        self._token = token
        self._request = request if request is not None else _default_request

    def __repr__(self):  # pragma: no cover - never leaks the token
        return "GitHubReadOnly(token=<redacted>" if self._token else (
            "GitHubReadOnly(token=None)"
        )

    def _call(self, resource, operation, path, params=None):
        if (resource, operation) not in _ALLOWED_OPS:
            raise ReadOnlyViolationError(
                "operation %r.%r is not allowed: this client is read-only"
                % (resource, operation)
            )
        full_path = path
        if params:
            query = urllib.parse.urlencode(params, doseq=True)
            full_path = path + "?" + query
        return self._request("GET", full_path, self._token)

    @staticmethod
    def _validate_owner_repo(owner, repo):
        if not owner or not str(owner).strip():
            raise ValueError("owner must not be empty")
        if not repo or not str(repo).strip():
            raise ValueError("repo must not be empty")

    @staticmethod
    def _validate_state(state):
        if state not in ALLOWED_STATES:
            raise ValueError(
                "state must be one of %s, not %r"
                % (sorted(ALLOWED_STATES), state)
            )

    @staticmethod
    def _validate_per_page(per_page):
        if per_page < 1 or per_page > 100:
            raise ValueError("per_page must be between 1 and 100")

    def get_repo(self, owner, repo):
        """Return one repository's metadata, as the GitHub API returns it."""
        self._validate_owner_repo(owner, repo)
        path = "/repos/%s/%s" % (owner, repo)
        return self._call("repos", "get", path)

    def list_issues(self, owner, repo, state="open", per_page=30):
        """Return issues of one repository (open by default)."""
        self._validate_owner_repo(owner, repo)
        self._validate_state(state)
        self._validate_per_page(per_page)
        path = "/repos/%s/%s/issues" % (owner, repo)
        return self._call(
            "issues", "list", path,
            params={"state": state, "per_page": per_page},
        )

    def list_pulls(self, owner, repo, state="open", per_page=30):
        """Return pull requests of one repository (open by default)."""
        self._validate_owner_repo(owner, repo)
        self._validate_state(state)
        self._validate_per_page(per_page)
        path = "/repos/%s/%s/pulls" % (owner, repo)
        return self._call(
            "pulls", "list", path,
            params={"state": state, "per_page": per_page},
        )

    def list_commits(self, owner, repo, per_page=30):
        """Return commits of one repository, newest first."""
        self._validate_owner_repo(owner, repo)
        self._validate_per_page(per_page)
        path = "/repos/%s/%s/commits" % (owner, repo)
        return self._call(
            "commits", "list", path, params={"per_page": per_page},
        )

    def get_contents(self, owner, repo, path=""):
        """Return the contents of a file or directory in a repository.

        ``path`` is empty for the repository root. Returns the file
        metadata (or directory listing) as the GitHub API returns it.
        """
        self._validate_owner_repo(owner, repo)
        api_path = "/repos/%s/%s/contents" % (owner, repo)
        if path:
            api_path += "/" + path.strip("/")
        return self._call("contents", "get", api_path)


def repo_full_name(repo):
    """Return ``owner/name`` of a repository dict (local, no I/O)."""
    full_name = (repo or {}).get("full_name")
    if full_name:
        return full_name
    owner = ((repo or {}).get("owner") or {}).get("login", "")
    name = (repo or {}).get("name", "")
    return "%s/%s" % (owner, name)


def issue_titles(issues):
    """Return the titles of issue dicts (local, no I/O)."""
    return [(issue or {}).get("title", "") for issue in (issues or [])]


def build_service(token=None):
    """Build a read-only GitHub client.

    Either pass a personal access token explicitly, or set the
    ``GITHUB_TOKEN`` environment variable. The token is optional —
    public repositories need none. The caller is responsible for
    creating the token (GitHub Settings > Developer settings >
    Personal access tokens, fine-grained, read-only) — this module
    never reads, stores or logs it, and the token never appears in
    ``repr`` of the client.
    """
    if token is None:
        token = os.environ.get("GITHUB_TOKEN") or None
    return GitHubReadOnly(token=token)
