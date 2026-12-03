"""The account of the signed-in person: their organizations, their security, the session in use."""

from __future__ import annotations

from collections.abc import Mapping
from dataclasses import dataclass
from typing import Any, Final

from bitgen._support.constants import ConstantsMeta
from bitgen.models import _cast
from bitgen.models.collaboration import UserOrganization
from bitgen.models.customer import (
    AccountNotifications,
    CustomerAccount,
    CustomerBusiness,
    CustomerSetup,
    Identity,
)


class TfaMode(metaclass=ConstantsMeta):
    """What `client.account.tfa()` does: turn the second factor on, or off"""

    ENABLED: Final = "ENABLED"
    DISABLED: Final = "DISABLED"

    VALUES: Final[tuple[str, ...]] = (ENABLED, DISABLED)
    """Every value, in the order of the contract"""


@dataclass(frozen=True, slots=True)
class MeTfa:
    """The second factor to set up: the secret to show as a QR code, and the URI an authenticator reads"""

    secret: str
    qrc: str

    @classmethod
    def from_dict(cls, data: Mapping[str, Any]) -> MeTfa:
        return cls(secret=_cast.string(data, "secret"), qrc=_cast.string(data, "qrc"))


@dataclass(frozen=True, slots=True)
class MeClient:
    """The security of one's own account — `tfa` is filled only while the second factor is off, and is drawn
    again on every read"""

    roles: list[str]
    """Roles held on the platform"""
    hasTfa: bool
    hasPhishing: bool
    isValid: bool
    """`True` once the account has been activated"""
    tfa: MeTfa | None
    """The secret to turn the second factor on, while it is off"""

    @classmethod
    def from_dict(cls, data: Mapping[str, Any]) -> MeClient:
        tfa = _cast.nullable_obj(data, "tfa")
        return cls(
            roles=_cast.strings(data, "roles"),
            hasTfa=_cast.boolean(data, "hasTfa"),
            hasPhishing=_cast.boolean(data, "hasPhishing"),
            isValid=_cast.boolean(data, "isValid"),
            tfa=MeTfa.from_dict(tfa) if tfa is not None else None,
        )


@dataclass(frozen=True, slots=True)
class MeSession:
    """The session that carried the call, as the API repeats it — its token is held by the client, not by this
    model"""

    sessionStartAt: int
    sessionEndAt: int
    rememberMe: bool
    data: Any
    """Opaque: what the API kept of the sign-in"""

    @classmethod
    def from_dict(cls, data: Mapping[str, Any]) -> MeSession:
        return cls(
            sessionStartAt=_cast.integer(data, "sessionStartAt"),
            sessionEndAt=_cast.integer(data, "sessionEndAt"),
            rememberMe=_cast.boolean(data, "rememberMe"),
            data=_cast.raw(data, "data"),
        )


@dataclass(frozen=True, slots=True)
class Me:
    """The account of the signed-in person: everything `Account` carries, plus the organizations they work in —
    invitations awaiting an answer included —, the state of their security, and the session in use. Carries a
    `uuid`: accepted wherever a customer is expected."""

    uuid: str
    identity: Identity
    business: list[CustomerBusiness]
    """The businesses of the person, each with its KYB file"""
    organizations: list[UserOrganization]
    """Empty when the person works nowhere"""
    account: CustomerAccount
    """The same fields as `Customer.account`, with `address` reduced to `{ uuid, address }`"""
    notifications: AccountNotifications
    client: MeClient
    setup: CustomerSetup
    session: MeSession

    @classmethod
    def from_dict(cls, data: Mapping[str, Any]) -> Me:
        return cls(
            uuid=_cast.string(data, "uuid"),
            identity=Identity.from_dict(_cast.obj(data, "identity")),
            business=_cast.objects(data, "business", CustomerBusiness.from_dict),
            organizations=_cast.objects(data, "organizations", UserOrganization.from_dict),
            account=CustomerAccount.from_dict(_cast.obj(data, "account")),
            notifications=AccountNotifications.from_dict(_cast.obj(data, "notifications")),
            client=MeClient.from_dict(_cast.obj(data, "client")),
            setup=CustomerSetup.from_dict(_cast.obj(data, "setup")),
            session=MeSession.from_dict(_cast.obj(data, "session")),
        )


__all__ = ["Me", "MeClient", "MeSession", "MeTfa", "TfaMode"]
