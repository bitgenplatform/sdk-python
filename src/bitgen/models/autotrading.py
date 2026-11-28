"""The models of the `autotrading` resource: the strategies of the automated-trading module, their guard rails, their
curves and their journal.

**Every EUR amount of this resource is a string**, against the general convention — `capital`, `installment`, the
values of `guards`, `value`, `engaged`, `unrealised`, `realisedGains`, and the `amount` and `cash` of a journal line.
The numbers are the points of a curve, `performance`, `benchmark`, the `percent` of a distribution, `trades`,
`losingStreak` and `strategies`."""

from __future__ import annotations

from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from typing import Any, Final

from bitgen._support.constants import ConstantsMeta
from bitgen.models import _cast
from bitgen.models.asset import Asset, AssetRef
from bitgen.models.customer import UserSummary
from bitgen.models.history import History
from bitgen.models.organization import OrganizationSummary

StrategyAssets = Sequence[str | Asset | AssetRef]
"""The universe of a strategy, as `create()` and `update()` take it: a list — or any other sequence — of assets, each
by uuid or ISO code (`Asset.ETH`), or as an `Asset` / `AssetRef` model the SDK returns. An empty list, like no list at
all, leaves the engine the whole catalogue. A `Sequence` and not a `list`, so that a `list[str]` of ISO codes a caller
already holds is accepted as it is; a bare string is refused."""


class StrategyState(metaclass=ConstantsMeta):
    """The states of a strategy — `Strategy.state` is a string"""

    RUNNING: Final = "RUNNING"
    PAUSED: Final = "PAUSED"
    CLOSING: Final = "CLOSING"
    CLOSED: Final = "CLOSED"

    VALUES: Final[tuple[str, ...]] = (RUNNING, PAUSED, CLOSING, CLOSED)
    """Every value, in the order of the contract"""


class StrategyRisk(metaclass=ConstantsMeta):
    """Risk profile of a strategy — the four first buy and sell in real time, `DCA` buys at every due date and holds"""

    PRUDENT: Final = "PRUDENT"
    BALANCED: Final = "BALANCED"
    DYNAMIC: Final = "DYNAMIC"
    OFFENSIVE: Final = "OFFENSIVE"
    DCA: Final = "DCA"

    VALUES: Final[tuple[str, ...]] = (PRUDENT, BALANCED, DYNAMIC, OFFENSIVE, DCA)
    """Every value, in the order of the contract"""


class StrategyFrequency(metaclass=ConstantsMeta):
    """Pace of a strategy — `AUTO` is real time; a `DCA` takes a dated pace"""

    AUTO: Final = "AUTO"
    DAILY: Final = "DAILY"
    WEEKLY: Final = "WEEKLY"
    MONTHLY: Final = "MONTHLY"

    VALUES: Final[tuple[str, ...]] = (AUTO, DAILY, WEEKLY, MONTHLY)
    """Every value, in the order of the contract"""


class StrategyAllocation(metaclass=ConstantsMeta):
    """Who spreads the capital over the universe — only `AUTO` is accepted on a write"""

    AUTO: Final = "AUTO"
    MANUAL: Final = "MANUAL"

    VALUES: Final[tuple[str, ...]] = (AUTO, MANUAL)
    """Every value, in the order of the contract"""


class StrategyClosing(metaclass=ConstantsMeta):
    """What a closing does with the positions — `KEEP` delivers them to the custody wallets of the bot"""

    SELL_ALL: Final = "SELL_ALL"
    KEEP: Final = "KEEP"

    VALUES: Final[tuple[str, ...]] = (SELL_ALL, KEEP)
    """Every value, in the order of the contract"""


class StrategyNotifyMode(metaclass=ConstantsMeta):
    """Which emails the supervisor of the bot receives — a strategy stuck for want of funds is reported whatever this
    says"""

    EVERY_ORDER: Final = "EVERY_ORDER"
    THRESHOLDS: Final = "THRESHOLDS"
    DAILY: Final = "DAILY"
    NEVER: Final = "NEVER"

    VALUES: Final[tuple[str, ...]] = (EVERY_ORDER, THRESHOLDS, DAILY, NEVER)
    """Every value, in the order of the contract"""


class StrategyJournalEvent(metaclass=ConstantsMeta):
    """What a line of the journal of a strategy is — `StrategyJournalEntry.event` is a string"""

    BUY: Final = "buy"
    SELL: Final = "sell"
    GUARD: Final = "guard"
    PAUSED: Final = "paused"
    CLOSING: Final = "closing"
    CLOSED: Final = "closed"
    IDLE: Final = "idle"
    RESUMED: Final = "resumed"
    DELIVERING: Final = "delivering"
    DELIVERED: Final = "delivered"
    DUST: Final = "dust"
    FAILED: Final = "failed"

    VALUES: Final[tuple[str, ...]] = (
        BUY,
        SELL,
        GUARD,
        PAUSED,
        CLOSING,
        CLOSED,
        IDLE,
        RESUMED,
        DELIVERING,
        DELIVERED,
        DUST,
        FAILED,
    )
    """Every value, in the order of the contract"""


