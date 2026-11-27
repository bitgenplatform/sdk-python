"""The `autotrading` resource against the fake transport: exact queries and bodies, mapping of the answers, errors,
refusals. Every EUR amount of this resource travels as a string, in and out."""

from __future__ import annotations

import json
from collections.abc import Callable
from decimal import Decimal
from typing import Any

import pytest

from bitgen import BitgenError
from bitgen._http.client import HttpClient
from bitgen.models import (
    AssetRef,
    AutotradingPortfolio,
    Created,
    Strategy,
    StrategyAllocation,
    StrategyClosing,
    StrategyExitReason,
    StrategyFrequency,
    StrategyIdleReason,
    StrategyJournalEvent,
    StrategyNotifyMode,
    StrategyRisk,
    StrategyState,
)
from bitgen.resources.autotrading import AutotradingResource
from tests.fake_transport import FakeTransport

GUARDS: dict[str, Any] = {
    "stopLoss": True,
    "stopLossPercent": "10",
    "takeProfit": True,
    "takeProfitPercent": "25",
    "trailingStop": False,
    "trailingStopPercent": "8",
    "orderLimits": True,
    "maxOrderPercent": "25",
    "minOrderAmount": "10",
    "autoPause": True,
    "autoPauseLoss": "5",
    "autoPauseStreak": "3",
}

# A realistic `GET /extension/autotrading/strategy/{strategy}` body (contract § 11 ter) — `allocations` is the empty
# list the API sends while the bot spreads the capital itself, and `somethingNew` a field the SDK must ignore
STRATEGY: dict[str, Any] = {
    "uuid": "strategy-1",
    "updatedAt": 1701100000,
    "createdAt": 1701000000,
    "state": "RUNNING",
    "organization": {"uuid": "org-uuid", "state": "ENABLED", "name": "ACME"},
    "bot": {
        "uuid": "bot-1",
        "state": "ENABLED",
        "login": "bot_xTsIUym8872s@org-uuid",
        "account": {"firstname": "ACME", "lastname": None, "fin": None},
    },
    "name": "Large cap momentum",
    "assets": ["BTC", "ETH"],
    "capital": "250.00",
    "installment": None,
    "allocation": "AUTO",
    "allocations": [],
    "reinvest": True,
    "risk": "DYNAMIC",
    "frequency": "AUTO",
    "endDate": None,
    "closing": "SELL_ALL",
    "guards": GUARDS,
    "notifyMode": "THRESHOLDS",
    "closedAt": None,
    "nextRunAt": 1701103600,
    "idleReason": None,
    "losingStreak": 0,
    "realisedGains": "4.20",
    "trades": 3,
    "engaged": "150.00",
    "somethingNew": True,
}

HISTORY: dict[str, Any] = {
    "history": {
        "d": [[1701096400, 150.0], [1701100000, 162.81]],
        "w": [[1700500000, 120.0]],
        "m": [[1699000000, 100.0]],
        "y": [],
        "all": [[1701000000, 100.0], [1701100000, 162.81]],
    },
    "performance": {"d": 1.16, "w": 4.2, "m": 8.5, "y": None, "all": 8.54},
    "benchmark": {"d": -0.4, "w": 2.1, "m": 5.0, "y": None, "all": None},
    "value": "162.81",
    "engaged": "150.00",
    "unrealised": "12.81",
    "realisedGains": "4.20",
    "trades": 3,
    "distribution": [
        {"asset": "ETH", "amount": "101.58", "percent": 62.39},
        {"asset": "BTC", "amount": "61.23", "percent": 37.61},
    ],
}

JOURNAL: list[dict[str, Any]] = [
    {
        "date": 1701100000,
        "event": "sell",
        "reason": None,
        "asset": "BTC",
        "amount": "0.0004",
        "quantity": "0",
        "cash": "24.80",
        "order": "order-2",
    },
    {
        "date": 1701099999,
        "event": "guard",
        "reason": "trailing_stop",
        "asset": "BTC",
        "amount": None,
        "quantity": None,
        "cash": None,
        "order": "order-2",
    },
    {
        "date": 1701000000,
        "event": "idle",
        "reason": "bot_unavailable",
        "asset": None,
        "amount": None,
        "quantity": None,
        "cash": None,
        "order": None,
    },
]

