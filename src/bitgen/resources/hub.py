"""The hubs of the signed-in person (`client.hub`)."""

from __future__ import annotations

from collections.abc import Sequence

from bitgen._http.client import HttpClient
from bitgen._support import path, reference, user_id, values
from bitgen.models import _cast
from bitgen.models.collaboration import OrganizationRef, UserOrganization
from bitgen.models.customer import Created, UserRef
from bitgen.models.hub import HubMember, HubMemberRef, HubOrganization, HubRef, HubRole, HubSubscription
from bitgen.models.organization import Organization, OrganizationHubBrief, OrganizationHubDetails, OrganizationListItem
from bitgen.page import Page

_NAME_LENGTH = 255
_NAME = f"name must be a non-empty string of at most {_NAME_LENGTH} characters"
_ROLES = "roles must be a non-empty list of ROLE_HUB_ADMIN or ROLE_HUB_OWNER"


class HubResource:
    """The hubs of the signed-in person: a hub gathers organizations, and its administrators hold every right in each of
    them. Every call needs a session, an API key is refused before any request. Opening and closing a hub is for BITGEN
    only; an organization joins a hub through `client.organization.update()`, which checks both sides.

    Every method raises a `BitgenError` when the API answers an error or no HTTP answer is received; an invalid argument
    raises a `ValueError` (or a `TypeError`) before any request."""

    def __init__(self, http: HttpClient) -> None:
        self._http = http

    def list(
        self, *, offset: int | None = None, limit: int | None = None, includeClosed: bool | None = None
    ) -> Page[OrganizationHubBrief]:
        """The hubs the person is a member of — closed ones with `includeClosed`"""
        self._http.require_session("client.hub.list()")
        query = {
            "offset": values.optional_int(offset, "offset"),
            "limit": values.optional_int(limit, "limit"),
            "includeClosed": values.optional_bool(includeClosed, "includeClosed"),
        }
        return Page.from_dict(_cast.answer(self._http.get("/hub", query)), OrganizationHubBrief.from_dict)

    def get(self, hub: HubRef) -> OrganizationHubBrief:
        """One hub, read by one of its administrators"""
        self._http.require_session("client.hub.get()")
        return OrganizationHubBrief.from_dict(_cast.answer(self._http.get(_path(hub))))

    def update(self, hub: HubRef, name: str) -> None:
        """Renames a hub — an administrator of it"""
        self._http.require_session("client.hub.update()")
        if not isinstance(name, str):
            raise TypeError(_NAME)
        if name.strip() == "" or len(name) > _NAME_LENGTH:
            raise ValueError(_NAME)
        self._http.put(_path(hub), {"name": name})

    def members(self, hub: HubRef, *, offset: int | None = None, limit: int | None = None) -> Page[HubMember]:
        """The active members of a hub, and their roles"""
        self._http.require_session("client.hub.members()")
        query = {"offset": values.optional_int(offset, "offset"), "limit": values.optional_int(limit, "limit")}
        return Page.from_dict(_cast.answer(self._http.get(f"{_path(hub)}/memberships", query)), HubMember.from_dict)

    def member(self, hub: HubRef, membership: HubMemberRef) -> HubMember:
        """One membership"""
        self._http.require_session("client.hub.member()")
        return HubMember.from_dict(_cast.answer(self._http.get(_membership_path(hub, membership))))

    def addMember(self, hub: HubRef, member: UserRef, roles: Sequence[str]) -> Created:
        """Makes a person — by uuid or email — a member of a hub: the owner of the hub only. An administrator holds
        every right in each organization of the hub; naming an owner is for BITGEN only"""
        self._http.require_session("client.hub.addMember()")
        body = {"member": user_id.resolve(member), "roles": _roles(roles)}
        return Created.from_dict(_cast.answer(self._http.post(f"{_path(hub)}/memberships", body)))

    def updateMember(self, hub: HubRef, membership: HubMemberRef, roles: Sequence[str]) -> None:
        """Replaces the roles of a member — the owner of the hub only"""
        self._http.require_session("client.hub.updateMember()")
        body = {"roles": _roles(roles)}
        self._http.put(_membership_path(hub, membership), body)

    def removeMember(self, hub: HubRef, membership: HubMemberRef) -> None:
        """Removes a member from a hub — the owner of the hub only; the last owner stays"""
        self._http.require_session("client.hub.removeMember()")
        self._http.delete(_membership_path(hub, membership))

    def organizations(
        self, hub: HubRef, *, offset: int | None = None, limit: int | None = None, includeClosed: bool | None = None
    ) -> Page[HubOrganization]:
        """The organizations of a hub — closed ones with `includeClosed`"""
        self._http.require_session("client.hub.organizations()")
        query = {
            "offset": values.optional_int(offset, "offset"),
            "limit": values.optional_int(limit, "limit"),
            "includeClosed": values.optional_bool(includeClosed, "includeClosed"),
        }
        answer = self._http.get(f"{_path(hub)}/organizations", query)
        return Page.from_dict(_cast.answer(answer), HubOrganization.from_dict)

    def detach(self, hub: HubRef, organization: OrganizationRef | HubOrganization) -> None:
        """Takes an organization out of a hub, at once: the administrators of the hub lose their rights on it, and it
        goes back to its own subscription — without one, what needs a plan answers `426 subscription_required`"""
        self._http.require_session("client.hub.detach()")
        models = (Organization, OrganizationListItem, UserOrganization, HubOrganization)
        uuid = reference.resolve(organization, models, "organization")
        self._http.delete(f"{_path(hub)}/organizations/{path.segment(uuid, 'organization')}")

    def subscription(self, hub: HubRef) -> HubSubscription:
        """The plan of a hub and its subscription, `label` and `description` decoded into `{"fr": …, "en": …}`"""
        self._http.require_session("client.hub.subscription()")
        return HubSubscription.from_dict(_cast.answer(self._http.get(f"/subscription/hub/{_segment(hub)}")))


def _segment(hub: HubRef) -> str:
    return path.segment(reference.resolve(hub, (OrganizationHubBrief, OrganizationHubDetails), "hub"), "hub")


def _path(hub: HubRef) -> str:
    return f"/hub/{_segment(hub)}"


def _membership_path(hub: HubRef, membership: HubMemberRef) -> str:
    uuid = reference.resolve(membership, HubMember, "membership")
    return f"{_path(hub)}/memberships/{path.segment(uuid, 'membership')}"


def _roles(roles: Sequence[str]) -> list[str]:
    """A non-empty list of `HubRole` values, each sent once"""
    if isinstance(roles, str) or not isinstance(roles, Sequence):
        raise TypeError(_ROLES)
    if not roles or any(role not in HubRole.VALUES for role in roles):
        raise ValueError(_ROLES)
    return list(dict.fromkeys(roles))
