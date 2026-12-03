"""The hubs of the signed-in person (`client.hub`): their members, their organizations, their subscription."""

from __future__ import annotations

import json
from collections.abc import Mapping
from dataclasses import dataclass
from typing import Any, Final

from bitgen._support.constants import ConstantsMeta
from bitgen.models import _cast
from bitgen.models.customer import AccountAddress
from bitgen.models.organization import OrganizationHubBrief, OrganizationHubDetails, OrganizationOwner


class HubRole(metaclass=ConstantsMeta):
    """The roles of a member of a hub — `HubMember.roles`; an administrator holds every right in each organization of
    the hub"""

    ADMIN: Final = "ROLE_HUB_ADMIN"
    OWNER: Final = "ROLE_HUB_OWNER"

    VALUES: Final[tuple[str, ...]] = (ADMIN, OWNER)
    """Every value, in the order of the contract"""


class HubState(metaclass=ConstantsMeta):
    """States of a hub — the `state` of the hubs `client.hub` reads; only BITGEN closes a hub"""

    ENABLED: Final = "ENABLED"
    CLOSED: Final = "CLOSED"

    VALUES: Final[tuple[str, ...]] = (ENABLED, CLOSED)
    """Every value, in the order of the contract"""


HubRef = str | OrganizationHubBrief | OrganizationHubDetails
"""A hub: its uuid, or a model that carries it — what `list()` and `get()` answer"""


@dataclass(frozen=True, slots=True)
class HubMemberAccount:
    """The account of a member of a hub"""

    email: str
    firstname: str
    lastname: str | None
    fin: str | None
    """Tax identification number, or `None`"""
    phoneNumber: int | None
    phoneZone: str | None
    address: AccountAddress | None
    """The postal address — `uuid`, `address` and `state` — or `None`"""

    @classmethod
    def from_dict(cls, data: Mapping[str, Any]) -> HubMemberAccount:
        address = _cast.nullable_obj(data, "address")
        return cls(
            email=_cast.string(data, "email"),
            firstname=_cast.string(data, "firstname"),
            lastname=_cast.nullable_string(data, "lastname"),
            fin=_cast.nullable_string(data, "fin"),
            phoneNumber=_cast.nullable_int(data, "phoneNumber"),
            phoneZone=_cast.nullable_string(data, "phoneZone"),
            address=AccountAddress.from_dict(address) if address is not None else None,
        )


@dataclass(frozen=True, slots=True)
class HubMemberPerson:
    """The person a membership of a hub is for"""

    uuid: str
    state: str
    login: str
    """Email"""
    account: HubMemberAccount
    bot: bool

    @classmethod
    def from_dict(cls, data: Mapping[str, Any]) -> HubMemberPerson:
        return cls(
            uuid=_cast.string(data, "uuid"),
            state=_cast.string(data, "state"),
            login=_cast.string(data, "login"),
            account=HubMemberAccount.from_dict(_cast.obj(data, "account")),
            bot=_cast.boolean(data, "bot"),
        )


@dataclass(frozen=True, slots=True)
class HubMember:
    """A member of a hub, and the roles they hold in it"""

    uuid: str
    """The membership — what `member()`, `updateMember()` and `removeMember()` take"""
    createdAt: int
    state: str
    """`ENABLED`, or `REVOKED` once the member was removed"""
    member: HubMemberPerson
    hub: OrganizationHubBrief
    roles: list[str]
    """`HubRole` values"""

    @classmethod
    def from_dict(cls, data: Mapping[str, Any]) -> HubMember:
        return cls(
            uuid=_cast.string(data, "uuid"),
            createdAt=_cast.integer(data, "createdAt"),
            state=_cast.string(data, "state"),
            member=HubMemberPerson.from_dict(_cast.obj(data, "member")),
            hub=OrganizationHubBrief.from_dict(_cast.obj(data, "hub")),
            roles=_cast.strings(data, "roles"),
        )


HubMemberRef = str | HubMember
"""A membership: its uuid, or a `HubMember`"""


