"""The automated-trading module: the strategies the organization runs for its own account (`client.autotrading`)."""

from __future__ import annotations

from collections.abc import Sequence
from decimal import Decimal
from typing import Any

from bitgen._http.client import HttpClient
from bitgen._support import amount as amount_
from bitgen._support import asset_id, path, reference, values
from bitgen.models import _cast
from bitgen.models.autotrading import (
    AutotradingPortfolio,
    Strategy,
    StrategyAllocation,
    StrategyAssets,
    StrategyClosing,
    StrategyFrequency,
    StrategyHistory,
    StrategyJournalEntry,
    StrategyNotifyMode,
    StrategyRisk,
)
from bitgen.models.customer import Created
from bitgen.page import Page

_STRATEGY = "/extension/autotrading/strategy"


class AutotradingResource:
    """The module the organization installs to invest for its own account. The organization does not describe the
    orders to place: it sets a frame — a strategy — and the engine decides on its own when to buy and when to sell.
    The decision itself stays closed: no signal and no rationale is exposed.

    The bot assigned to the module holds the funds: its EUR account pays for the purchases (`client.bot`,
    `client.bank`). `create()` and `update()` need the module installed, enabled and served by a bot; the reads and
    `pause()` / `resume()` / `close()` answer whatever the state of the module, so a strategy can always be read and
    closed.

    **Every EUR amount of this resource is a string**, in and out. On a write a number is accepted and sent as a
    decimal string, as everywhere in the SDK. Every method raises a `BitgenError` when the API answers an error or no
    HTTP answer is received; an invalid argument raises a `ValueError` (or a `TypeError`) before any request."""

    def __init__(self, http: HttpClient) -> None:
        self._http = http

    def create(
        self,
        name: str,
        capital: str | int | float | Decimal,
        risk: str,
        frequency: str,
        *,
        assets: StrategyAssets | None = None,
        installment: str | int | float | Decimal | None = None,
        endDate: str | None = None,
        allocation: str | None = None,
        reinvest: bool | None = None,
        closing: str | None = None,
        notifyMode: str | None = None,
        stopLoss: bool | None = None,
        stopLossPercent: str | int | float | Decimal | None = None,
        takeProfit: bool | None = None,
        takeProfitPercent: str | int | float | Decimal | None = None,
        trailingStop: bool | None = None,
        trailingStopPercent: str | int | float | Decimal | None = None,
        orderLimits: bool | None = None,
        maxOrderPercent: str | int | float | Decimal | None = None,
        minOrderAmount: str | int | float | Decimal | None = None,
        autoPause: bool | None = None,
        autoPauseLoss: str | int | float | Decimal | None = None,
        autoPauseStreak: str | int | float | Decimal | None = None,
    ) -> Created:
        """Creates a `RUNNING` strategy, due for its first pass straight away. `name`, `capital`, `risk` and
        `frequency` are required — and `installment` for a `DCA`; everything else has a platform default. `assets` is
        the universe, 15 at most, each asset by uuid or ISO code — absent or empty, the engine picks in the whole
        catalogue. The switches command and the values follow: `stopLossPercent` is read when `stopLoss` is `True`."""
        body = _frame(
            name=name,
            capital=capital,
            risk=risk,
            frequency=frequency,
            assets=assets,
            installment=installment,
            endDate=endDate,
            allocation=allocation,
            reinvest=reinvest,
            closing=closing,
            notifyMode=notifyMode,
            stopLoss=stopLoss,
            stopLossPercent=stopLossPercent,
            takeProfit=takeProfit,
            takeProfitPercent=takeProfitPercent,
            trailingStop=trailingStop,
            trailingStopPercent=trailingStopPercent,
            orderLimits=orderLimits,
            maxOrderPercent=maxOrderPercent,
            minOrderAmount=minOrderAmount,
            autoPause=autoPause,
            autoPauseLoss=autoPauseLoss,
            autoPauseStreak=autoPauseStreak,
        )
        return Created.from_dict(_cast.answer(self._http.post(_STRATEGY, body)))

    def list(
        self, *, includeClosed: bool | None = None, offset: int | None = None, limit: int | None = None
    ) -> Page[Strategy]:
        """The strategies of the organization, the most recent first — the closed ones with `includeClosed`"""
        query = {
            "includeClosed": values.optional_bool(includeClosed, "includeClosed"),
            "offset": values.optional_int(offset, "offset"),
            "limit": values.optional_int(limit, "limit"),
        }
        answer = self._http.get("/extension/autotrading/strategies", query)
        return Page.from_dict(_cast.answer(answer), Strategy.from_dict)

    def get(self, strategy: str | Strategy | Created) -> Strategy:
        """One strategy, by uuid or by model"""
        return Strategy.from_dict(_cast.answer(self._http.get(f"{_STRATEGY}/{_strategy(strategy)}")))

    def update(
        self,
        strategy: str | Strategy | Created,
        name: str,
        capital: str | int | float | Decimal,
        risk: str,
        frequency: str,
        *,
        assets: StrategyAssets | None = None,
        installment: str | int | float | Decimal | None = None,
        endDate: str | None = None,
        allocation: str | None = None,
        reinvest: bool | None = None,
        closing: str | None = None,
        notifyMode: str | None = None,
        stopLoss: bool | None = None,
        stopLossPercent: str | int | float | Decimal | None = None,
        takeProfit: bool | None = None,
        takeProfitPercent: str | int | float | Decimal | None = None,
        trailingStop: bool | None = None,
        trailingStopPercent: str | int | float | Decimal | None = None,
        orderLimits: bool | None = None,
        maxOrderPercent: str | int | float | Decimal | None = None,
        minOrderAmount: str | int | float | Decimal | None = None,
        autoPause: bool | None = None,
        autoPauseLoss: str | int | float | Decimal | None = None,
        autoPauseStreak: str | int | float | Decimal | None = None,
    ) -> None:
        """Replaces the frame of the strategy, field for field: send the whole frame every time — a call without
        `assets` puts the strategy back on the whole catalogue, one without `stopLoss` switches the stop loss off"""
        body = _frame(
            name=name,
            capital=capital,
            risk=risk,
            frequency=frequency,
            assets=assets,
            installment=installment,
            endDate=endDate,
            allocation=allocation,
            reinvest=reinvest,
            closing=closing,
            notifyMode=notifyMode,
            stopLoss=stopLoss,
            stopLossPercent=stopLossPercent,
            takeProfit=takeProfit,
            takeProfitPercent=takeProfitPercent,
            trailingStop=trailingStop,
            trailingStopPercent=trailingStopPercent,
            orderLimits=orderLimits,
            maxOrderPercent=maxOrderPercent,
            minOrderAmount=minOrderAmount,
            autoPause=autoPause,
            autoPauseLoss=autoPauseLoss,
            autoPauseStreak=autoPauseStreak,
        )
        self._http.put(f"{_STRATEGY}/{_strategy(strategy)}", body)

    def pause(self, strategy: str | Strategy | Created) -> None:
        """Stops the passes and leaves the positions as they are — the state the strategy already has changes
        nothing"""
        self._transition(strategy, "PAUSE")

    def resume(self, strategy: str | Strategy | Created) -> None:
        """Starts the passes again and clears what had paused the strategy: its losing run and its mark of the day"""
        self._transition(strategy, "RESUME")

    def close(self, strategy: str | Strategy | Created) -> None:
        """Closes the strategy: it settles position by position, following its closing mode, then reaches `CLOSED` on
        its own"""
        self._transition(strategy, "CLOSE")

    def history(self, strategy: str | Strategy | Created) -> StrategyHistory:
        """The curve of the strategy, its performance, the same window on BTC, and the figures of the moment"""
        answer = self._http.get(f"{_STRATEGY}/{_strategy(strategy)}/history")
        return StrategyHistory.from_dict(_cast.answer(answer))

    def journal(
        self, strategy: str | Strategy | Created, *, offset: int | None = None, limit: int | None = None
    ) -> Page[StrategyJournalEntry]:
        """What the strategy did, the most recent first — paginated inside a window of ten thousand lines"""
        query = {
            "offset": values.optional_int(offset, "offset"),
            "limit": values.optional_int(limit, "limit"),
        }
        answer = self._http.get(f"{_STRATEGY}/{_strategy(strategy)}/journal", query)
        return Page.from_dict(_cast.answer(answer), StrategyJournalEntry.from_dict)

    def portfolio(self) -> AutotradingPortfolio:
        """Every strategy of the organization that is not `CLOSED`, as one position: the same curves, and the totals"""
        answer = self._http.get("/extension/autotrading/portfolio")
        return AutotradingPortfolio.from_dict(_cast.answer(answer))

    def _transition(self, strategy: str | Strategy | Created, action: str) -> None:
        """`PAUSE`, `RESUME` or `CLOSE` — the API answers an empty list, which carries nothing to read"""
        self._http.patch(f"{_STRATEGY}/{_strategy(strategy)}", {"action": action})