PORTFOLIO: dict[str, Any] = {
    "history": {"d": [[1701100000, 162.81]], "w": [], "m": [], "y": [], "all": [[1701100000, 162.81]]},
    "performance": {"d": 1.16, "w": None, "m": None, "y": None, "all": 8.54},
    "benchmark": {"d": -0.4, "w": None, "m": None, "y": None, "all": None},
    "strategies": 1,
    "value": "162.81",
    "engaged": "150.00",
    "unrealised": "12.81",
    "realisedGains": "4.20",
}

# The whole frame, every value distinct so that two fields swapping places cannot pass unnoticed
FRAME: dict[str, Any] = {
    "name": "Large cap momentum",
    "capital": Decimal("250.00"),
    "risk": StrategyRisk.DYNAMIC,
    "frequency": StrategyFrequency.AUTO,
    "assets": ["btc", "eth"],
    "installment": 11,
    "endDate": "2027-01-31",
    "allocation": StrategyAllocation.AUTO,
    "reinvest": False,
    "closing": StrategyClosing.KEEP,
    "notifyMode": StrategyNotifyMode.DAILY,
    "stopLoss": True,
    "stopLossPercent": 12,
    "takeProfit": False,
    "takeProfitPercent": 13.5,
    "trailingStop": True,
    "trailingStopPercent": "14",
    "orderLimits": False,
    "maxOrderPercent": 15,
    "minOrderAmount": 16,
    "autoPause": True,
    "autoPauseLoss": 17,
    "autoPauseStreak": 18,
}

SENT: dict[str, Any] = {
    "name": "Large cap momentum",
    "capital": "250.00",
    "risk": "DYNAMIC",
    "frequency": "AUTO",
    "assets": ["btc", "eth"],
    "installment": "11",
    "endDate": "2027-01-31",
    "allocation": "AUTO",
    "reinvest": False,
    "closing": "KEEP",
    "notifyMode": "DAILY",
    "stopLoss": True,
    "stopLossPercent": "12",
    "takeProfit": False,
    "takeProfitPercent": "13.5",
    "trailingStop": True,
    "trailingStopPercent": "14",
    "orderLimits": False,
    "maxOrderPercent": "15",
    "minOrderAmount": "16",
    "autoPause": True,
    "autoPauseLoss": "17",
    "autoPauseStreak": "18",
}


@pytest.fixture
def transport() -> FakeTransport:
    return FakeTransport()


@pytest.fixture
def autotrading(transport: FakeTransport) -> AutotradingResource:
    return AutotradingResource(HttpClient(transport, "org-uuid", "k", "https://api.test", 1.0, "ua"))


def body_of(transport: FakeTransport) -> Any:
    sent = transport.last().body
    assert sent is not None
    return json.loads(sent)


def test_create_sends_the_four_required_fields_and_nothing_else(
    autotrading: AutotradingResource, transport: FakeTransport
) -> None:
    transport.will_answer(201, json.dumps({"uuid": "strategy-1"}))
    created = autotrading.create("Large cap momentum", "250.00", StrategyRisk.DCA, StrategyFrequency.WEEKLY)
    assert (transport.last().method, transport.last().url) == (
        "POST",
        "https://api.test/extension/autotrading/strategy",
    )
    assert body_of(transport) == {
        "name": "Large cap momentum",
        "capital": "250.00",
        "risk": StrategyRisk.DCA,
        "frequency": StrategyFrequency.WEEKLY,
    }
    assert isinstance(created, Created)
    assert created.uuid == "strategy-1"


def test_create_sends_every_field_in_the_slot_it_was_given(
    autotrading: AutotradingResource, transport: FakeTransport
) -> None:
    transport.will_answer(201, json.dumps({"uuid": "strategy-1"}))
    autotrading.create(
        FRAME["name"],
        FRAME["capital"],
        FRAME["risk"],
        FRAME["frequency"],
        assets=FRAME["assets"],
        installment=FRAME["installment"],
        endDate=FRAME["endDate"],
        allocation=FRAME["allocation"],
        reinvest=FRAME["reinvest"],
        closing=FRAME["closing"],
        notifyMode=FRAME["notifyMode"],
        stopLoss=FRAME["stopLoss"],
        stopLossPercent=FRAME["stopLossPercent"],
        takeProfit=FRAME["takeProfit"],
        takeProfitPercent=FRAME["takeProfitPercent"],
        trailingStop=FRAME["trailingStop"],
        trailingStopPercent=FRAME["trailingStopPercent"],
        orderLimits=FRAME["orderLimits"],
        maxOrderPercent=FRAME["maxOrderPercent"],
        minOrderAmount=FRAME["minOrderAmount"],
        autoPause=FRAME["autoPause"],
        autoPauseLoss=FRAME["autoPauseLoss"],
        autoPauseStreak=FRAME["autoPauseStreak"],
    )
    assert body_of(transport) == SENT


