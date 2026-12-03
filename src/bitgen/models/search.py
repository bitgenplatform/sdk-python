"""The models of `client.search`: suggestions, and the matches of the detailed searches."""

from __future__ import annotations

from collections.abc import Mapping
from dataclasses import dataclass
from typing import Any

from bitgen.models import _cast
from bitgen.models.collaboration import CollaborationInvitation
from bitgen.models.customer import (
    CustomerAccount,
    CustomerAction,
    CustomerBusiness,
    CustomerClient,
    CustomerCollaborations,
    Identity,
)
from bitgen.models.organization import Organization


@dataclass(frozen=True, slots=True)
class SearchMatch:
    """A suggestion of `client.search`: the uuid of what was found, and the text that names it"""

    id: str
    """The uuid of what was found — a person, a hub, an organization"""
    label: str
    """The email of a person, the name of a hub or an organization"""

    @classmethod
    def from_dict(cls, data: Mapping[str, Any]) -> SearchMatch:
        return cls(id=_cast.string(data, "id"), label=_cast.string(data, "label"))


@dataclass(frozen=True, slots=True)
class CustomerMatch:
    """A customer as `client.search.customersDetailed()` answers it: a `Customer` without its alerts, which this
    answer does not carry"""

    uuid: str
    state: str
    """`CustomerState` lists the known values: `CREATED` (activation pending), `ENABLED`, `CLOSED`, `FROZEN`"""
    isAvailable: bool
    """`False` until the customer has activated their account, then `True`"""
    createdAt: int
    login: str
    """The email"""
    canLogin: bool
    """Whether the customer may sign in to the BITGEN web application"""
    account: CustomerAccount
    client: CustomerClient
    action: CustomerAction
    identity: Identity
    business: list[CustomerBusiness]
    """The businesses of the customer, each with its KYB file"""
    collaborations: CustomerCollaborations

    @classmethod
    def from_dict(cls, data: Mapping[str, Any]) -> CustomerMatch:
        return cls(
            uuid=_cast.string(data, "uuid"),
            state=_cast.string(data, "state"),
            isAvailable=_cast.boolean(data, "isAvailable"),
            createdAt=_cast.integer(data, "createdAt"),
            login=_cast.string(data, "login"),
            canLogin=_cast.boolean(data, "canLogin"),
            account=CustomerAccount.from_dict(_cast.obj(data, "account")),
            client=CustomerClient.from_dict(_cast.obj(data, "client")),
            action=CustomerAction.from_dict(_cast.obj(data, "action")),
            identity=Identity.from_dict(_cast.obj(data, "identity")),
            business=_cast.objects(data, "business", CustomerBusiness.from_dict),
            collaborations=CustomerCollaborations.from_dict(_cast.obj(data, "collaborations")),
        )


@dataclass(frozen=True, slots=True)
class MatchedPerson:
    """A person on one end of a link that `client.search.collaboratorsDetailed()` found — a `Person` without the
    links they hold"""

    uuid: str
    createdAt: int
    state: str
    isAvailable: bool
    """`False` once the account is closed"""
    login: str
    """Email"""
    account: CustomerAccount
    client: CustomerClient
    action: CustomerAction
    identity: Identity
    canLogin: bool
    """Whether the person may sign in to the BITGEN web application"""
    bot: bool
    """A technical customer the organization runs for its own account"""

    @classmethod
    def from_dict(cls, data: Mapping[str, Any]) -> MatchedPerson:
        return cls(
            uuid=_cast.string(data, "uuid"),
            createdAt=_cast.integer(data, "createdAt"),
            state=_cast.string(data, "state"),
            isAvailable=_cast.boolean(data, "isAvailable"),
            login=_cast.string(data, "login"),
            account=CustomerAccount.from_dict(_cast.obj(data, "account")),
            client=CustomerClient.from_dict(_cast.obj(data, "client")),
            action=CustomerAction.from_dict(_cast.obj(data, "action")),
            identity=Identity.from_dict(_cast.obj(data, "identity")),
            canLogin=_cast.boolean(data, "canLogin"),
            bot=_cast.boolean(data, "bot"),
        )


@dataclass(frozen=True, slots=True)
class CollaborationMatch:
    """A link that `client.search.collaboratorsDetailed()` found: a `Collaboration` whose people on both ends and
    organization come whole"""

    uuid: str
    createdAt: int
    state: str
    """One of `CollaborationState.VALUES`"""
    isAvailable: bool
    """`False` once the link is closed"""
    collaborator: MatchedPerson | None
    manager: MatchedPerson | None
    organization: Organization
    invitation: CollaborationInvitation | None
    """Filled while the link awaits an answer"""
    roles: list[str]
    """Roles the link carries — see `CollaborationRole`"""
    mandate: str
    mandatedAt: int | None

    @classmethod
    def from_dict(cls, data: Mapping[str, Any]) -> CollaborationMatch:
        collaborator = _cast.nullable_obj(data, "collaborator")
        manager = _cast.nullable_obj(data, "manager")
        invitation = _cast.nullable_obj(data, "invitation")
        return cls(
            uuid=_cast.string(data, "uuid"),
            createdAt=_cast.integer(data, "createdAt"),
            state=_cast.string(data, "state"),
            isAvailable=_cast.boolean(data, "isAvailable"),
            collaborator=None if collaborator is None else MatchedPerson.from_dict(collaborator),
            manager=None if manager is None else MatchedPerson.from_dict(manager),
            organization=Organization.from_dict(_cast.obj(data, "organization")),
            invitation=None if invitation is None else CollaborationInvitation.from_dict(invitation),
            roles=_cast.strings(data, "roles"),
            mandate=_cast.string(data, "mandate"),
            mandatedAt=_cast.nullable_int(data, "mandatedAt"),
        )
