"""The link between a person and an organization: its roles, who is responsible, and the invitation that opened it."""

from __future__ import annotations

from collections.abc import Mapping
from dataclasses import dataclass
from typing import Any, Final

from bitgen._support.constants import ConstantsMeta
from bitgen.models import _cast
from bitgen.models.customer import (
    AccountAddress,
    CustomerAccount,
    CustomerAction,
    CustomerClient,
    CustomerCollaborations,
    Identity,
)
from bitgen.models.organization import (
    Organization,
    OrganizationFees,
    OrganizationHubBrief,
    OrganizationHubDetails,
    OrganizationListItem,
    OrganizationOptions,
    OrganizationOwner,
)


class CollaborationRole(metaclass=ConstantsMeta):
    """Roles a collaboration carries, by growing weight. `USER` is the plain customer, `ADMIN` the highest a
    collaborator hands out. `OWNER` is read, never written: ownership moves with the organization itself."""

    USER: Final = "ROLE_USER"
    EMPLOYEE: Final = "ROLE_EMPLOYEE"
    APP: Final = "ROLE_APP"
    DEV: Final = "ROLE_DEV"
    RESPONSIBLE: Final = "ROLE_RESPONSIBLE"
    COMPLIANCE: Final = "ROLE_COMPLIANCE"
    COMPLIANCE_ADMIN: Final = "ROLE_COMPLIANCE_ADMIN"
    ADMIN: Final = "ROLE_ADMIN"
    OWNER: Final = "ROLE_OWNER"

    VALUES: Final[tuple[str, ...]] = (
        USER,
        EMPLOYEE,
        APP,
        DEV,
        RESPONSIBLE,
        COMPLIANCE,
        COMPLIANCE_ADMIN,
        ADMIN,
        OWNER,
    )
    """Every value, in the order of the contract"""


class CollaborationState(metaclass=ConstantsMeta):
    """States of a collaboration — `WAIT` is an invitation awaiting an answer"""

    ENABLED: Final = "ENABLED"
    WAIT: Final = "WAIT"
    REVOKED: Final = "REVOKED"

    VALUES: Final[tuple[str, ...]] = (ENABLED, WAIT, REVOKED)
    """Every value, in the order of the contract"""


class InvitationAction(metaclass=ConstantsMeta):
    """What one does with an invitation received"""

    ACCEPT: Final = "accept"
    DECLINE: Final = "decline"

    VALUES: Final[tuple[str, ...]] = (ACCEPT, DECLINE)
    """Every value, in the order of the contract"""


@dataclass(frozen=True, slots=True)
class CollaborationMember:
    """A person on one end of a link: the collaborator, or the one responsible for them"""

    uuid: str
    state: str
    login: str
    """Email"""
    bot: bool
    """A technical customer the organization runs for its own account"""

    @classmethod
    def from_dict(cls, data: Mapping[str, Any]) -> CollaborationMember:
        return cls(
            uuid=_cast.string(data, "uuid"),
            state=_cast.string(data, "state"),
            login=_cast.string(data, "login"),
            bot=_cast.boolean(data, "bot"),
        )


@dataclass(frozen=True, slots=True)
class CollaborationOrganization:
    """The organization of a link, as the link answers it"""

    uuid: str
    createdAt: int
    state: str
    hub: OrganizationHubBrief | None
    name: str
    mode: str
    """One of `OrganizationMode.VALUES`"""
    owner: OrganizationOwner | None

    @classmethod
    def from_dict(cls, data: Mapping[str, Any]) -> CollaborationOrganization:
        hub = _cast.nullable_obj(data, "hub")
        owner = _cast.nullable_obj(data, "owner")
        return cls(
            uuid=_cast.string(data, "uuid"),
            createdAt=_cast.integer(data, "createdAt"),
            state=_cast.string(data, "state"),
            hub=OrganizationHubBrief.from_dict(hub) if hub is not None else None,
            name=_cast.string(data, "name"),
            mode=_cast.string(data, "mode"),
            owner=OrganizationOwner.from_dict(owner) if owner is not None else None,
        )