def test_every_switch_reaches_the_field_it_was_given(
    autotrading: AutotradingResource, transport: FakeTransport
) -> None:
    """The five guard rails and `reinvest` are booleans: the values of the frame above cannot tell two of them apart
    when they are equal, so the same call is made once more with every switch the other way round."""
    transport.will_answer(201, json.dumps({"uuid": "strategy-1"}))
    autotrading.create(
        "Large cap momentum",
        "250.00",
        StrategyRisk.DYNAMIC,
        StrategyFrequency.AUTO,
        reinvest=True,
        stopLoss=False,
        takeProfit=True,
        trailingStop=False,
        orderLimits=True,
        autoPause=False,
    )
    switches = {key: value for key, value in body_of(transport).items() if isinstance(value, bool)}
    assert switches == {
        "reinvest": True,
        "stopLoss": False,
        "takeProfit": True,
        "trailingStop": False,
        "orderLimits": True,
        "autoPause": False,
    }


def test_an_explicit_empty_universe_is_sent_as_is(autotrading: AutotradingResource, transport: FakeTransport) -> None:
    """An empty list is a choice — the whole catalogue — and must not be dropped like an absent field"""
    transport.will_answer(201, json.dumps({"uuid": "strategy-1"}))
    autotrading.create("Name", "250.00", StrategyRisk.BALANCED, StrategyFrequency.AUTO, assets=[])
    assert body_of(transport)["assets"] == []


def test_the_universe_accepts_strings_and_models(autotrading: AutotradingResource, transport: FakeTransport) -> None:
    transport.will_answer(201, json.dumps({"uuid": "strategy-1"}))
    autotrading.create(
        "Name",
        "250.00",
        StrategyRisk.BALANCED,
        StrategyFrequency.AUTO,
        assets=["btc", AssetRef(uuid="asset-eth", iso="ETH", label="Ethereum")],
    )
    assert body_of(transport)["assets"] == ["btc", "asset-eth"]


def test_the_universe_is_resolved_asset_by_asset(autotrading: AutotradingResource, transport: FakeTransport) -> None:
    """Each element goes through the asset resolver, so it is refused on the same terms as anywhere else"""
    with pytest.raises(TypeError, match="asset must be a uuid or an ISO code string"):
        autotrading.create(
            "Name",
            "250.00",
            StrategyRisk.BALANCED,
            StrategyFrequency.AUTO,
            assets=["btc", 42],  # type: ignore[list-item]
        )
    with pytest.raises(ValueError, match="asset must be a uuid or an ISO code, or a model with a non-empty uuid"):
        autotrading.create(
            "Name",
            "250.00",
            StrategyRisk.BALANCED,
            StrategyFrequency.AUTO,
            assets=[AssetRef(uuid=" ", iso="ETH", label="Ethereum")],
        )
    assert transport.requests == []


def test_a_universe_that_is_not_a_sequence_of_assets_is_refused_before_any_request(
    autotrading: AutotradingResource, transport: FakeTransport
) -> None:
    """A string is a sequence of characters: iterated, `"BTC"` would reach the API as three unknown assets. The type
    checker lets it through — `str` is a `Sequence[str]` — so the guard is what refuses it."""
    for universe in ("BTC", b"BTC", bytearray(b"BTC"), {"BTC"}, 42, {"BTC": "40"}):
        with pytest.raises(TypeError, match="assets must be a list of assets"):
            autotrading.create(
                "Name",
                "250.00",
                StrategyRisk.BALANCED,
                StrategyFrequency.AUTO,
                assets=universe,  # type: ignore[arg-type]
            )
    assert transport.requests == []


