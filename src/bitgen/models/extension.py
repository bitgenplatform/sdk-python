"""The extensions of the BITGEN store, and the ones an organization installed (`client.extension`)."""

from __future__ import annotations

from collections.abc import Mapping
from dataclasses import dataclass
from typing import Any, Final

from bitgen._support.constants import ConstantsMeta
from bitgen.models import _cast


class ApplicationState(metaclass=ConstantsMeta):
    """The states of an extension installed by an organization — `Application.state` is a string"""

    ENABLED: Final = "ENABLED"
    PENDING: Final = "PENDING"
    """Requested, awaiting the payment of its invoice and BITGEN's validation"""
    SUSPENDED: Final = "SUSPENDED"
    """Paused, by the organization or at the end of an unpaid period"""
    LOCKED: Final = "LOCKED"
    """Stopped by BITGEN: only BITGEN lifts it"""

    VALUES: Final[tuple[str, ...]] = (ENABLED, PENDING, SUSPENDED, LOCKED)
    """Every value, in the order of the contract"""


class ApplicationEnding(metaclass=ConstantsMeta):
    """How the end of an extension was asked — `ScheduledEnding.ending`, `Application.ending`"""

    SUSPEND: Final = "SUSPEND"
    """A pause: the extension stops, and can be taken up again"""
    CANCEL: Final = "CANCEL"
    """A cancellation"""

    VALUES: Final[tuple[str, ...]] = (SUSPEND, CANCEL)
    """Every value, in the order of the contract"""


@dataclass(frozen=True, slots=True)
class ExtensionPrice:
    """What an extension costs: a setup fee once, then an amount per cycle — per organization, or per user of its
    plan"""

    setup: float
    """Charged once, at the request"""
    amount: float
    """Charged every `cycle`"""
    cycle: str
    """`monthly`, `yearly`… — `free` for an extension that costs nothing"""
    by: str
    """`organization`, or `user`: the amount is then multiplied by the user quota of the plan"""

    @classmethod
    def from_dict(cls, data: Mapping[str, Any]) -> ExtensionPrice:
        return cls(
            setup=_cast.number(data, "setup"),
            amount=_cast.number(data, "amount"),
            cycle=_cast.string(data, "cycle"),
            by=_cast.string(data, "by"),
        )


@dataclass(frozen=True, slots=True)
class ExtensionConfig:
    """How the BITGEN interface shows an extension"""

    version: str
    url: str
    access: str
    """The page of the BITGEN interface the extension opens"""
    logo: str
    """A `data:` URI"""
    banner: str
    """A `data:` URI"""

    @classmethod
    def from_dict(cls, data: Mapping[str, Any]) -> ExtensionConfig:
        return cls(
            version=_cast.string(data, "version"),
            url=_cast.string(data, "url"),
            access=_cast.string(data, "access"),
            logo=_cast.string(data, "logo"),
            banner=_cast.string(data, "banner"),
        )


@dataclass(frozen=True, slots=True)
class Extension:
    """An extension of the BITGEN store — the disabled ones are listed too. Carries a `uuid`: accepted wherever an
    extension is expected"""

    uuid: str
    state: str
    """`ExtensionState` lists the known values: `ENABLED`, `DISABLED`"""
    name: str
    """Technical name, e.g. `auto-trading`"""
    category: str
    """`ExtensionCategory` lists the known values: `AI`, `CGP`, `MISC`"""
    label: dict[str, str]
    """Name by language (`fr`, `en`)"""
    description: dict[str, str]
    """Description by language (`fr`, `en`)"""
    config: ExtensionConfig
    price: ExtensionPrice

    @classmethod
    def from_dict(cls, data: Mapping[str, Any]) -> Extension:
        return cls(
            uuid=_cast.string(data, "uuid"),
            state=_cast.string(data, "state"),
            name=_cast.string(data, "name"),
            category=_cast.string(data, "category"),
            label=_cast.string_map(data, "label"),
            description=_cast.string_map(data, "description"),
            config=ExtensionConfig.from_dict(_cast.obj(data, "config")),
            price=ExtensionPrice.from_dict(_cast.obj(data, "price")),
        )


@dataclass(frozen=True, slots=True)
class ApplicationExtension:
    """The extension an installed application runs — the catalogue (`client.extension.list()`) names it"""

    uuid: str
    state: str
    """`ExtensionState` lists the known values: `ENABLED`, `DISABLED`"""

    @classmethod
    def from_dict(cls, data: Mapping[str, Any]) -> ApplicationExtension:
        return cls(uuid=_cast.string(data, "uuid"), state=_cast.string(data, "state"))


@dataclass(frozen=True, slots=True)
class ApplicationBot:
    """The bot that runs an installed application on behalf of the organization — read in full with `client.bot`"""

    uuid: str
    state: str
    login: str

    @classmethod
    def from_dict(cls, data: Mapping[str, Any]) -> ApplicationBot:
        return cls(
            uuid=_cast.string(data, "uuid"), state=_cast.string(data, "state"), login=_cast.string(data, "login")
        )


@dataclass(frozen=True, slots=True)
class Application:
    """An extension installed by an organization. Carries a `uuid`: accepted wherever an installed application is
    expected"""

    uuid: str
    createdAt: int
    """Epoch seconds"""
    state: str
    """One of `ApplicationState.VALUES`"""
    extension: ApplicationExtension
    bot: ApplicationBot | None
    nextPaymentAt: int | None
    """The end of the period paid — epoch seconds, `None` when nothing recurs"""
    ending: str | None
    """A pause or a cancellation asked for and not applied yet — one of `ApplicationEnding.VALUES`"""
    endingAt: int | None
    """When it applies — epoch seconds"""

    @classmethod
    def from_dict(cls, data: Mapping[str, Any]) -> Application:
        bot = _cast.nullable_obj(data, "bot")
        return cls(
            uuid=_cast.string(data, "uuid"),
            createdAt=_cast.integer(data, "createdAt"),
            state=_cast.string(data, "state"),
            extension=ApplicationExtension.from_dict(_cast.obj(data, "extension")),
            bot=None if bot is None else ApplicationBot.from_dict(bot),
            nextPaymentAt=_cast.nullable_int(data, "nextPaymentAt"),
            ending=_cast.nullable_string(data, "ending"),
            endingAt=_cast.nullable_int(data, "endingAt"),
        )


@dataclass(frozen=True, slots=True)
class ScheduledEnding:
    """A pause or a cancellation scheduled at the end of the period paid"""

    ending: str
    """One of `ApplicationEnding.VALUES`"""
    endingAt: int
    """Epoch seconds"""

    @classmethod
    def from_dict(cls, data: Mapping[str, Any]) -> ScheduledEnding:
        return cls(ending=_cast.string(data, "ending"), endingAt=_cast.integer(data, "endingAt"))


ApplicationRef = str | Application
"""An installed application as accepted by every method expecting one: its uuid, or the model"""

ExtensionRef = str | Extension
"""An extension as accepted by every method expecting one: its uuid, or the model"""
