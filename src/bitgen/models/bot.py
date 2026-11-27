"""The models of the `bot` resource: the technical customers of the organization and the modules they serve."""

from __future__ import annotations

from collections.abc import Mapping
from dataclasses import dataclass
from typing import Any, Final

from bitgen._support.constants import ConstantsMeta
from bitgen.models import _cast


class BotState(metaclass=ConstantsMeta):
    """The states of a bot — `Bot.state` is a string"""

    ENABLED: Final = "ENABLED"
    CLOSED: Final = "CLOSED"
    FROZEN: Final = "FROZEN"

    VALUES: Final[tuple[str, ...]] = (ENABLED, CLOSED, FROZEN)
    """Every value, in the order of the contract"""


class BotApplicationState(metaclass=ConstantsMeta):
    """The states of a module a bot serves — `BotApplication.state` is a string"""

    ENABLED: Final = "ENABLED"
    PENDING: Final = "PENDING"
    SUSPENDED: Final = "SUSPENDED"

    VALUES: Final[tuple[str, ...]] = (ENABLED, PENDING, SUSPENDED)
    """Every value, in the order of the contract"""


class ExtensionState(metaclass=ConstantsMeta):
    """The states of an extension — `BotExtension.state` is a string"""

    ENABLED: Final = "ENABLED"
    DISABLED: Final = "DISABLED"

    VALUES: Final[tuple[str, ...]] = (ENABLED, DISABLED)
    """Every value, in the order of the contract"""


class ExtensionCategory(metaclass=ConstantsMeta):
    """The categories of an extension — `BotExtension.category` is a string"""

    AI: Final = "AI"
    CGP: Final = "CGP"
    MISC: Final = "MISC"

    VALUES: Final[tuple[str, ...]] = (AI, CGP, MISC)
    """Every value, in the order of the contract"""


@dataclass(frozen=True, slots=True)
class BotExtension:
    """The extension a module runs"""

    uuid: str
    state: str
    """`ExtensionState` lists the known values: `ENABLED`, `DISABLED`"""
    name: str
    """Technical name, e.g. `auto-trading`"""
    category: str
    """`ExtensionCategory` lists the known values: `AI`, `CGP`, `MISC`"""
    label: dict[str, str]
    """Display name by language (`fr`, `en`)"""

    @classmethod
    def from_dict(cls, data: Mapping[str, Any]) -> BotExtension:
        return cls(
            uuid=_cast.string(data, "uuid"),
            state=_cast.string(data, "state"),
            name=_cast.string(data, "name"),
            category=_cast.string(data, "category"),
            label=_cast.string_map(data, "label"),
        )


@dataclass(frozen=True, slots=True)
class BotApplication:
    """A module a bot serves: an installed application of the organization and the extension it runs"""

    uuid: str
    createdAt: int
    """Epoch seconds: when the module was installed"""
    state: str
    """`BotApplicationState` lists the known values: `ENABLED`, `PENDING`, `SUSPENDED`"""
    extension: BotExtension

    @classmethod
    def from_dict(cls, data: Mapping[str, Any]) -> BotApplication:
        return cls(
            uuid=_cast.string(data, "uuid"),
            createdAt=_cast.integer(data, "createdAt"),
            state=_cast.string(data, "state"),
            extension=BotExtension.from_dict(_cast.obj(data, "extension")),
        )


@dataclass(frozen=True, slots=True)
class Bot:
    """A technical customer the organization runs for its own account: an account like any other, flagged as a bot,
    left out of the assets under management and of the customer count, absent from the customers and from the journal
    of transactions, and unable to sign in.

    `client.bot.list()` and `.get()` answer the identity of a bot and its modules, and nothing more: the details of
    the account behind it are read through `client.customer`."""

    uuid: str
    createdAt: int
    """Epoch seconds"""
    state: str
    """`BotState` lists the known values: `ENABLED`, `CLOSED`, `FROZEN`"""
    isAvailable: bool
    """`False` once the bot is closed"""
    login: str
    """`bot_<id>@<uuid of the organization>` — rewritten when the bot is closed"""
    applications: list[BotApplication]
    """The modules this bot serves, empty when it serves none"""

    @classmethod
    def from_dict(cls, data: Mapping[str, Any]) -> Bot:
        return cls(
            uuid=_cast.string(data, "uuid"),
            createdAt=_cast.integer(data, "createdAt"),
            state=_cast.string(data, "state"),
            isAvailable=_cast.boolean(data, "isAvailable"),
            login=_cast.string(data, "login"),
            applications=_cast.objects(data, "applications", BotApplication.from_dict),
        )