def test_a_universe_given_as_any_sequence_is_accepted(
    autotrading: AutotradingResource, transport: FakeTransport
) -> None:
    """A `list[str]` of ISO codes a caller already holds, and a tuple, are sent as they are — the type of the
    argument is a `Sequence`, which `list` being invariant would otherwise refuse"""
    codes: list[str] = ["btc", "eth"]
    transport.will_answer(201, json.dumps({"uuid": "strategy-1"}))
    autotrading.create("Name", "250.00", StrategyRisk.BALANCED, StrategyFrequency.AUTO, assets=codes)
    assert body_of(transport)["assets"] == ["btc", "eth"]
    transport.will_answer(201, json.dumps({"uuid": "strategy-1"}))
    autotrading.create("Name", "250.00", StrategyRisk.BALANCED, StrategyFrequency.AUTO, assets=("btc", "eth"))
    assert body_of(transport)["assets"] == ["btc", "eth"]


def test_an_enumerated_value_outside_its_list_is_refused_before_any_request(
    autotrading: AutotradingResource, transport: FakeTransport
) -> None:
    cases: list[tuple[Callable[[], object], str]] = [
        (lambda: autotrading.create("N", "1", "AGGRESSIVE", StrategyFrequency.AUTO), "risk must be PRUDENT"),
        (lambda: autotrading.create("N", "1", StrategyRisk.DCA, "HOURLY"), "frequency must be AUTO"),
        (
            lambda: autotrading.create(
                "N", "1", StrategyRisk.DCA, StrategyFrequency.DAILY, allocation=StrategyAllocation.MANUAL
            ),
            "allocation must be AUTO",
        ),
        (
            lambda: autotrading.create("N", "1", StrategyRisk.DCA, StrategyFrequency.DAILY, closing="SELL_SOME"),
            "closing must be SELL_ALL or KEEP",
        ),
        (
            lambda: autotrading.create("N", "1", StrategyRisk.DCA, StrategyFrequency.DAILY, notifyMode="WEEKLY"),
            "notifyMode must be EVERY_ORDER",
        ),
    ]
    for call, message in cases:
        with pytest.raises(ValueError, match=message):
            call()
    with pytest.raises(TypeError, match="reinvest must be a boolean"):
        autotrading.create("N", "1", StrategyRisk.DCA, StrategyFrequency.DAILY, reinvest="yes")  # type: ignore[arg-type]
    with pytest.raises(TypeError, match="name must be a string"):
        autotrading.create(42, "1", StrategyRisk.DCA, StrategyFrequency.DAILY)  # type: ignore[arg-type]
    assert transport.requests == []


def test_an_invalid_amount_is_refused_before_any_request(
    autotrading: AutotradingResource, transport: FakeTransport
) -> None:
    with pytest.raises(ValueError, match="amount must be a non-empty string"):
        autotrading.create("N", "", StrategyRisk.DCA, StrategyFrequency.DAILY)
    with pytest.raises(ValueError, match="amount must be a non-empty string"):
        autotrading.create("N", -1, StrategyRisk.DCA, StrategyFrequency.DAILY)
    with pytest.raises(TypeError, match="amount must be a non-empty string"):
        autotrading.create("N", True, StrategyRisk.DCA, StrategyFrequency.DAILY)
    with pytest.raises(ValueError, match="amount must be a non-empty string"):
        autotrading.create("N", "1", StrategyRisk.DCA, StrategyFrequency.DAILY, installment=" ")
    assert transport.requests == []


def test_an_unknown_value_is_never_echoed(autotrading: AutotradingResource) -> None:
    with pytest.raises(ValueError) as caught:
        autotrading.create("N", "1", "SECRET-PROFILE", StrategyFrequency.AUTO)
    assert "SECRET" not in str(caught.value)


def test_a_query_argument_of_the_wrong_type_is_refused_before_any_request(
    autotrading: AutotradingResource, transport: FakeTransport
) -> None:
    with pytest.raises(TypeError, match="includeClosed must be a boolean"):
        autotrading.list(includeClosed="yes")  # type: ignore[arg-type]
    with pytest.raises(TypeError, match="limit must be an integer"):
        autotrading.list(limit="50")  # type: ignore[arg-type]
    with pytest.raises(TypeError, match="offset must be an integer"):
        autotrading.journal("strategy-1", offset="0")  # type: ignore[arg-type]
    with pytest.raises(TypeError, match="limit must be an integer"):
        autotrading.journal("strategy-1", limit=True)
    assert transport.requests == []


