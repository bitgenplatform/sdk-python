"""The API keys of the organization and the journal of their calls (`client.apikeys`)."""

from __future__ import annotations

import re
from collections.abc import Sequence

from bitgen._http.client import HttpClient
from bitgen._support import path, reference, values
from bitgen.models import _cast
from bitgen.models.apikeys import Apikey, ApikeyDuration, ApikeyLog, CreatedApikey
from bitgen.page import Page

_UUID = re.compile(r"[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}", re.IGNORECASE)
_NAME_LENGTH = 255
_NAME = f"name must be a non-empty string of at most {_NAME_LENGTH} characters"
_PERMISSIONS = "permissions must be a non-empty list of non-empty strings"


class ApikeysResource:
    """The keys of the organization and what was called with them. Reading and revoking take an API key or a
    session, creating a session only. Wherever the API expects the organization, the SDK sends the scope. Every method
    raises a `BitgenError` when the API answers an error or no HTTP answer is received; an invalid argument raises a
    `ValueError` (or a `TypeError`) before any request."""

    def __init__(self, http: HttpClient) -> None:
        self._http = http

    def list(
        self, *, includeRevoked: bool | None = None, offset: int | None = None, limit: int | None = None
    ) -> Page[Apikey]:
        """The keys of the organization — the `REVOKED` ones with `includeRevoked`"""
        query = {
            "includeRevoked": values.optional_bool(includeRevoked, "includeRevoked"),
            "offset": values.optional_int(offset, "offset"),
            "limit": values.optional_int(limit, "limit"),
        }
        answer = self._http.get(f"/organization/{self._organization()}/apikeys", query)
        return Page.from_dict(_cast.answer(answer), Apikey.from_dict)

    def get(self, apikey: str | Apikey) -> Apikey:
        """One key, by uuid or by model"""
        answer = self._http.get(f"/organization/{self._organization()}/apikeys/{_apikey(apikey)}")
        return Apikey.from_dict(_cast.answer(answer))

    def logs(self, apikey: str | Apikey, *, offset: int | None = None, limit: int | None = None) -> Page[ApikeyLog]:
        """The calls made with a key: path, inputs (personal data masked), status, error"""
        query = {"offset": values.optional_int(offset, "offset"), "limit": values.optional_int(limit, "limit")}
        answer = self._http.get(f"/organization/{self._organization()}/apikeys/{_apikey(apikey)}/logs", query)
        return Page.from_dict(_cast.answer(answer), ApikeyLog.from_dict)

    def create(self, name: str, permissions: Sequence[str], duration: str) -> CreatedApikey:
        """Creates a key, with a session: a name, the permissions it carries — each one the person holds in the
        organization, never `all` — and how long it is valid, one of `ApikeyDuration.VALUES`. Answers its secret,
        given this once only."""
        self._http.require_session("client.apikeys.create()")
        if not isinstance(name, str):
            raise TypeError(_NAME)
        if name.strip() == "" or len(name) > _NAME_LENGTH:
            raise ValueError(_NAME)
        if isinstance(permissions, str) or not isinstance(permissions, Sequence):
            raise TypeError(_PERMISSIONS)
        if not all(isinstance(item, str) for item in permissions):
            raise TypeError(_PERMISSIONS)
        if not permissions or any(item.strip() == "" for item in permissions):
            raise ValueError(_PERMISSIONS)
        values.ensure(duration, ApikeyDuration.VALUES, "duration")
        body = {"name": name, "permissions": list(permissions), "duration": duration}
        answer = self._http.post(f"/organization/{self._organization()}/apikeys", body)
        return CreatedApikey.from_dict(_cast.answer(answer))

    def revoke(self, apikey: str | Apikey) -> None:
        """Revokes a key, by uuid or by model: it is refused from the next call on. A key may revoke itself"""
        self._http.delete(f"/organization/{self._organization()}/apikeys/{_apikey(apikey)}")

    def _organization(self) -> str:
        """The scope of the key, as the `{organization}` path segment"""
        return path.segment(self._http.scope, "scope")


def _apikey(apikey: str | Apikey) -> str:
    """The uuid of a key — never the key itself, which the API would accept and journal in the path"""
    uuid = reference.resolve(apikey, Apikey, "apikey")
    if _UUID.fullmatch(uuid) is None:
        raise ValueError("apikey must be the uuid of the key, never its secret")
    return uuid