@dataclass(frozen=True, slots=True)
class CollaborationInvitation:
    """The invitation that opened a link, while it awaits an answer — answering it destroys it"""

    createdAt: int
    state: str
    email: str
    """Email the invitation was sent to"""
    firstname: str
    lastname: str | None
    data: str
    """Raw JSON: the name of the organization and of the person who invited"""

    @classmethod
    def from_dict(cls, data: Mapping[str, Any]) -> CollaborationInvitation:
        return cls(
            createdAt=_cast.integer(data, "createdAt"),
            state=_cast.string(data, "state"),
            email=_cast.string(data, "email"),
            firstname=_cast.string(data, "firstname"),
            lastname=_cast.nullable_string(data, "lastname"),
            data=_cast.string(data, "data"),
        )


@dataclass(frozen=True, slots=True)
class PendingInvitation:
    """An invitation as the account of its holder shows it — the API answers it unformatted, and the SDK keeps
    what is of use"""

    state: str
    email: str
    """Email the invitation was sent to"""
    firstname: str
    lastname: str | None

    @classmethod
    def from_dict(cls, data: Mapping[str, Any]) -> PendingInvitation:
        return cls(
            state=_cast.string(data, "state"),
            email=_cast.string(data, "email"),
            firstname=_cast.string(data, "firstname"),
            lastname=_cast.nullable_string(data, "lastname"),
        )


@dataclass(frozen=True, slots=True)
class CollaborationLink:
    """The link as an organization of the signed-in person carries it (`Me.organizations`)"""

    uuid: str
    state: str
    """One of `CollaborationState.VALUES`"""
    invitation: PendingInvitation | None
    """Filled while the link awaits an answer"""
    roles: list[str]
    """Roles the link carries — see `CollaborationRole`"""
    mandate: str
    mandatedAt: int | None

    @classmethod
    def from_dict(cls, data: Mapping[str, Any]) -> CollaborationLink:
        invitation = _cast.nullable_obj(data, "invitation")
        return cls(
            uuid=_cast.string(data, "uuid"),
            state=_cast.string(data, "state"),
            invitation=PendingInvitation.from_dict(invitation) if invitation is not None else None,
            roles=_cast.strings(data, "roles"),
            mandate=_cast.string(data, "mandate"),
            mandatedAt=_cast.nullable_int(data, "mandatedAt"),
        )


@dataclass(frozen=True, slots=True)
class Collaboration:
    """The link between a person and an organization: the roles it carries, who is responsible, and its state"""

    uuid: str
    createdAt: int
    state: str
    """One of `CollaborationState.VALUES`"""
    collaborator: CollaborationMember | None
    manager: CollaborationMember | None
    organization: CollaborationOrganization
    invitation: CollaborationInvitation | None
    """Filled while the link awaits an answer"""
    roles: list[str]
    """Roles the link carries — see `CollaborationRole`"""
    mandate: str
    mandatedAt: int | None

    @classmethod
    def from_dict(cls, data: Mapping[str, Any]) -> Collaboration:
        collaborator = _cast.nullable_obj(data, "collaborator")
        manager = _cast.nullable_obj(data, "manager")
        invitation = _cast.nullable_obj(data, "invitation")
        return cls(
            uuid=_cast.string(data, "uuid"),
            createdAt=_cast.integer(data, "createdAt"),
            state=_cast.string(data, "state"),
            collaborator=CollaborationMember.from_dict(collaborator) if collaborator is not None else None,
            manager=CollaborationMember.from_dict(manager) if manager is not None else None,
            organization=CollaborationOrganization.from_dict(_cast.obj(data, "organization")),
            invitation=CollaborationInvitation.from_dict(invitation) if invitation is not None else None,
            roles=_cast.strings(data, "roles"),
            mandate=_cast.string(data, "mandate"),
            mandatedAt=_cast.nullable_int(data, "mandatedAt"),
        )