def test_list_sends_the_exact_query_and_maps_strategies(
    autotrading: AutotradingResource, transport: FakeTransport
) -> None:
    transport.will_answer(200, json.dumps({"count": 1, "items": [STRATEGY]}))
    page = autotrading.list(includeClosed=True, offset=0, limit=50)
    assert (transport.last().method, transport.last().url) == (
        "GET",
        "https://api.test/extension/autotrading/strategies?includeClosed=true&offset=0&limit=50",
    )
    assert page.count == 1
    assert page.items[0].uuid == "strategy-1"
    transport.will_answer(200, json.dumps({"count": 0, "items": []}))
    autotrading.list()
    assert transport.last().url == "https://api.test/extension/autotrading/strategies"
    transport.will_answer(200, json.dumps({"count": 0, "items": []}))
    autotrading.list(includeClosed=False)
    assert transport.last().url == "https://api.test/extension/autotrading/strategies?includeClosed=false"


def test_get_maps_every_field_of_the_strategy(autotrading: AutotradingResource, transport: FakeTransport) -> None:
    transport.will_answer(200, json.dumps(STRATEGY))
    strategy = autotrading.get("strategy-1")
    assert transport.last().url == "https://api.test/extension/autotrading/strategy/strategy-1"
    assert isinstance(strategy, Strategy)
    assert (strategy.uuid, strategy.updatedAt, strategy.createdAt) == ("strategy-1", 1701100000, 1701000000)
    assert strategy.state == StrategyState.RUNNING
    assert (strategy.organization.uuid, strategy.organization.name) == ("org-uuid", "ACME")
    assert strategy.organization.hub is None
    assert (strategy.bot.uuid, strategy.bot.login) == ("bot-1", "bot_xTsIUym8872s@org-uuid")
    assert strategy.bot.account.lastname is None
    assert (strategy.name, strategy.assets) == ("Large cap momentum", ["BTC", "ETH"])
    assert (strategy.capital, strategy.engaged, strategy.realisedGains) == ("250.00", "150.00", "4.20")
    assert strategy.installment is None
    assert strategy.allocation == StrategyAllocation.AUTO
    # the API sends an empty list while the bot spreads the capital itself
    assert strategy.allocations == {}
    assert strategy.reinvest is True
    assert (strategy.risk, strategy.frequency) == (StrategyRisk.DYNAMIC, StrategyFrequency.AUTO)
    assert (strategy.endDate, strategy.closedAt, strategy.nextRunAt) == (None, None, 1701103600)
    assert strategy.closing == StrategyClosing.SELL_ALL
    assert strategy.notifyMode == StrategyNotifyMode.THRESHOLDS
    assert (strategy.idleReason, strategy.losingStreak, strategy.trades) == (None, 0, 3)
    assert (strategy.guards.stopLoss, strategy.guards.stopLossPercent) == (True, "10")
    assert (strategy.guards.trailingStop, strategy.guards.trailingStopPercent) == (False, "8")
    assert (strategy.guards.orderLimits, strategy.guards.maxOrderPercent) == (True, "25")
    assert (strategy.guards.minOrderAmount, strategy.guards.autoPauseStreak) == ("10", "3")


def test_the_weights_are_mapped_when_the_api_sends_them(
    autotrading: AutotradingResource, transport: FakeTransport
) -> None:
    transport.will_answer(200, json.dumps({**STRATEGY, "allocations": {"BTC": "40", "ETH": "60"}}))
    assert autotrading.get("strategy-1").allocations == {"BTC": "40", "ETH": "60"}
    # a weight is a percentage, and every percentage of this resource is a string: a number is read as one
    transport.will_answer(200, json.dumps({**STRATEGY, "allocations": {"BTC": 40, "ETH": 60.5}}))
    assert autotrading.get("strategy-1").allocations == {"BTC": "40", "ETH": "60.5"}


def test_a_resting_strategy_carries_its_reason(autotrading: AutotradingResource, transport: FakeTransport) -> None:
    transport.will_answer(200, json.dumps({**STRATEGY, "state": "PAUSED", "idleReason": "bot_unavailable"}))
    strategy = autotrading.get("strategy-1")
    assert (strategy.state, strategy.idleReason) == (StrategyState.PAUSED, StrategyIdleReason.BOT_UNAVAILABLE)