class StrategyExitReason(metaclass=ConstantsMeta):
    """Why a guard rail or a closing placed an order — the `reason` of an `aitrading.action` delivery, and of a
    `guard` line of the journal for its three first values, `None` when the engine decided"""

    STOP_LOSS: Final = "stop_loss"
    TAKE_PROFIT: Final = "take_profit"
    TRAILING_STOP: Final = "trailing_stop"
    CLOSED: Final = "closed"

    VALUES: Final[tuple[str, ...]] = (STOP_LOSS, TAKE_PROFIT, TRAILING_STOP, CLOSED)
    """Every value, in the order of the contract"""


class StrategyIdleReason(metaclass=ConstantsMeta):
    """Why a strategy is resting — `Strategy.idleReason`, `None` when it runs normally"""

    ORGANIZATION_DISABLED: Final = "organization_disabled"
    EXTENSION_UNAVAILABLE: Final = "extension_unavailable"
    BOT_UNAVAILABLE: Final = "bot_unavailable"

    VALUES: Final[tuple[str, ...]] = (ORGANIZATION_DISABLED, EXTENSION_UNAVAILABLE, BOT_UNAVAILABLE)
    """Every value, in the order of the contract"""


@dataclass(frozen=True, slots=True)
class StrategyGuards:
    """The guard rails of a strategy, switch by switch, with the value each one uses. The platform applies them without
    ever asking the engine: the three first sell a position, `autoPause` pauses the strategy, and `orderLimits` bounds
    the purchases — a sale is bounded by the sale minimum of the platform.

    Percentages and EUR amounts are strings."""

    stopLoss: bool
    stopLossPercent: str
    """Fall from the cost that sells, as a percentage"""
    takeProfit: bool
    takeProfitPercent: str
    """Gain over the cost that sells, as a percentage"""
    trailingStop: bool
    trailingStopPercent: str
    """Fall under the highest point that sells, as a percentage"""
    orderLimits: bool
    maxOrderPercent: str
    """Largest purchase, as a percentage of the ceiling"""
    minOrderAmount: str
    """Floor of a purchase, in EUR"""
    autoPause: bool
    autoPauseLoss: str
    """Daily loss that pauses, as a percentage of the ceiling"""
    autoPauseStreak: str
    """Losing sales in a row that pauses"""

    @classmethod
    def from_dict(cls, data: Mapping[str, Any]) -> StrategyGuards:
        return cls(
            stopLoss=_cast.boolean(data, "stopLoss"),
            stopLossPercent=_cast.string(data, "stopLossPercent"),
            takeProfit=_cast.boolean(data, "takeProfit"),
            takeProfitPercent=_cast.string(data, "takeProfitPercent"),
            trailingStop=_cast.boolean(data, "trailingStop"),
            trailingStopPercent=_cast.string(data, "trailingStopPercent"),
            orderLimits=_cast.boolean(data, "orderLimits"),
            maxOrderPercent=_cast.string(data, "maxOrderPercent"),
            minOrderAmount=_cast.string(data, "minOrderAmount"),
            autoPause=_cast.boolean(data, "autoPause"),
            autoPauseLoss=_cast.string(data, "autoPauseLoss"),
            autoPauseStreak=_cast.string(data, "autoPauseStreak"),
        )