def _frame(
    *,
    name: str,
    capital: str | int | float | Decimal,
    risk: str,
    frequency: str,
    assets: StrategyAssets | None,
    installment: str | int | float | Decimal | None,
    endDate: str | None,
    allocation: str | None,
    reinvest: bool | None,
    closing: str | None,
    notifyMode: str | None,
    stopLoss: bool | None,
    stopLossPercent: str | int | float | Decimal | None,
    takeProfit: bool | None,
    takeProfitPercent: str | int | float | Decimal | None,
    trailingStop: bool | None,
    trailingStopPercent: str | int | float | Decimal | None,
    orderLimits: bool | None,
    maxOrderPercent: str | int | float | Decimal | None,
    minOrderAmount: str | int | float | Decimal | None,
    autoPause: bool | None,
    autoPauseLoss: str | int | float | Decimal | None,
    autoPauseStreak: str | int | float | Decimal | None,
) -> dict[str, Any]:
    """The frame as the API reads it: enumerated values checked, amounts and percentages as strings, assets by uuid or
    ISO code. Only the four first fields are required; the switches command their values. Keyword-only: every caller
    names what it sends, so two fields of the same type cannot change places."""
    return _compact(
        {
            "name": values.string(name, "name"),
            "capital": amount_.normalize(capital),
            "risk": values.ensure(risk, StrategyRisk.VALUES, "risk"),
            "frequency": values.ensure(frequency, StrategyFrequency.VALUES, "frequency"),
            # An explicit empty list is sent as is: the API reads it, like an absent one, as the whole catalogue
            "assets": None if assets is None else _universe(assets),
            "installment": _amount(installment),
            "endDate": values.optional_string(endDate, "endDate"),
            # Only `AUTO` is accepted: the bot alone spreads the capital over the universe
            "allocation": values.optional_choice(allocation, (StrategyAllocation.AUTO,), "allocation"),
            "reinvest": values.optional_bool(reinvest, "reinvest"),
            "closing": values.optional_choice(closing, StrategyClosing.VALUES, "closing"),
            "notifyMode": values.optional_choice(notifyMode, StrategyNotifyMode.VALUES, "notifyMode"),
            "stopLoss": values.optional_bool(stopLoss, "stopLoss"),
            "stopLossPercent": _amount(stopLossPercent),
            "takeProfit": values.optional_bool(takeProfit, "takeProfit"),
            "takeProfitPercent": _amount(takeProfitPercent),
            "trailingStop": values.optional_bool(trailingStop, "trailingStop"),
            "trailingStopPercent": _amount(trailingStopPercent),
            "orderLimits": values.optional_bool(orderLimits, "orderLimits"),
            "maxOrderPercent": _amount(maxOrderPercent),
            "minOrderAmount": _amount(minOrderAmount),
            "autoPause": values.optional_bool(autoPause, "autoPause"),
            "autoPauseLoss": _amount(autoPauseLoss),
            "autoPauseStreak": _amount(autoPauseStreak),
        }
    )


def _universe(assets: object) -> list[str]:
    """The universe as the API reads it. A string is a sequence of characters, so it is refused here by name: it would
    otherwise reach the API as one asset per letter."""
    if isinstance(assets, str | bytes | bytearray) or not isinstance(assets, Sequence):
        raise TypeError("assets must be a list of assets, each a uuid or an ISO code, or an Asset / AssetRef model")
    return [asset_id.resolve(asset) for asset in assets]


def _amount(value: str | int | float | Decimal | None) -> str | None:
    """`None` (not sent) or the amount as the API reads it"""
    return None if value is None else amount_.normalize(value)


def _strategy(strategy: str | Strategy | Created) -> str:
    return path.segment(reference.resolve(strategy, (Strategy, Created), "strategy"), "strategy")


def _compact(entries: dict[str, Any]) -> dict[str, Any]:
    """The entries that were given: a `None` value is not sent — an empty list and a `False` are"""
    return {key: value for key, value in entries.items() if value is not None}
