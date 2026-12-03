"""The organizations of the caller (`client.organization`)."""

from __future__ import annotations

from collections.abc import Mapping
from typing import Any, TypedDict

from bitgen._http.client import HttpClient
from bitgen._support import path, values
from bitgen.models import _cast
from bitgen.models.collaboration import OrganizationRef, UserOrganization
from bitgen.models.organization import Organization, OrganizationConfig, OrganizationListItem, OrganizationMode
from bitgen.page import Page


class OrganizationOptionsInput(TypedDict, total=False):
    """The options of an organization a write may carry — whether an API key may act for it is BITGEN's to set"""

    canMandate: bool
    openApi: bool


class OrganizationResource:
    """A signed-in person works in every organization they collaborate in and reads them all here; a client built on
    an API key knows only its own, the one its scope names. The organization a call acts on is **the one given**, not
    the scope: pass it, or leave it out to act on the scope.

    Every method raises a `BitgenError` when the API answers an error or no HTTP answer is received; an invalid
    argument raises a `ValueError` (or a `TypeError`) before any request."""

    def __init__(self, http: HttpClient) -> None:
        self._http = http

    def list(
        self, *, offset: int | None = None, limit: int | None = None, includeClosed: bool | None = None
    ) -> Page[OrganizationListItem]:
        """The organizations of the caller — the closed ones with `includeClosed`"""
        query = {
            "offset": values.optional_int(offset, "offset"),
            "limit": values.optional_int(limit, "limit"),
            "includeClosed": values.optional_bool(includeClosed, "includeClosed"),
        }
        return Page.from_dict(_cast.answer(self._http.get("/organization", query)), OrganizationListItem.from_dict)

    def get(self, organization: OrganizationRef | None = None) -> Organization:
        """One organization, by uuid or by model — the scope of the client when nothing is given"""
        return Organization.from_dict(_cast.answer(self._http.get(f"/organization/{self._organization(organization)}")))

    def update(
        self,
        organization: OrganizationRef,
        *,
        name: str | None = None,
        registrationNumber: str | None = None,
        vat: str | None = None,
        mode: str | None = None,
        address: str | None = None,
        options: OrganizationOptionsInput | None = None,
        hub: str | None = None,
        owner: str | None = None,
    ) -> None:
        """Changes an organization. Everything is optional, and a field left out keeps its value; `owner` **hands the
        ownership over** to someone else, which may take a seat in the plan of the organization."""
        body = _compact(
            {
                "name": values.optional_string(name, "name"),
                "registrationNumber": values.optional_string(registrationNumber, "registrationNumber"),
                "vat": values.optional_string(vat, "vat"),
                "mode": values.optional_choice(mode, OrganizationMode.VALUES, "mode"),
                "address": values.optional_string(address, "address"),
                "options": options,
                "hub": values.optional_string(hub, "hub"),
                "owner": values.optional_string(owner, "owner"),
            }
        )
        self._http.put(f"/organization/{self._organization(organization)}", body)

    def close(self, organization: OrganizationRef) -> None:
        """Closes the organization, **revokes every API key it had** and detaches it from its hub. Refused while a
        collaborator is still attached: take them off first."""
        self._http.delete(f"/organization/{self._organization(organization)}")

    def config(self, organization: OrganizationRef | None = None) -> OrganizationConfig:
        """The configuration of an organization: what its customers may do and receive, and its look — the scope of
        the client when nothing is given. Needs a session."""
        self._http.require_session("client.organization.config()")
        answer = self._http.get(f"/config/{self._organization(organization)}")
        return OrganizationConfig.from_dict(_cast.answer(answer))

    def configure(self, settings: Mapping[str, Any], organization: OrganizationRef | None = None) -> None:
        """Changes the configuration of an organization: what is sent is merged into it, key by key, and what is left
        out is kept. It applies to the customers at once. Needs a session."""
        self._http.require_session("client.organization.configure()")
        _check_settings(settings)
        body = dict(settings) if isinstance(settings, Mapping) else []
        self._http.patch(f"/config/{self._organization(organization)}", body)

    def _organization(self, organization: OrganizationRef | None) -> str:
        if organization is None:
            return path.segment(self._http.scope, "organization")
        return path.segment(_organization_id(organization), "organization")


def _organization_id(organization: OrganizationRef) -> str:
    if isinstance(organization, str):
        uuid = organization
    elif isinstance(organization, Organization | OrganizationListItem | UserOrganization):
        uuid = organization.uuid
    else:
        raise TypeError(
            "organization must be a uuid string, or an Organization / OrganizationListItem / UserOrganization model"
        )
    if uuid.strip() == "":
        raise ValueError("organization must be a non-empty uuid, or a model with a non-empty uuid")
    return uuid


def _compact(body: dict[str, object]) -> dict[str, object]:
    """The entries that were given: a `None` value — or an empty mapping — is not sent"""
    return {key: value for key, value in body.items() if value is not None and value != {}}


_TEXTS: dict[str, tuple[str, ...]] = {"global": ("domain",), "interface": ("logo", "color", "textColor")}


def _check_settings(settings: object) -> None:
    """The known keys keep their shape: the API merges what it receives into the configuration as it is, so a
    `global` sent as a string would wipe out every setting under it"""
    if not _is_mapping(settings):
        raise TypeError("settings must be a mapping: {'global': …, 'interface': …}")
    if not isinstance(settings, Mapping):
        return  # `[]`, which changes nothing
    for branch, texts in _TEXTS.items():
        if branch not in settings:
            continue
        value = settings[branch]
        if not _is_mapping(value):
            raise TypeError(f"settings.{branch} must be a mapping")
        if not isinstance(value, Mapping):
            continue
        for key in texts:
            if value.get(key) is not None and not isinstance(value[key], str):
                raise TypeError(f"settings.{branch}.{key} must be a string or None")
    if isinstance(settings.get("global"), Mapping):
        _check_global(settings["global"])


def _check_global(global_: Mapping[str, Any]) -> None:
    if not _is_flag(global_.get("user_can_actions")):
        raise TypeError("settings.global.user_can_actions must be True, False or None")
    if "apps_access" in global_ and not _is_mapping(global_["apps_access"]):
        raise TypeError("settings.global.apps_access must be a mapping")
    if "users_notifications" not in global_:
        return
    notifications = global_["users_notifications"]
    if not _is_mapping(notifications):
        raise TypeError("settings.global.users_notifications must be a mapping, by email")
    for name, value in dict(notifications).items():
        if not _is_flag(value):
            raise TypeError(f"settings.global.users_notifications.{name} must be True, False or None")


def _is_mapping(value: object) -> bool:
    """A mapping — or `[]`, the way the API answers an empty object, which changes nothing once merged"""
    return isinstance(value, Mapping) or (isinstance(value, list) and not value)


def _is_flag(value: object) -> bool:
    """A switch of the configuration: only `True` turns it on, `False` and `None` keep it off"""
    return value is None or isinstance(value, bool)