@dataclass(frozen=True, slots=True)
class Strategy:
    """A strategy of the automated-trading module: the frame the organization sets, the state it is in, and its figures
    of the moment. The organization does not describe the orders to place — the engine decides on its own when to buy
    and when to sell, and the decision itself stays closed.

    **Every EUR amount is a string**: `capital`, `installment`, the values of `guards`, `realisedGains`, `engaged`.
    The numbers are `losingStreak` and `trades`."""

    uuid: str
    updatedAt: int
    """Epoch seconds — follows the frame: a change of `state` leaves it as it is"""
    createdAt: int
    """Epoch seconds"""
    state: str
    """`StrategyState` lists the known values: `RUNNING`, `PAUSED`, `CLOSING`, `CLOSED`"""
    organization: OrganizationSummary
    """The organization that owns the strategy — its `hub` is never given here"""
    bot: UserSummary
    """The bot that holds the funds"""
    name: str
    assets: list[str]
    """The universe, as ISO codes — empty when the engine picks in the whole catalogue"""
    capital: str
    """Ceiling of the strategy, in EUR: never gone past, whatever the balance of the bot"""
    installment: str | None
    """Amount of one due date, in EUR — `None` outside `DCA`"""
    allocation: str
    """`StrategyAllocation` lists the known values: `AUTO`, `MANUAL`"""
    allocations: dict[str, str]
    """The weights of the universe — empty while the bot spreads the capital itself"""
    reinvest: bool
    """Whether the gains go back to work"""
    risk: str
    """`StrategyRisk` lists the known values: `PRUDENT`, `BALANCED`, `DYNAMIC`, `OFFENSIVE`, `DCA`"""
    frequency: str
    """`StrategyFrequency` lists the known values: `AUTO`, `DAILY`, `WEEKLY`, `MONTHLY`"""
    endDate: int | None
    """Last day of the strategy, epoch seconds — `None` when it has none"""
    closing: str
    """`StrategyClosing` lists the known values: `SELL_ALL`, `KEEP`"""
    guards: StrategyGuards
    notifyMode: str
    """`StrategyNotifyMode` lists the known values: `EVERY_ORDER`, `THRESHOLDS`, `DAILY`, `NEVER`"""
    closedAt: int | None
    """Epoch seconds — `None` while the strategy is open"""
    nextRunAt: int | None
    """When its next pass is due, epoch seconds"""
    idleReason: str | None
    """`StrategyIdleReason` lists the known values — `None` when the strategy runs normally"""
    losingStreak: int
    """Losing sales in a row, reset by a winning sale and by a resume"""
    realisedGains: str
    """Gains of the sales already settled, in EUR, losses included: negative when the strategy is behind"""
    trades: int
    """Orders settled since the strategy started"""
    engaged: str
    """Cost of the positions it holds, in EUR: this is what compares to `capital`"""

    @classmethod
    def from_dict(cls, data: Mapping[str, Any]) -> Strategy:
        return cls(
            uuid=_cast.string(data, "uuid"),
            updatedAt=_cast.integer(data, "updatedAt"),
            createdAt=_cast.integer(data, "createdAt"),
            state=_cast.string(data, "state"),
            organization=OrganizationSummary.from_dict(_cast.obj(data, "organization")),
            bot=UserSummary.from_dict(_cast.obj(data, "bot")),
            name=_cast.string(data, "name"),
            assets=_cast.strings(data, "assets"),
            capital=_cast.string(data, "capital"),
            installment=_cast.nullable_string(data, "installment"),
            allocation=_cast.string(data, "allocation"),
            allocations=_cast.string_map(data, "allocations"),
            reinvest=_cast.boolean(data, "reinvest"),
            risk=_cast.string(data, "risk"),
            frequency=_cast.string(data, "frequency"),
            endDate=_cast.nullable_int(data, "endDate"),
            closing=_cast.string(data, "closing"),
            guards=StrategyGuards.from_dict(_cast.obj(data, "guards")),
            notifyMode=_cast.string(data, "notifyMode"),
            closedAt=_cast.nullable_int(data, "closedAt"),
            nextRunAt=_cast.nullable_int(data, "nextRunAt"),
            idleReason=_cast.nullable_string(data, "idleReason"),
            losingStreak=_cast.integer(data, "losingStreak"),
            realisedGains=_cast.string(data, "realisedGains"),
            trades=_cast.integer(data, "trades"),
            engaged=_cast.string(data, "engaged"),
        )


@dataclass(frozen=True, slots=True)
class StrategyRatios:
    """One percentage per window of a `History`: `d` over the last 24 hours, `w` 7 days, `m` 30 days, `y` a year, `all`
    since the strategy was created. `None` when the window has no base to compute on."""

    d: float | None
    w: float | None
    m: float | None
    y: float | None
    all: float | None

    @classmethod
    def from_dict(cls, data: Mapping[str, Any]) -> StrategyRatios:
        return cls(
            d=_cast.nullable_number(data, "d"),
            w=_cast.nullable_number(data, "w"),
            m=_cast.nullable_number(data, "m"),
            y=_cast.nullable_number(data, "y"),
            all=_cast.nullable_number(data, "all"),
        )


@dataclass(frozen=True, slots=True)
class StrategyDistribution:
    """The weight of one asset of the universe of a strategy. The shares come the largest first, an asset with
    nothing in it last at zero; they add up to 100 as soon as a position is worth something, and are all zero when
    the strategy holds nothing."""

    asset: str
    """ISO code of the asset"""
    amount: str
    """What it is worth, in EUR"""
    percent: float
    """Its share of the whole"""

    @classmethod
    def from_dict(cls, data: Mapping[str, Any]) -> StrategyDistribution:
        return cls(
            asset=_cast.string(data, "asset"),
            amount=_cast.string(data, "amount"),
            percent=_cast.number(data, "percent"),
        )


