"""The organizations of the caller, and the shapes a transaction or a staking movement references."""

from __future__ import annotations

from collections.abc import Mapping
from dataclasses import dataclass
from typing import Any, Final

from bitgen._support.constants import ConstantsMeta
from bitgen.models import _cast
from bitgen.models.customer import AccountAddress


@dataclass(frozen=True, slots=True)
class OrganizationHub:
    """The hub an organization belongs to — `{ uuid, name }`"""

    uuid: str
    name: str

    @classmethod
    def from_dict(cls, data: Mapping[str, Any]) -> OrganizationHub:
        return cls(uuid=_cast.string(data, "uuid"), name=_cast.string(data, "name"))


@dataclass(frozen=True, slots=True)
class OrganizationSummary:
    """An organization as a transaction, a staking movement or a strategy references it:
    `{ uuid, state, name, hub? }`"""

    uuid: str
    state: str
    name: str
    hub: OrganizationHub | None
    """The hub the organization belongs to — `None` when it has none, and never given on a staking movement nor on
    a strategy"""

    @classmethod
    def from_dict(cls, data: Mapping[str, Any]) -> OrganizationSummary:
        hub = _cast.nullable_obj(data, "hub")
        return cls(
            uuid=_cast.string(data, "uuid"),
            state=_cast.string(data, "state"),
            name=_cast.string(data, "name"),
            hub=OrganizationHub.from_dict(hub) if hub is not None else None,
        )


class OrganizationMode(metaclass=ConstantsMeta):
    """How an organization is set up on the platform — `Organization.mode`"""

    INDIVIDUAL: Final = "individual"
    PREMIUM: Final = "premium"
    ENTERPRISE: Final = "enterprise"
    ASSOCIATION: Final = "association"

    VALUES: Final[tuple[str, ...]] = (INDIVIDUAL, PREMIUM, ENTERPRISE, ASSOCIATION)
    """Every value, in the order of the contract"""


@dataclass(frozen=True, slots=True)
class Fee:
    """One line of the historical fee grid of an organization — `-1` where no value was set"""

    percent: float
    fiat: float

    @classmethod
    def from_dict(cls, data: Mapping[str, Any]) -> Fee:
        return cls(percent=_cast.number(data, "percent"), fiat=_cast.number(data, "fiat"))


@dataclass(frozen=True, slots=True)
class OrganizationFees:
    """The historical fee grid of an organization — the plan of the organization is what bills today"""

    deposit: Fee
    transaction: Fee
    staking: Fee
    custody: Fee
    exit: Fee

    @classmethod
    def from_dict(cls, data: Mapping[str, Any]) -> OrganizationFees:
        return cls(
            deposit=Fee.from_dict(_cast.obj(data, "deposit")),
            transaction=Fee.from_dict(_cast.obj(data, "transaction")),
            staking=Fee.from_dict(_cast.obj(data, "staking")),
            custody=Fee.from_dict(_cast.obj(data, "custody")),
            exit=Fee.from_dict(_cast.obj(data, "exit")),
        )


@dataclass(frozen=True, slots=True)
class OrganizationOptions:
    """Options of an organization"""

    canMandate: bool
    """Whether a mandate may be given to a collaborator"""
    openApi: bool
    """Whether an API key may act for the organization"""

    @classmethod
    def from_dict(cls, data: Mapping[str, Any]) -> OrganizationOptions:
        return cls(canMandate=_cast.boolean(data, "canMandate"), openApi=_cast.boolean(data, "openApi"))


@dataclass(frozen=True, slots=True)
class OrganizationOwner:
    """Who owns an organization"""

    uuid: str
    login: str
    """Email"""
    firstname: str
    lastname: str | None

    @classmethod
    def from_dict(cls, data: Mapping[str, Any]) -> OrganizationOwner:
        return cls(
            uuid=_cast.string(data, "uuid"),
            login=_cast.string(data, "login"),
            firstname=_cast.string(data, "firstname"),
            lastname=_cast.nullable_string(data, "lastname"),
        )


