"""GitHub REST API read-only integration — public API of this package."""

from .client import (
    ALLOWED_STATES,
    API_BASE,
    FORBIDDEN_OPS,
    GitHubReadOnly,
    ReadOnlyViolationError,
    build_service,
    issue_titles,
    repo_full_name,
)

__all__ = [
    "ALLOWED_STATES",
    "API_BASE",
    "FORBIDDEN_OPS",
    "GitHubReadOnly",
    "ReadOnlyViolationError",
    "build_service",
    "issue_titles",
    "repo_full_name",
]