@dataclass(frozen=True, slots=True)
class StrategyHistory:
    """The curve of a strategy, its performance, the same window on BTC to compare against, and the figures of the
    moment. The curve is refreshed at most every five minutes; the previous one is served when it cannot be rebuilt."""

    history: History
    """Value of the positions over time — each curve starts when the strategy was created"""
    performance: StrategyRatios
    """Return over each window: it accounts for what went in and out, so a purchase does not read as a gain"""
    benchmark: StrategyRatios
    """Move of BTC over the same windows"""
    value: str
    """What the positions are worth now, in EUR: an asset with no price of its own is left out"""
    engaged: str
    """Cost of the positions, in EUR — the figure that compares to the ceiling"""
    unrealised: str
    """`value` less the cost of the priced positions"""
    realisedGains: str
    trades: int
    distribution: list[StrategyDistribution]
    """The weight of each asset of the universe, the largest first"""

    @classmethod
    def from_dict(cls, data: Mapping[str, Any]) -> StrategyHistory:
        return cls(
            history=History.from_dict(_cast.obj(data, "history")),
            performance=StrategyRatios.from_dict(_cast.obj(data, "performance")),
            benchmark=StrategyRatios.from_dict(_cast.obj(data, "benchmark")),
            value=_cast.string(data, "value"),
            engaged=_cast.string(data, "engaged"),
            unrealised=_cast.string(data, "unrealised"),
            realisedGains=_cast.string(data, "realisedGains"),
            trades=_cast.integer(data, "trades"),
            distribution=_cast.objects(data, "distribution", StrategyDistribution.from_dict),
        )


@dataclass(frozen=True, slots=True)
class StrategyJournalEntry:
    """One line of what a strategy did. Every line about an asset carries the position held **after** the operation;
    the lines that only say what the strategy became — a pause, a rest, a closing — carry no quantity. A sale fired by
    a guard rail writes two lines for the same order: the `guard`, which carries the reason, and the `sell`, which
    carries the amounts — both carry the order."""

    date: int | None
    """Epoch seconds"""
    event: str | None
    """`StrategyJournalEvent` lists the known values"""
    reason: str | None
    """What the line is about, when it has one: an exit reason on a `guard` (`StrategyExitReason`), `daily_loss` or
    `losing_streak` on a `paused`, `end_date` or `capital_consumed` on a `closing`, the closing mode on a `closed`
    (`StrategyClosing`), an idle reason on an `idle` (`StrategyIdleReason`), and `order_refused`,
    `sale_not_executed`, `buy_not_converted`, `insufficient_funds` or `daily_buy_limit_exceeded` on a `failed`"""
    asset: str | None
    """ISO code of the asset of the line"""
    amount: str | None
    """EUR for a `buy`, asset units for a `sell`"""
    quantity: str | None
    """Position held in that asset after the operation"""
    cash: str | None
    """Money of the settlement, in EUR: what a purchase cost, what a sale brought in"""
    order: str | None
    """The order behind the line, read through `client.trading` — `None` on a line that has no order"""

    @classmethod
    def from_dict(cls, data: Mapping[str, Any]) -> StrategyJournalEntry:
        return cls(
            date=_cast.nullable_int(data, "date"),
            event=_cast.nullable_string(data, "event"),
            reason=_cast.nullable_string(data, "reason"),
            asset=_cast.nullable_string(data, "asset"),
            amount=_cast.nullable_string(data, "amount"),
            quantity=_cast.nullable_string(data, "quantity"),
            cash=_cast.nullable_string(data, "cash"),
            order=_cast.nullable_string(data, "order"),
        )


@dataclass(frozen=True, slots=True)
class AutotradingPortfolio:
    """Every strategy of the organization that is not `CLOSED`, as one position: the same curves, and the totals. With
    no live strategy, `strategies` is `0`, the totals are `"0.00"` and the curves are flat at zero."""

    history: History
    performance: StrategyRatios
    benchmark: StrategyRatios
    strategies: int
    """How many strategies the totals cover"""
    value: str
    """The sum of the values of the strategies, in EUR"""
    engaged: str
    unrealised: str
    realisedGains: str

    @classmethod
    def from_dict(cls, data: Mapping[str, Any]) -> AutotradingPortfolio:
        return cls(
            history=History.from_dict(_cast.obj(data, "history")),
            performance=StrategyRatios.from_dict(_cast.obj(data, "performance")),
            benchmark=StrategyRatios.from_dict(_cast.obj(data, "benchmark")),
            strategies=_cast.integer(data, "strategies"),
            value=_cast.string(data, "value"),
            engaged=_cast.string(data, "engaged"),
            unrealised=_cast.string(data, "unrealised"),
            realisedGains=_cast.string(data, "realisedGains"),
        )
