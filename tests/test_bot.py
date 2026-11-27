"""The `bot` resource against the fake transport: exact queries, mapping of the answers, errors, refusals."""

from __future__ import annotations

import json
from typing import Any

import pytest

from bitgen import BitgenError
from bitgen._http.client import HttpClient
from bitgen.models import Bot, BotApplication, BotApplicationState, BotState, Created, ExtensionCategory, ExtensionState
from bitgen.resources.bot import BotResource
from tests.fake_transport import FakeTransport

# A realistic module of a bot (contract § 11 bis)
MODULE: dict[str, Any] = {
    "uuid": "module-1",
    "createdAt": 1701100000,
    "state": "ENABLED",
    "extension": {
        "uuid": "ext-1",
        "state": "ENABLED",
        "name": "auto-trading",
        "category": "AI",
        "label": {"fr": "IA trading bot", "en": "AI trading bot"},
    },
}

# A realistic `GET /bot/{bot}` body — the identity of the bot and its modules, nothing more
BOT: dict[str, Any] = {
    "uuid": "bot-1",
    "createdAt": 1701100000,
    "state": "ENABLED",
    "isAvailable": True,
    "login": "bot_xTsIUym8872s@org-uuid",
    "applications": [MODULE],
    "somethingNew": True,
}


@pytest.fixture
def transport() -> FakeTransport:
    return FakeTransport()


@pytest.fixture
def bot(transport: FakeTransport) -> BotResource:
    return BotResource(HttpClient(transport, "org-uuid", "k", "https://api.test", 1.0, "ua"))


def test_create_sends_no_body_and_answers_the_bot(bot: BotResource, transport: FakeTransport) -> None:
    transport.will_answer(201, json.dumps({"uuid": "bot-1"}))
    created = bot.create()
    assert (transport.last().method, transport.last().url) == ("POST", "https://api.test/bot")
    assert transport.last().body is None
    assert isinstance(created, Created)
    assert created.uuid == "bot-1"


def test_list_sends_the_exact_query_and_maps_bots(bot: BotResource, transport: FakeTransport) -> None:
    transport.will_answer(200, json.dumps({"count": 1, "items": [BOT]}))
    page = bot.list(includeClosed=True, offset=0, limit=50)
    assert (transport.last().method, transport.last().url) == (
        "GET",
        "https://api.test/bot?includeClosed=true&offset=0&limit=50",
    )
    assert page.count == 1
    assert page.items[0].uuid == "bot-1"
    transport.will_answer(200, json.dumps({"count": 1, "items": [BOT]}))
    bot.list()
    assert transport.last().url == "https://api.test/bot"
    transport.will_answer(200, json.dumps({"count": 1, "items": [BOT]}))
    bot.list(includeClosed=False)
    assert transport.last().url == "https://api.test/bot?includeClosed=false"


def test_get_maps_the_bot_and_its_modules(bot: BotResource, transport: FakeTransport) -> None:
    transport.will_answer(200, json.dumps(BOT))
    answered = bot.get("bot-1")
    assert transport.last().url == "https://api.test/bot/bot-1"
    assert isinstance(answered, Bot)
    assert (answered.uuid, answered.createdAt, answered.state) == ("bot-1", 1701100000, BotState.ENABLED)
    assert answered.isAvailable is True
    assert answered.login == "bot_xTsIUym8872s@org-uuid"

    assert len(answered.applications) == 1
    module = answered.applications[0]
    assert isinstance(module, BotApplication)
    assert (module.uuid, module.createdAt, module.state) == ("module-1", 1701100000, BotApplicationState.ENABLED)
    assert (module.extension.uuid, module.extension.state) == ("ext-1", ExtensionState.ENABLED)
    assert (module.extension.name, module.extension.category) == ("auto-trading", ExtensionCategory.AI)
    assert module.extension.label == {"fr": "IA trading bot", "en": "AI trading bot"}


def test_get_accepts_a_model_and_encodes_the_path(bot: BotResource, transport: FakeTransport) -> None:
    transport.will_answer(200, json.dumps(BOT))
    answered = bot.get("bot-1")
    transport.will_answer(200, json.dumps(BOT))
    bot.get(answered)
    assert transport.last().url == "https://api.test/bot/bot-1"
    transport.will_answer(200, json.dumps(BOT))
    bot.get(Created(uuid="bot/2"))
    assert transport.last().url == "https://api.test/bot/bot%2F2"


def test_assign_and_detach_send_the_patch_and_the_delete(bot: BotResource, transport: FakeTransport) -> None:
    transport.will_answer(200, json.dumps({"uuid": "bot-1"}))
    bot.assign("bot-1", "module-1")
    assert (transport.last().method, transport.last().url) == ("PATCH", "https://api.test/bot/bot-1/assign/module-1")
    transport.will_answer(200, json.dumps({"uuid": "bot-1"}))
    bot.detach("bot-1", "module-1")
    assert (transport.last().method, transport.last().url) == ("DELETE", "https://api.test/bot/bot-1/assign/module-1")


def test_modules_lists_them_and_is_accepted_back_by_assign(bot: BotResource, transport: FakeTransport) -> None:
    transport.will_answer(200, json.dumps({"count": 1, "items": [MODULE]}))
    page = bot.modules("bot-1")
    assert transport.last().url == "https://api.test/bot/bot-1/assign"
    assert page.count == 1
    transport.will_answer(200, json.dumps({"uuid": "bot-1"}))
    bot.assign("bot-1", page.items[0])
    assert transport.last().url == "https://api.test/bot/bot-1/assign/module-1"


def test_close_sends_the_delete(bot: BotResource, transport: FakeTransport) -> None:
    transport.will_answer(200, json.dumps({"uuid": "bot-1"}))
    bot.close("bot-1")
    assert (transport.last().method, transport.last().url) == ("DELETE", "https://api.test/bot/bot-1")


def test_an_empty_or_foreign_reference_is_refused_before_any_request(
    bot: BotResource, transport: FakeTransport
) -> None:
    for call in (
        lambda: bot.get(""),
        lambda: bot.close(""),
        lambda: bot.modules(""),
        lambda: bot.assign("", "module-1"),
    ):
        with pytest.raises(ValueError, match="bot must be a non-empty uuid"):
            call()
    with pytest.raises(ValueError, match="module must be a non-empty uuid"):
        bot.assign("bot-1", "")

    with pytest.raises(TypeError, match="bot must be a uuid string, or a Bot / Created model"):
        bot.get(BotApplication.from_dict(MODULE))  # type: ignore[arg-type]
    with pytest.raises(TypeError, match="module must be a uuid string, or a BotApplication model"):
        bot.assign("bot-1", Created(uuid="nope"))  # type: ignore[arg-type]

    assert transport.requests == []


def test_api_errors_become_a_bitgen_error(bot: BotResource, transport: FakeTransport) -> None:
    for status, code in ((404, "unknown_bot"), (412, "unable_to_delete_assigned_bot"), (426, "bots_quota_exceeded")):
        transport.will_answer(status, json.dumps({"error": True, "message": code, "code": status}))
        with pytest.raises(BitgenError) as caught:
            bot.list(includeClosed=True)
        assert (caught.value.status, caught.value.code) == (status, code)