@dataclass(frozen=True, slots=True)
class OrganizationHubBrief:
    """The hub of an organization, as the lists answer it — `{ uuid, state, name, options }`"""

    uuid: str
    state: str
    name: str
    options: dict[str, Any]
    """Internal"""

    @classmethod
    def from_dict(cls, data: Mapping[str, Any]) -> OrganizationHubBrief:
        return cls(
            uuid=_cast.string(data, "uuid"),
            state=_cast.string(data, "state"),
            name=_cast.string(data, "name"),
            options=_cast.obj(data, "options"),
        )


@dataclass(frozen=True, slots=True)
class OrganizationHubDetails:
    """The hub as a single read answers it: the same fields, with the dates"""

    uuid: str
    updatedAt: int
    createdAt: int
    state: str
    isAvailable: bool
    name: str
    options: dict[str, Any]
    """Internal"""

    @classmethod
    def from_dict(cls, data: Mapping[str, Any]) -> OrganizationHubDetails:
        return cls(
            uuid=_cast.string(data, "uuid"),
            updatedAt=_cast.integer(data, "updatedAt"),
            createdAt=_cast.integer(data, "createdAt"),
            state=_cast.string(data, "state"),
            isAvailable=_cast.boolean(data, "isAvailable"),
            name=_cast.string(data, "name"),
            options=_cast.obj(data, "options"),
        )


@dataclass(frozen=True, slots=True)
class Organization:
    """An organization, read on its own. Carries a `uuid`: accepted wherever an organization is expected."""

    uuid: str
    createdAt: int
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

    @classmethod
    def from_dict(cls, data: Mapping[str, Any]) -> Organization:
        address = _cast.nullable_obj(data, "address")
        hub = _cast.nullable_obj(data, "hub")
        owner = _cast.nullable_obj(data, "owner")
        return cls(
            uuid=_cast.string(data, "uuid"),
            createdAt=_cast.integer(data, "createdAt"),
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
        )


@dataclass(frozen=True, slots=True)
class OrganizationListItem:
    """An organization in the list: its `address` is the text of the address, and its `hub` carries no date"""

    uuid: str
    createdAt: int
    state: str
    address: str
    """The address as one line of text, empty when the organization has none"""
    hub: OrganizationHubBrief | None
    name: str
    registrationNumber: str
    vat: str
    options: OrganizationOptions
    mode: str
    """One of `OrganizationMode.VALUES`"""
    fees: OrganizationFees
    owner: OrganizationOwner | None

    @classmethod
    def from_dict(cls, data: Mapping[str, Any]) -> OrganizationListItem:
        hub = _cast.nullable_obj(data, "hub")
        owner = _cast.nullable_obj(data, "owner")
        return cls(
            uuid=_cast.string(data, "uuid"),
            createdAt=_cast.integer(data, "createdAt"),
            state=_cast.string(data, "state"),
            address=_cast.string(data, "address"),
            hub=OrganizationHubBrief.from_dict(hub) if hub is not None else None,
            name=_cast.string(data, "name"),
            registrationNumber=_cast.string(data, "registrationNumber"),
            vat=_cast.string(data, "vat"),
            options=OrganizationOptions.from_dict(_cast.obj(data, "options")),
            mode=_cast.string(data, "mode"),
            fees=OrganizationFees.from_dict(_cast.obj(data, "fees")),
            owner=OrganizationOwner.from_dict(owner) if owner is not None else None,
        )