def test_get_accepts_a_model_and_encodes_the_path(autotrading: AutotradingResource, transport: FakeTransport) -> None:
    transport.will_answer(200, json.dumps(STRATEGY))
    strategy = autotrading.get("strategy-1")
    transport.will_answer(200, json.dumps(STRATEGY))
    autotrading.get(strategy)
    assert transport.last().url == "https://api.test/extension/autotrading/strategy/strategy-1"
    transport.will_answer(200, json.dumps(STRATEGY))
    autotrading.get(Created(uuid="strategy/2"))
    assert transport.last().url == "https://api.test/extension/autotrading/strategy/strategy%2F2"


def test_update_puts_the_frame_on_the_strategy_of_the_path(
    autotrading: AutotradingResource, transport: FakeTransport
) -> None:
    transport.will_answer(200, "[]")
    autotrading.update(
        "strategy-1",
        FRAME["name"],
        FRAME["capital"],
        FRAME["risk"],
        FRAME["frequency"],
        assets=FRAME["assets"],
        installment=FRAME["installment"],
        endDate=FRAME["endDate"],
        allocation=FRAME["allocation"],
        reinvest=FRAME["reinvest"],
        closing=FRAME["closing"],
        notifyMode=FRAME["notifyMode"],
        stopLoss=FRAME["stopLoss"],
        stopLossPercent=FRAME["stopLossPercent"],
        takeProfit=FRAME["takeProfit"],
        takeProfitPercent=FRAME["takeProfitPercent"],
        trailingStop=FRAME["trailingStop"],
        trailingStopPercent=FRAME["trailingStopPercent"],
        orderLimits=FRAME["orderLimits"],
        maxOrderPercent=FRAME["maxOrderPercent"],
        minOrderAmount=FRAME["minOrderAmount"],
        autoPause=FRAME["autoPause"],
        autoPauseLoss=FRAME["autoPauseLoss"],
        autoPauseStreak=FRAME["autoPauseStreak"],
    )
    # the call went through although the API answered an empty list: nothing of it is read
    assert (transport.last().method, transport.last().url) == (
        "PUT",
        "https://api.test/extension/autotrading/strategy/strategy-1",
    )
    assert body_of(transport) == SENT


def test_update_takes_the_strategy_by_model(autotrading: AutotradingResource, transport: FakeTransport) -> None:
    transport.will_answer(200, json.dumps(STRATEGY))
    strategy = autotrading.get("strategy-1")
    transport.will_answer(200, "[]")
    autotrading.update(strategy, "Other name", 300, StrategyRisk.PRUDENT, StrategyFrequency.AUTO)
    assert transport.last().url == "https://api.test/extension/autotrading/strategy/strategy-1"
    assert body_of(transport) == {
        "name": "Other name",
        "capital": "300",
        "risk": StrategyRisk.PRUDENT,
        "frequency": StrategyFrequency.AUTO,
    }


def test_each_transition_sends_its_own_action(autotrading: AutotradingResource, transport: FakeTransport) -> None:
    for call, action in (
        (autotrading.pause, "PAUSE"),
        (autotrading.resume, "RESUME"),
        (autotrading.close, "CLOSE"),
    ):
        transport.will_answer(200, "[]")
        call("strategy-1")
        assert (transport.last().method, transport.last().url) == (
            "PATCH",
            "https://api.test/extension/autotrading/strategy/strategy-1",
        )
        assert body_of(transport) == {"action": action}


def test_history_maps_the_curves_the_ratios_and_the_distribution(
    autotrading: AutotradingResource, transport: FakeTransport
) -> None:
    transport.will_answer(200, json.dumps(HISTORY))
    history = autotrading.history("strategy-1")
    assert transport.last().url == "https://api.test/extension/autotrading/strategy/strategy-1/history"
    assert history.history.d == [(1701096400, 150.0), (1701100000, 162.81)]
    assert history.history.y == []
    assert (history.performance.d, history.performance.all) == (1.16, 8.54)
    assert history.performance.y is None
    assert (history.benchmark.d, history.benchmark.all) == (-0.4, None)
    assert (history.value, history.engaged, history.unrealised) == ("162.81", "150.00", "12.81")
    assert (history.realisedGains, history.trades) == ("4.20", 3)
    assert [(item.asset, item.amount, item.percent) for item in history.distribution] == [
        ("ETH", "101.58", 62.39),
        ("BTC", "61.23", 37.61),
    ]