@dataclass(frozen=True, slots=True)
class HubOrganization:
    """An organization of a hub, as `client.hub.organizations()` answers it"""

    uuid: str
    createdAt: int
    state: str
    name: str
    owner: OrganizationOwner | None

    @classmethod
    def from_dict(cls, data: Mapping[str, Any]) -> HubOrganization:
        owner = _cast.nullable_obj(data, "owner")
        return cls(
            uuid=_cast.string(data, "uuid"),
            createdAt=_cast.integer(data, "createdAt"),
            state=_cast.string(data, "state"),
            name=_cast.string(data, "name"),
            owner=OrganizationOwner.from_dict(owner) if owner is not None else None,
        )


def _localized(value: object) -> dict[str, str]:
    """A text in two languages. The API stores it as the JSON of `{ fr, en }`, and some answers give that JSON as a
    string: decoded here. A text that is not that JSON is the same in both languages."""
    if isinstance(value, str):
        try:
            decoded = json.loads(value)
        except ValueError:
            return {"fr": value, "en": value}
        if isinstance(decoded, list) and not decoded:
            return {}
        if not isinstance(decoded, dict):
            return {"fr": value, "en": value}
        value = decoded
    if not isinstance(value, dict):
        return {}
    return {str(language): text for language, text in value.items() if isinstance(text, str)}


def _feature_value(data: object) -> Any:
    """The plan of the hub overrides a feature with the value itself; otherwise the API answers the feature as stored,
    the JSON of `{ type, value }` as a string — its `value` taken here"""
    if not isinstance(data, str):
        return data
    try:
        decoded = json.loads(data)
    except ValueError:
        return data
    return decoded["value"] if isinstance(decoded, dict) and "value" in decoded else data


@dataclass(frozen=True, slots=True)
class HubFeature:
    """A feature of the plan of a hub: what it is, and its value — a quota, a rate, a yes or no"""

    label: dict[str, str]
    """`{"fr": …, "en": …}`"""
    description: dict[str, str]
    """`{"fr": …, "en": …}`"""
    data: Any
    """A number, `True` or `False`, or a text such as `'30+'` — the value of the plan, or of the feature when the plan
    does not override it"""
    isHidden: bool

    @classmethod
    def from_dict(cls, data: Mapping[str, Any]) -> HubFeature:
        return cls(
            label=_localized(data.get("label")),
            description=_localized(data.get("description")),
            data=_feature_value(data.get("data")),
            isHidden=_cast.boolean(data, "isHidden"),
        )


@dataclass(frozen=True, slots=True)
class HubEnrollment:
    """The subscription of a hub to its plan"""

    state: str
    """`ENABLED` — a hub without an active subscription answers `404 unknown_enrollment`"""
    startedAt: int
    """Epoch seconds"""
    nextAt: int
    """The next renewal, epoch seconds"""

    @classmethod
    def from_dict(cls, data: Mapping[str, Any]) -> HubEnrollment:
        return cls(
            state=_cast.string(data, "state"),
            startedAt=_cast.integer(data, "startedAt"),
            nextAt=_cast.integer(data, "nextAt"),
        )


@dataclass(frozen=True, slots=True)
class HubSubscription:
    """The plan of a hub and its subscription — `label` and `description` decoded into `{"fr": …, "en": …}`"""

    label: dict[str, str]
    description: dict[str, str]
    price: float
    """Euros before VAT, every `cycle`"""
    setupFee: float
    """Euros before VAT, once"""
    cycle: str
    """`monthly`, `yearly`…"""
    features: list[HubFeature]
    enrollment: HubEnrollment

    @classmethod
    def from_dict(cls, data: Mapping[str, Any]) -> HubSubscription:
        return cls(
            label=_localized(data.get("label")),
            description=_localized(data.get("description")),
            price=_cast.number(data, "price"),
            setupFee=_cast.number(data, "setupFee"),
            cycle=_cast.string(data, "cycle"),
            features=_cast.objects(data, "features", HubFeature.from_dict),
            enrollment=HubEnrollment.from_dict(_cast.obj(data, "enrollment")),
        )
