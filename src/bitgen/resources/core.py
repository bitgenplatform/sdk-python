"""The connectors of the platform, and the ones an organization uses (`client.core`)."""

from __future__ import annotations

from collections.abc import Mapping, Sequence
from typing import Any

from bitgen._http.client import HttpClient
from bitgen._support import asset_id, path, reference, values
from bitgen.models import _cast
from bitgen.models.asset import Asset, AssetRef
from bitgen.models.collaboration import OrganizationRef, UserOrganization
from bitgen.models.core import Core, CoreSetting, CoreState, CoreType
from bitgen.models.organization import Organization, OrganizationListItem
from bitgen.page import Page


class CoreResource:
    """Which connectors exist, their state, and — for staking providers — the asset and the offer they carry; which
    connectors an organization uses, and their configuration — changed with a session only.

    Every method raises a `BitgenError` when the API answers an error or no HTTP answer is received; an invalid
    argument raises a `ValueError` (or a `TypeError`) before any request."""

    def __init__(self, http: HttpClient) -> None:
        self._http = http

    def list(
        self,
        *,
        type: str | None = None,
        asset: str | Asset | AssetRef | None = None,
        state: str | None = None,
    ) -> Page[Core]:
        """The connectors matching the filters — not paginated: `count` is everything that matches. `type` is
        `IDENTITY`, `AML`, `TRADING`, `CUSTODY`, `STAKING` or `RAMP` (a `CoreType` constant); `asset` keeps the
        connectors attached to this asset (the `STAKING` ones): uuid, ISO code or model; `state` is `ENABLED` or
        `DISABLED` (a `CoreState` constant)."""
        query = {
            "type": values.optional_choice(type, CoreType.VALUES, "type"),
            "asset": None if asset is None else asset_id.resolve(asset),
            "state": values.optional_choice(state, CoreState.VALUES, "state"),
        }
        return Page.from_dict(_cast.answer(self._http.get("/applications/core", query)), Core.from_dict)

    def get(self, core: str | Core) -> Core:
        """One connector, by uuid or by model"""
        segment = path.segment(reference.resolve(core, Core, "core"), "core")
        return Core.from_dict(_cast.answer(self._http.get(f"/applications/core/{segment}")))

    def config(self, organization: OrganizationRef | None = None) -> dict[str, CoreSetting]:
        """The connectors an organization uses, by type (`CoreType`), the secrets read as `***` — the scope of the
        client when none is given. An organization that never configured anything answers `{}`."""
        answer = self._http.get(f"/applications/{self._organization(organization)}/core")
        # an organization that never configured anything answers an empty list
        return {
            kind: CoreSetting.from_dict(_cast.as_object(setting)) for kind, setting in _cast.as_object(answer).items()
        }

    def configure(self, settings: Mapping[str, Mapping[str, Any]], organization: OrganizationRef | None = None) -> None:
        """Changes the connectors of an organization, type by type — the types left out are kept, `enabled: False`
        takes one off. Changing a provider emails a DORA report to the owner of the organization, and every call uses
        the new one at once. The `password` values sent never appear in an error. Needs a session."""
        self._http.require_session("client.core.configure()")
        if not isinstance(settings, Mapping):
            raise TypeError("settings must be a mapping, by connector type")
        url = f"/applications/{self._organization(organization)}/core"
        self._http.put(url, dict(settings), _secrets_of(settings))

    def _organization(self, organization: OrganizationRef | None) -> str:
        if organization is None:
            return path.segment(self._http.scope, "organization")
        uuid = reference.resolve(organization, (Organization, OrganizationListItem, UserOrganization), "organization")
        return path.segment(uuid, "organization")


_MASK = "***"
"""The value a configuration reads in place of a secret, and that keeps it as it is when sent back"""


def _fields(config: object) -> list[object]:
    """The fields of a configuration: a list, as the catalogue gives it, or a mapping by name, which the API reads
    too"""
    if isinstance(config, Mapping):
        return list(config.values())
    if isinstance(config, Sequence) and not isinstance(config, str):
        return list(config)
    return []


def _secrets_of(settings: Mapping[str, Mapping[str, Any]]) -> tuple[str, ...]:
    """The values of the `password` fields sent, so that no error ever carries them back"""
    secrets: list[str] = []
    for setting in settings.values():
        for field in _fields(setting.get("config") if isinstance(setting, Mapping) else None):
            data = field.get("data") if isinstance(field, Mapping) else None
            value = data.get("value") if isinstance(data, Mapping) else None
            is_password = isinstance(data, Mapping) and data.get("type") == "password"
            if is_password and isinstance(value, str) and value not in ("", _MASK):
                secrets.append(value)
    return tuple(secrets)