def test_journal_sends_the_query_and_maps_every_line(
    autotrading: AutotradingResource, transport: FakeTransport
) -> None:
    transport.will_answer(200, json.dumps({"count": 3, "items": JOURNAL}))
    page = autotrading.journal("strategy-1", offset=0, limit=50)
    assert transport.last().url == (
        "https://api.test/extension/autotrading/strategy/strategy-1/journal?offset=0&limit=50"
    )
    assert page.count == 3
    sale, guard, idle = page.items
    assert (sale.date, sale.event, sale.reason) == (1701100000, StrategyJournalEvent.SELL, None)
    assert (sale.asset, sale.amount, sale.quantity, sale.cash) == ("BTC", "0.0004", "0", "24.80")
    assert sale.order == "order-2"
    # the guard line and the sell line above are two lines of the same order
    assert (guard.event, guard.reason, guard.order) == (
        StrategyJournalEvent.GUARD,
        StrategyExitReason.TRAILING_STOP,
        "order-2",
    )
    assert (guard.amount, guard.quantity, guard.cash) == (None, None, None)
    assert (idle.event, idle.reason, idle.asset) == (
        StrategyJournalEvent.IDLE,
        StrategyIdleReason.BOT_UNAVAILABLE,
        None,
    )
    assert (idle.amount, idle.quantity, idle.cash) == (None, None, None)
    transport.will_answer(200, json.dumps({"count": 0, "items": []}))
    autotrading.journal("strategy-1")
    assert transport.last().url == "https://api.test/extension/autotrading/strategy/strategy-1/journal"


def test_portfolio_maps_the_totals(autotrading: AutotradingResource, transport: FakeTransport) -> None:
    transport.will_answer(200, json.dumps(PORTFOLIO))
    portfolio = autotrading.portfolio()
    assert (transport.last().method, transport.last().url) == (
        "GET",
        "https://api.test/extension/autotrading/portfolio",
    )
    assert isinstance(portfolio, AutotradingPortfolio)
    assert (portfolio.strategies, portfolio.value, portfolio.engaged) == (1, "162.81", "150.00")
    assert (portfolio.unrealised, portfolio.realisedGains) == ("12.81", "4.20")
    assert portfolio.history.all == [(1701100000, 162.81)]
    assert (portfolio.performance.d, portfolio.performance.w) == (1.16, None)
    assert portfolio.benchmark.all is None


def test_an_empty_or_foreign_reference_is_refused_before_any_request(
    autotrading: AutotradingResource, transport: FakeTransport
) -> None:
    for call in (
        lambda: autotrading.get(""),
        lambda: autotrading.history(""),
        lambda: autotrading.journal(""),
        lambda: autotrading.pause(""),
        lambda: autotrading.resume(""),
        lambda: autotrading.close(""),
        lambda: autotrading.update("", "N", "1", StrategyRisk.DCA, StrategyFrequency.DAILY),
    ):
        with pytest.raises(ValueError, match="strategy must be a non-empty uuid"):
            call()
    with pytest.raises(TypeError, match="strategy must be a uuid string, or a Strategy / Created model"):
        autotrading.get(AssetRef(uuid="asset-eth", iso="ETH", label="Ethereum"))  # type: ignore[arg-type]
    assert transport.requests == []


def test_api_errors_become_a_bitgen_error(autotrading: AutotradingResource, transport: FakeTransport) -> None:
    for status, code in (
        (403, "forbidden_permission"),
        (404, "unknown_strategy"),
        (412, "autotrading_bot_not_assigned"),
        (412, "capital_below_engaged"),
        (412, "strategy_closed"),
        (416, "invalid_capital"),
        (422, "invalid_include_closed"),
    ):
        transport.will_answer(status, json.dumps({"error": True, "message": code, "code": status}))
        with pytest.raises(BitgenError) as caught:
            autotrading.list(includeClosed=True)
        assert (caught.value.status, caught.value.code) == (status, code)