@dataclass(frozen=True, slots=True)
class Collaborator:
    """A collaborator: a person who holds a role above the plain customer one, in an organization of the scope"""

    uuid: str
    createdAt: int
    state: str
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
    collaborations: CustomerCollaborations

    @classmethod
    def from_dict(cls, data: Mapping[str, Any]) -> Collaborator:
        return cls(
            uuid=_cast.string(data, "uuid"),
            createdAt=_cast.integer(data, "createdAt"),
            state=_cast.string(data, "state"),
            login=_cast.string(data, "login"),
            account=CustomerAccount.from_dict(_cast.obj(data, "account")),
            client=CustomerClient.from_dict(_cast.obj(data, "client")),
            action=CustomerAction.from_dict(_cast.obj(data, "action")),
            identity=Identity.from_dict(_cast.obj(data, "identity")),
            canLogin=_cast.boolean(data, "canLogin"),
            bot=_cast.boolean(data, "bot"),
            collaborations=CustomerCollaborations.from_dict(_cast.obj(data, "collaborations")),
        )


@dataclass(frozen=True, slots=True)
class Person:
    """A person of the scope, with the links they hold — a `CollaborationState.WAIT` link is an invitation under way"""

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
    collaborations: CustomerCollaborations

    @classmethod
    def from_dict(cls, data: Mapping[str, Any]) -> Person:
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
            collaborations=CustomerCollaborations.from_dict(_cast.obj(data, "collaborations")),
        )


@dataclass(frozen=True, slots=True)
class UserOrganization:
    """An organization of the signed-in person, with the link that attaches them to it"""

    uuid: str
    state: str
    address: AccountAddress | None
    hub: OrganizationHubDetails | None
    name: str
    registrationNumber: str
    vat: str
    options: OrganizationOptions
    mode: str
    """One of `OrganizationMode.VALUES`"""
    fees: OrganizationFees
    owner: OrganizationOwner | None
    collaboration: CollaborationLink
    """What attaches the person to this organization — `WAIT` is an invitation awaiting an answer"""

    @classmethod
    def from_dict(cls, data: Mapping[str, Any]) -> UserOrganization:
        address = _cast.nullable_obj(data, "address")
        hub = _cast.nullable_obj(data, "hub")
        owner = _cast.nullable_obj(data, "owner")
        return cls(
            uuid=_cast.string(data, "uuid"),
            state=_cast.string(data, "state"),
            address=AccountAddress.from_dict(address) if address is not None else None,
            hub=OrganizationHubDetails.from_dict(hub) if hub is not None else None,
            name=_cast.string(data, "name"),
            registrationNumber=_cast.string(data, "registrationNumber"),
            vat=_cast.string(data, "vat"),
            options=OrganizationOptions.from_dict(_cast.obj(data, "options")),
            mode=_cast.string(data, "mode"),
            fees=OrganizationFees.from_dict(_cast.obj(data, "fees")),
            owner=OrganizationOwner.from_dict(owner) if owner is not None else None,
            collaboration=CollaborationLink.from_dict(_cast.obj(data, "collaboration")),
        )


OrganizationRef = str | Organization | OrganizationListItem | UserOrganization
"""An organization as accepted by every method expecting one: its uuid, or a model that carries it"""


CollaborationRef = str | Collaboration | CollaborationLink
"""A link as accepted by every method expecting one: its uuid, or a model that carries it"""

__all__ = [
    "Collaboration",
    "CollaborationInvitation",
    "CollaborationLink",
    "CollaborationMember",
    "CollaborationOrganization",
    "CollaborationRef",
    "CollaborationRole",
    "CollaborationState",
    "Collaborator",
    "InvitationAction",
    "OrganizationRef",
    "PendingInvitation",
    "Person",
    "UserOrganization",
]
