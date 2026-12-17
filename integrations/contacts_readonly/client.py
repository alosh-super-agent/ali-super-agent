"""Google Contacts (People API) read-only client.

Only two Google API operations are ever used:
- ``people.connections.list`` — list the user's contacts
- ``people.get`` — read one contact (person) by resource name

The client never creates, updates or deletes any contact or contact
group. It talks to the Google APIs through *service objects* that the
caller injects (``googleapiclient`` services built with read-only
scopes, or fakes in tests). The allowed operations are enforced in
one place: ``_call`` rejects any (resource, operation) pair that is
not in ``_ALLOWED_OPS``.

Reading a contact's display name (``person_display_name``) is pure
local parsing of the person returned by ``people.get`` — it makes no
extra API call.

No credentials, tokens or passwords live in this repository. The caller
supplies credentials at runtime (see ``build_service``).
"""

from __future__ import annotations

READONLY_SCOPE = "https://www.googleapis.com/auth/contacts.readonly"

# The only (resource, operation) pairs this module is allowed to use.
_ALLOWED_OPS = frozenset({
    ("people", "get"),
    ("connections", "list"),
})

# Operations that must never be called. Listed explicitly so a review can
# see the boundary, and so tests can assert the client never reaches them.
FORBIDDEN_OPS = frozenset({
    "createContact", "updateContact", "deleteContact",
    "createContactGroup", "updateContactGroup", "deleteContactGroup",
    "getBatchGet", "searchContacts", "listDirectoryPeople",
    "updateContactPhoto", "deleteContactPhoto",
    "copyOtherContactToMyContactsGroup", "create", "update",
    "batchUpdate", "delete", "patch", "copy", "export", "watch",
    "insert", "move", "remove",
})


class ReadOnlyViolationError(RuntimeError):
    """Raised when code tries to use a Contacts operation outside the read-only set."""


class ContactsReadOnly:
    """Read-only view over the user's Google Contacts.

    ``service`` is an object shaped like a googleapiclient People
    service: ``service.people().connections().list(...)`` and
    ``service.people().get(...)`` must exist and return objects with
    an ``execute()`` method. Anything else the service offers is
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
        people = self._service.people()
        if resource == "people":
            resource_obj = people
        elif resource == "connections":
            resource_obj = people.connections()
        else:  # pragma: no cover - _ALLOWED_OPS already excludes this
            raise ReadOnlyViolationError(
                "resource %r is not allowed" % (resource,)
            )
        method = getattr(resource_obj, operation)
        return method(**kwargs).execute()

    def list_connections(self, page_size=10, person_fields=None,
                         page_token=None):
        """Return the user's contacts, as the People API returns them.

        Returns a list of person dicts (``connections``). ``person_fields``
        is the People API field mask, e.g. ``"names,emailAddresses"``.
        """
        if page_size < 1:
            raise ValueError("page_size must be at least 1")
        kwargs = {
            "resourceName": "people/me",
            "pageSize": page_size,
            "personFields": person_fields or "names,emailAddresses",
        }
        if page_token is not None:
            kwargs["pageToken"] = page_token
        result = self._call("connections", "list", **kwargs)
        return list(result.get("connections", []))

    def get_person(self, resource_name, person_fields=None):
        """Return one contact (person) by resource name, e.g. ``people/c123``."""
        if not resource_name:
            raise ValueError("resource_name must not be empty")
        kwargs = {"resourceName": resource_name}
        if person_fields is not None:
            kwargs["personFields"] = person_fields
        return self._call("people", "get", **kwargs)

    def get_person_name(self, resource_name):
        """Return the display name of one contact.

        Fetches the person once (``people.get``) and extracts the name
        locally — no extra API call.
        """
        person = self.get_person(resource_name)
        return person_display_name(person)

    def list_connection_names(self, page_size=10):
        """Return the display names of the user's contacts (local parsing)."""
        connections = self.list_connections(page_size=page_size)
        return [person_display_name(p) for p in connections]


def person_display_name(person):
    """Extract the display name from a People API person dict (local, no I/O).

    Prefers the primary name's ``displayName``; falls back to the first
    name entry, then to the first email address, then to an empty string.
    """
    names = (person or {}).get("names", []) or []
    for name in names:
        metadata = name.get("metadata") or {}
        if metadata.get("primary"):
            return name.get("displayName", "")
    if names:
        return names[0].get("displayName", "")
    emails = (person or {}).get("emailAddresses", []) or []
    if emails:
        return emails[0].get("value", "")
    return ""


def build_service(credentials_path=None, credentials=None):
    """Build a real Google People API service with the read-only scope.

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
    return build("people", "v1", credentials=credentials)
