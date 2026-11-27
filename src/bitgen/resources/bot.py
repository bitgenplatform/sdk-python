"""The technical customers the organization runs for its own account, and the modules they serve (`client.bot`)."""

from __future__ import annotations

from bitgen._http.client import HttpClient
from bitgen._support import path, reference, values
from bitgen.models import _cast
from bitgen.models.bot import Bot, BotApplication
from bitgen.models.customer import Created
from bitgen.page import Page


class BotResource:
    """A bot is an account like any other, flagged as a bot, whose funds belong to the organization: it is left out of
    the assets under management and of the customer count, it does not appear among the customers or in the journal of
    transactions, and it cannot sign in. A bot serves one or more modules, the extensions installed in the
    organization; a module is served by one bot at most.

    `list()` and `get()` answer the identity of a bot and its modules, and nothing more: the details of the account
    behind it are read through `client.customer`. Every method raises a `BitgenError` when the API answers an error or
    no HTTP answer is received; an invalid argument raises a `ValueError` (or a `TypeError`) before any request."""

    def __init__(self, http: HttpClient) -> None:
        self._http = http

    def create(self) -> Created:
        """Creates a bot in the organization — takes nothing: the platform writes the login, the name and a validated
        identity. Answers the bot, accepted by every other method of this resource."""
        return Created.from_dict(_cast.answer(self._http.post("/bot")))

    def list(
        self, *, includeClosed: bool | None = None, offset: int | None = None, limit: int | None = None
    ) -> Page[Bot]:
        """The bots of the organization, each with the modules it serves — the closed ones with `includeClosed`"""
        query = {
            "includeClosed": values.optional_bool(includeClosed, "includeClosed"),
            "offset": values.optional_int(offset, "offset"),
            "limit": values.optional_int(limit, "limit"),
        }
        return Page.from_dict(_cast.answer(self._http.get("/bot", query)), Bot.from_dict)

    def get(self, bot: str | Bot | Created) -> Bot:
        """One bot, by uuid or by model — a closed bot stays readable; the same fields as `list()`"""
        return Bot.from_dict(_cast.answer(self._http.get(f"/bot/{_bot(bot)}")))

    def assign(self, bot: str | Bot | Created, module: str | BotApplication) -> None:
        """Attaches the bot to a module. A module is served by one bot at most; the same bot again changes nothing."""
        self._http.patch(f"/bot/{_bot(bot)}/assign/{_module(module)}")

    def detach(self, bot: str | Bot | Created, module: str | BotApplication) -> None:
        """Detaches the bot from a module — a module it does not serve changes nothing"""
        self._http.delete(f"/bot/{_bot(bot)}/assign/{_module(module)}")

    def modules(self, bot: str | Bot | Created) -> Page[BotApplication]:
        """The modules this bot serves — not paginated: `count` is the length of the list"""
        answer = self._http.get(f"/bot/{_bot(bot)}/assign")
        return Page.from_dict(_cast.answer(answer), BotApplication.from_dict)

    def close(self, bot: str | Bot | Created) -> None:
        """Closes the bot. It must serve no module and hold no open position."""
        self._http.delete(f"/bot/{_bot(bot)}")


def _bot(bot: str | Bot | Created) -> str:
    return path.segment(reference.resolve(bot, (Bot, Created), "bot"), "bot")


def _module(module: str | BotApplication) -> str:
    return path.segment(reference.resolve(module, BotApplication, "module"), "module")