class CustomerNotification(metaclass=ConstantsMeta):
    """The emails BITGEN sends to the customers of an organization, one by one — the keys of
    `OrganizationConfigGlobal.users_notifications`. Only `True` sends the email: a key left out, `False` or `None`
    does not."""

    IDENTITY_VALIDATED: Final = "identity_validated"
    IDENTITY_STEP_REJECTED: Final = "identity_step_rejected"
    IDENTITY_STEP_REQUESTED: Final = "identity_step_requested"
    IDENTITY_RENEWED: Final = "identity_renewed"
    IDENTITY_EXPIRING: Final = "identity_expiring"
    BANK_CREDITED: Final = "bank_credited"
    CUSTODY_RECEIVED: Final = "custody_received"
    TRADING_SELL_CREDITED: Final = "trading_sell_credited"

    VALUES: Final[tuple[str, ...]] = (
        IDENTITY_VALIDATED,
        IDENTITY_STEP_REJECTED,
        IDENTITY_STEP_REQUESTED,
        IDENTITY_RENEWED,
        IDENTITY_EXPIRING,
        BANK_CREDITED,
        CUSTODY_RECEIVED,
        TRADING_SELL_CREDITED,
    )
    """Every value, in the order of the contract"""


def _is_on(value: object) -> bool:
    """A switch of the configuration as the API reads it, a boolean filter: `true`, `1`, and `1`, `true`, `on`, `yes`
    as text in any case, between ASCII spaces"""
    if isinstance(value, bool):
        return value
    if isinstance(value, int | float):
        return value == 1
    return isinstance(value, str) and value.strip(" \t\n\r\x0b").lower() in ("1", "true", "on", "yes")


@dataclass(frozen=True, slots=True)
class OrganizationConfigGlobal:
    """What the organization lets its customers do and receive, under `global` of its configuration"""

    domain: str | None
    """The domain of the interface of the organization, or `None`"""
    user_can_actions: bool
    """Whether the customers may move funds themselves — read as the API reads it: on for `true`, `1`, and `"1"`,
    `"true"`, `"on"`, `"yes"` in any case, off otherwise"""
    users_notifications: dict[str, bool]
    """The emails sent to the customers, by `CustomerNotification` — `True` for the ones the API reads as on, the same
    way as `user_can_actions`"""
    apps_access: dict[str, Any]
    """Which BITGEN applications the organization shows: kept for the BITGEN interface, the API does not read it"""

    @classmethod
    def from_dict(cls, data: Mapping[str, Any]) -> OrganizationConfigGlobal:
        return cls(
            domain=_cast.nullable_string(data, "domain"),
            user_can_actions=_is_on(data.get("user_can_actions")),
            users_notifications={name: _is_on(value) for name, value in _cast.obj(data, "users_notifications").items()},
            apps_access=_cast.obj(data, "apps_access"),
        )


@dataclass(frozen=True, slots=True)
class OrganizationConfigInterface:
    """The look of the interface of the organization, under `interface` of its configuration"""

    logo: str | None
    """A `data:` URI, or `None`"""
    color: str | None
    """Main color, as `#RRGGBB`, or `None`"""
    textColor: str | None
    """Color of the text on the main color, or `None`"""

    @classmethod
    def from_dict(cls, data: Mapping[str, Any]) -> OrganizationConfigInterface:
        return cls(
            logo=_cast.nullable_string(data, "logo"),
            color=_cast.nullable_string(data, "color"),
            textColor=_cast.nullable_string(data, "textColor"),
        )


@dataclass(frozen=True, slots=True)
class OrganizationConfig:
    """The configuration of an organization, as `client.organization.config()` reads it"""

    uuid: str
    state: str
    """`CREATED`"""
    global_: OrganizationConfigGlobal
    """The known keys of `global` — `global` is a word of Python"""
    interface: OrganizationConfigInterface
    """The known keys of `interface`"""
    data: dict[str, Any]
    """The whole configuration as stored, any other key included"""

    @classmethod
    def from_dict(cls, data: Mapping[str, Any]) -> OrganizationConfig:
        settings = _cast.obj(data, "data")
        return cls(
            uuid=_cast.string(data, "uuid"),
            state=_cast.string(data, "state"),
            global_=OrganizationConfigGlobal.from_dict(_cast.obj(settings, "global")),
            interface=OrganizationConfigInterface.from_dict(_cast.obj(settings, "interface")),
            data=settings,
        )
