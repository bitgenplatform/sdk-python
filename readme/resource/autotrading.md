# Automated trading

Automated trading is a module your organization installs to invest **for its own account**. Your organization does not describe the orders to place: it sets a frame — a **strategy** — and the engine decides on its own when to buy and when to sell. The decision itself stays closed: no signal, no rationale and no memory of the engine is exposed.

The bot assigned to the module holds the funds: its EUR account pays for the purchases, and its custody wallets receive the assets whenever a strategy delivers them rather than holding them on the exchange. `client.autotrading` creates strategies, reads and reconfigures them, pauses, resumes or closes them, and reads the curve, the journal and the portfolio.

A strategy runs in one of two regimes, decided by `risk`: the four real-time profiles (`PRUDENT`, `BALANCED`, `DYNAMIC`, `OFFENSIVE`) buy and sell over and over and leave the assets on the exchange of the platform; `DCA` buys one instalment at every due date, holds, and has its assets delivered to the custody wallets of the bot. Whatever the regime, `capital` is a ceiling the strategy never goes past.

**The module must be ready before a strategy can be created**: installed in your organization, enabled, and served by a bot ([Bots](bot.md)) whose EUR account is funded ([Bank accounts](bank.md)). `create` and `update` answer `412` while it is not; the reads and `pause` / `resume` / `close` answer whatever the state of the module, so a strategy can always be read and closed.

**Every EUR amount of this resource is a string**, in and out — `capital`, `installment`, the guard rail values, `value`, `engaged`, `unrealised`, `realisedGains`, and the `amount` and `cash` of a journal line. The numbers are the points of a curve, `performance`, `benchmark`, the `percent` of a distribution, `trades`, `losingStreak` and `strategies`. On a write you may pass an `int`, a `float` or a `Decimal`: the SDK sends it as a decimal string ([Amounts](../concepts.md#amounts)).

Two events tell a third party what the bot did, rather than the plumbing underneath; they are subscribed to one by one, like every other event ([Webhooks](webhooks.md)). The trading events of the platform stay silent for the orders of a bot.

| Event | When |
|---|---|
| `aitrading.setup` | The frame or the state of a strategy changed: created, reconfigured, paused, resumed, closing, closed — by a person or by its own guard rails |
| `aitrading.action` | An order was placed, with the reason when a guard rail or a closing placed it |

An `aitrading.action` fires when the order **opens**, so its outcome is read through [`client.trading`](trading.md). Its `amount` carries two units: EUR for a purchase, asset units for a sale.

Examples use `client`, a configured `BitgenClient` ([Configuration](../configuration.md)). Wherever the API expects your organization, the SDK sends the `scope` of the client.

## Methods

| Method | What it does | Returns |
|---|---|---|
| `create(...)` | Creates a strategy | `Created` |
| `list(...)` | Lists the strategies of your organization | `Page[Strategy]` |
| `get(strategy)` | Reads one strategy | `Strategy` |
| `update(strategy, ...)` | Replaces the frame of a strategy | `None` |
| `pause(strategy)` | Stops the passes | `None` |
| `resume(strategy)` | Starts them again | `None` |
| `close(strategy)` | Closes the strategy | `None` |
| `history(strategy)` | Curve, performance, benchmark, figures | `StrategyHistory` |
| `journal(strategy, ...)` | What the strategy did | `Page[StrategyJournalEntry]` |
| `portfolio()` | Every live strategy, aggregated | `AutotradingPortfolio` |

Models of this resource, under `bitgen.models`: `Strategy`, `StrategyGuards`, `StrategyHistory`, `StrategyRatios`, `StrategyDistribution`, `StrategyJournalEntry`, `AutotradingPortfolio` and the `StrategyAssets` a write takes — and the constant classes `StrategyState`, `StrategyRisk`, `StrategyFrequency`, `StrategyAllocation`, `StrategyClosing`, `StrategyNotifyMode`, `StrategyJournalEvent`, `StrategyExitReason`, `StrategyIdleReason`. The shared `Created`, `Page`, `History`, `UserSummary` and `OrganizationSummary` come from the same place.

## Create

```
client.autotrading.create(name: str, capital: str | int | float | Decimal, risk: str, frequency: str, *, assets: StrategyAssets | None = None, installment: str | int | float | Decimal | None = None, endDate: str | None = None, allocation: str | None = None, reinvest: bool | None = None, closing: str | None = None, notifyMode: str | None = None, stopLoss: bool | None = None, stopLossPercent: str | int | float | Decimal | None = None, takeProfit: bool | None = None, takeProfitPercent: str | int | float | Decimal | None = None, trailingStop: bool | None = None, trailingStopPercent: str | int | float | Decimal | None = None, orderLimits: bool | None = None, maxOrderPercent: str | int | float | Decimal | None = None, minOrderAmount: str | int | float | Decimal | None = None, autoPause: bool | None = None, autoPauseLoss: str | int | float | Decimal | None = None, autoPauseStreak: str | int | float | Decimal | None = None) -> Created
```

Creates a `RUNNING` strategy, due for its first pass straight away. `name`, `capital`, `risk` and `frequency` are required — and `installment` for a `DCA`. Everything else has a platform default.

The switches command and the values follow: `stopLossPercent` is read when `stopLoss` is `True`. A switch left off keeps the value you sent next to it when it is well formed, and the platform default otherwise.

In the table below, *amount* stands for `str | int | float | Decimal | None` ([Amounts](../concepts.md#amounts)).

| Argument | Type | Description |
|---|---|---|
| `name` | `str` | 120 characters at most |
| `capital` | `str \| int \| float \| Decimal` | Ceiling of the strategy, in EUR — above zero, two decimals at most |
| `risk` | `str` | A `StrategyRisk` value |
| `frequency` | `str` | A `StrategyFrequency` value — a `DCA` takes a dated pace, so `AUTO` is refused for it |
| `assets` | `StrategyAssets \| None` | The universe, 15 at most, each asset by uuid or ISO code, or as a model ([Assets](../concepts.md#assets)) — absent or empty, the engine picks in the whole catalogue |
| `installment` | `str \| int \| float \| Decimal \| None` | Amount of one due date, in EUR — required for a `DCA`, ignored for the other profiles |
| `endDate` | `str \| None` | Last day of the strategy, `YYYY-MM-DD` — read for a `DCA` only |
| `allocation` | `str \| None` | Only `StrategyAllocation.AUTO` is accepted: the bot alone spreads the capital over the universe |
| `reinvest` | `bool \| None` | `True` by default: the gains go back to work |
| `closing` | `str \| None` | A `StrategyClosing` value — `SELL_ALL` by default |
| `notifyMode` | `str \| None` | A `StrategyNotifyMode` value — `THRESHOLDS` by default |
| `stopLoss`, `stopLossPercent` | `bool \| None`, amount | Sells a position that falls that percentage under its cost |
| `takeProfit`, `takeProfitPercent` | `bool \| None`, amount | Sells a position that gains that percentage over its cost |
| `trailingStop`, `trailingStopPercent` | `bool \| None`, amount | Sells a position that falls that percentage under its highest point |
| `orderLimits`, `maxOrderPercent`, `minOrderAmount` | `bool \| None`, amount, amount | Bounds the **purchases**: the largest as a percentage of `capital`, the floor in EUR |
| `autoPause`, `autoPauseLoss`, `autoPauseStreak` | `bool \| None`, amount, amount | Pauses the strategy on a daily loss, as a percentage of `capital`, or on that many losing sales in a row |

```python
from bitgen.models import StrategyClosing, StrategyFrequency, StrategyNotifyMode, StrategyRisk

created = client.autotrading.create(
    "Large cap momentum",
    "250.00",
    StrategyRisk.DYNAMIC,
    StrategyFrequency.AUTO,
    assets=["BTC", "ETH"],
    reinvest=True,
    closing=StrategyClosing.SELL_ALL,
    notifyMode=StrategyNotifyMode.THRESHOLDS,
    stopLoss=True,
    stopLossPercent="10",
    takeProfit=True,
    takeProfitPercent="25",
    trailingStop=False,
    orderLimits=True,
    maxOrderPercent="25",
    minOrderAmount="10",
    autoPause=True,
    autoPauseLoss="5",
    autoPauseStreak="3",
)

print(created.uuid)  # STRATEGY_UUID
```

Returns a `Created` — its `uuid` is the strategy, and is accepted by every other method of this resource.

`assets` is a list — or any other sequence, a tuple for instance, so a `list[str]` of ISO codes you already hold is taken as it is. A **bare string is refused** with a `TypeError` before any request: iterated, it would reach the API as one asset per letter.

The guard rails are applied by the platform without ever asking the engine: `stopLoss`, `takeProfit` and `trailingStop` sell a position, `autoPause` pauses the strategy on a bad day or a losing run, and `orderLimits` bounds the **purchases** — a sale is bounded by the sale minimum of the platform, not by these two values.

Your organization is capped on the number of strategies that are not `CLOSED`: `412 strategies_limit_reached` past it.

## List

```
client.autotrading.list(*, includeClosed: bool | None = None, offset: int | None = None, limit: int | None = None) -> Page[Strategy]
```

The strategies of your organization, the most recent first.

| Argument | Type | Description |
|---|---|---|
| `includeClosed` | `bool \| None` | Also returns the `StrategyState.CLOSED` strategies — default `False` ([Query booleans](../concepts.md#query-booleans)) |
| `offset`, `limit` | `int \| None` | [Pagination](../concepts.md#pagination) |

```python
page = client.autotrading.list(limit=10)

print(page.count)  # 1
print(page.items[0].name)  # Large cap momentum
print(page.items[0].engaged)  # 150.00
```

Returns a `Page` of `Strategy` ([Get](#get)) — `count` follows `includeClosed`.

## Get

```
client.autotrading.get(strategy: str | Strategy | Created) -> Strategy
```

`strategy` is the uuid of the strategy, the `Created` of `create`, or a `Strategy` of a list. The examples use `"STRATEGY_UUID"` for that uuid.

```python
from bitgen.models import StrategyState

strategy = client.autotrading.get("STRATEGY_UUID")

print(strategy.state)  # RUNNING
print(strategy.capital)  # 250.00
print(strategy.guards.trailingStopPercent)  # 8
print(strategy.bot.login)  # bot_xTsIUym8872s@YOUR_ORGANIZATION_SCOPE

if strategy.state == StrategyState.PAUSED:
    print(strategy.idleReason)  # None when a person paused it
```

Returns a `Strategy`:

| Attribute | Description |
|---|---|
| `uuid` | The strategy |
| `updatedAt`, `createdAt` | Epoch seconds |
| `state` | `StrategyState.RUNNING`, `PAUSED`, `CLOSING` or `CLOSED` |
| `organization` | Your organization — an `OrganizationSummary`, its `hub` never given here |
| `bot` | The bot that holds the funds — a `UserSummary` ([Bots](bot.md)) |
| `name` | The name of the strategy, 120 characters at most |
| `assets` | The universe, as ISO codes — `[]` when the engine picks in the whole catalogue |
| `capital` | The ceiling, in EUR |
| `installment` | Amount of one due date, in EUR — `None` outside `DCA` |
| `allocation` | `StrategyAllocation.AUTO` or `MANUAL` |
| `allocations` | The weights of the universe, by ISO code — `{}` while the bot spreads the capital itself |
| `reinvest` | Whether the gains go back to work |
| `risk`, `frequency` | A `StrategyRisk` and a `StrategyFrequency` value |
| `endDate` | Last day of the strategy, epoch seconds — `None` when it has none |
| `closing` | `StrategyClosing.SELL_ALL` or `KEEP` |
| `guards` | The guard rails — a `StrategyGuards`: the five switches and the value each one uses, percentages and EUR amounts as strings |
| `notifyMode` | A `StrategyNotifyMode` value |
| `closedAt` | Epoch seconds — `None` while the strategy is open |
| `nextRunAt` | When its next pass is due, epoch seconds — `None` when none is planned |
| `idleReason` | A `StrategyIdleReason` value — `None` when the strategy runs normally |
| `losingStreak` | Losing sales in a row, reset by a winning sale and by a resume |
| `realisedGains` | Gains of the sales already settled, in EUR, losses included — negative when the strategy is behind |
| `trades` | Orders settled since the strategy started |
| `engaged` | Cost of the positions it holds, in EUR: this is what compares to `capital` |

`idleReason` says why a strategy is resting — its organization is disabled, the module is unavailable, or its bot cannot act — and is `None` when it runs normally. `updatedAt` follows the frame: a change of `state` leaves it as it is, so watch the `aitrading.setup` event rather than that field.

An unknown uuid, or a strategy of another organization, both answer `404 unknown_strategy`.

## Update

```
client.autotrading.update(strategy: str | Strategy | Created, name: str, capital: str | int | float | Decimal, risk: str, frequency: str, *, assets: StrategyAssets | None = None, installment: str | int | float | Decimal | None = None, endDate: str | None = None, allocation: str | None = None, reinvest: bool | None = None, closing: str | None = None, notifyMode: str | None = None, stopLoss: bool | None = None, stopLossPercent: str | int | float | Decimal | None = None, takeProfit: bool | None = None, takeProfitPercent: str | int | float | Decimal | None = None, trailingStop: bool | None = None, trailingStopPercent: str | int | float | Decimal | None = None, orderLimits: bool | None = None, maxOrderPercent: str | int | float | Decimal | None = None, minOrderAmount: str | int | float | Decimal | None = None, autoPause: bool | None = None, autoPauseLoss: str | int | float | Decimal | None = None, autoPauseStreak: str | int | float | Decimal | None = None) -> None
```

**Replaces the frame**, field for field, exactly as `create` reads it: a call without `assets` puts the strategy back on the whole catalogue, one without `stopLoss` switches the stop loss off. Send the whole frame every time — `installment` and `endDate` are the two fields that only a `DCA` reads.

```python
from bitgen.models import StrategyFrequency, StrategyRisk

client.autotrading.update(
    "STRATEGY_UUID",
    "Large cap momentum",
    "400.00",
    StrategyRisk.DYNAMIC,
    StrategyFrequency.AUTO,
    assets=["BTC", "ETH"],
    reinvest=True,
    stopLoss=True,
    stopLossPercent="8",
    takeProfit=True,
    takeProfitPercent="25",
    orderLimits=True,
    maxOrderPercent="25",
    minOrderAmount="10",
    autoPause=True,
    autoPauseLoss="5",
    autoPauseStreak="3",
)
```

Returns nothing. A failure raises a `BitgenError`.

Three refusals read the positions the strategy holds: a ceiling under what is already engaged (`412 capital_below_engaged`), an asset left out that still holds a position (`412 asset_holds_position`), and a switch between the real-time and the `DCA` regime while a position is open (`412 regime_change_forbidden`). A `CLOSING` or `CLOSED` strategy is not reconfigured. Changing `assets` clears `allocations`; changing `frequency` moves the next pass.

## Pause

```
client.autotrading.pause(strategy: str | Strategy | Created) -> None
```

Stops the passes and leaves the positions as they are.

```python
client.autotrading.pause("STRATEGY_UUID")
```

Returns nothing. Asking for the state the strategy already has does nothing. A `CLOSING` or `CLOSED` strategy answers `412 strategy_closed`, and `412 strategy_state_changed` when another transition won the race.

## Resume

```
client.autotrading.resume(strategy: str | Strategy | Created) -> None
```

Starts the passes again and clears what had paused the strategy — its losing run and its mark of the day — so the resume holds.

```python
client.autotrading.resume("STRATEGY_UUID")
```

Returns nothing. The same refusals as `pause`.

## Close

```
client.autotrading.close(strategy: str | Strategy | Created) -> None
```

Moves the strategy to `CLOSING`: it settles position by position, following `closing`, then reaches `CLOSED` on its own. A `SELL_ALL` sells everything on the exchange, a `KEEP` delivers the positions to the custody wallets of the bot ([Custody wallets](custody.md)).

```python
client.autotrading.close("STRATEGY_UUID")
```

Returns nothing. A closed strategy stays readable, one by one or with `includeClosed`, and must be `CLOSED` before its bot can be detached from the module or closed ([Bots](bot.md)).

## History

```
client.autotrading.history(strategy: str | Strategy | Created) -> StrategyHistory
```

The curve of the strategy, its performance, the same window on BTC to compare against, and the figures of the moment. The curve is refreshed at most every five minutes; the previous one is served when it cannot be rebuilt, so there is nothing to gain from asking more often.

```python
history = client.autotrading.history("STRATEGY_UUID")

print(history.value)  # 162.81
print(history.unrealised)  # 12.81
print(history.performance.d)  # 1.16
print(history.benchmark.all)  # None when the window has no base to compute on
print(history.distribution[0].asset, history.distribution[0].percent)  # ETH 62.39
```

Returns a `StrategyHistory`:

| Attribute | Description |
|---|---|
| `history` | Value of the positions over time — a `History`: `d`, `w`, `m`, `y`, `all`, each a list of `(epoch seconds, value)` starting when the strategy was created |
| `performance` | Return over each window — a `StrategyRatios`: one percentage per window, `None` when the window has no base to compute on |
| `benchmark` | Move of BTC over the same windows — a `StrategyRatios` |
| `value` | What the positions are worth now, in EUR |
| `engaged` | Cost of the positions, in EUR |
| `unrealised` | `value` less the cost of the priced positions |
| `realisedGains`, `trades` | As on the strategy |
| `distribution` | The weight of each asset of the universe, the largest first — a list of `StrategyDistribution`: `asset` (ISO code), `amount` (EUR) and `percent` |

`performance` accounts for what went in and out, so a purchase does not read as a gain. `value` leaves out an asset with no price of its own, while `engaged` stays the full cost — it is `engaged` that compares to `capital`. `distribution` carries one line per asset of the universe — an asset with nothing in it comes last at zero, and the shares add up to 100 as soon as a position is worth something, and are all zero when the strategy holds nothing.

## Journal

```
client.autotrading.journal(strategy: str | Strategy | Created, *, offset: int | None = None, limit: int | None = None) -> Page[StrategyJournalEntry]
```

What the strategy did, the most recent first: its orders, the guard rails that fired, its pauses, its closing, and what it could not do. Paginated **inside a window of ten thousand lines** — `count` stops there ([Pagination](../concepts.md#pagination)).

```python
from bitgen.models import StrategyExitReason, StrategyJournalEvent

journal = client.autotrading.journal("STRATEGY_UUID", limit=50)

for line in journal.items:
    if line.event == StrategyJournalEvent.SELL:
        print(line.asset, line.quantity, line.cash, line.order)  # BTC 0 24.80 ORDER_UUID
    if line.event == StrategyJournalEvent.GUARD and line.reason == StrategyExitReason.TRAILING_STOP:
        print(line.asset, line.order)  # BTC ORDER_UUID — the same order as the sale above
```

Returns a `Page` of `StrategyJournalEntry`: `date` (epoch seconds), `event`, `reason`, `asset` (ISO code), `amount` (EUR for a `buy`, asset units for a `sell`), `quantity` (the position held in that asset **after** the operation), `cash` (the money of the settlement, in EUR) and `order`.

Every line about an asset carries the position held after the operation; the lines that only say what the strategy became — a pause, a rest, a closing — carry no quantity. A sale fired by a guard rail writes **two** lines for the same order: the `guard`, which carries the reason, and the `sell`, which carries the amounts — both carry the order. An order line is rewritten when the order settles, gaining its `quantity` and its `cash` instead of adding a second line. The orders themselves are read through [`client.trading`](trading.md).

`reason` depends on the event, so it stays a plain string: the exit reasons of an order are `StrategyExitReason`, a pause says `daily_loss` or `losing_streak`, a closing `end_date` or `capital_consumed`, a closed strategy its closing mode, a rest one of the `StrategyIdleReason` values, and a failure `order_refused`, `sale_not_executed`, `buy_not_converted`, `insufficient_funds` or `daily_buy_limit_exceeded`.

This is the one read of the resource that queries the search cluster live: when the cluster cannot answer, the call **raises** instead of answering an empty page — the curve and the portfolio serve their previous photo instead. A failure here means the journal could not be read, not that the strategy did nothing.

## Portfolio

```
client.autotrading.portfolio() -> AutotradingPortfolio
```

Every strategy of your organization that is not `CLOSED`, as one position: the same curves, and the totals. With no live strategy, `strategies` is `0`, the totals are `"0.00"`, the curves are flat at zero and `performance` is `None` on every window.

```python
portfolio = client.autotrading.portfolio()

print(portfolio.strategies)  # 1
print(portfolio.value)  # 162.81 — the sum of the values of the strategies
print(portfolio.realisedGains)  # 4.20
```

Returns an `AutotradingPortfolio`: `history`, `performance` and `benchmark` as on a strategy, then `strategies`, `value`, `engaged`, `unrealised` and `realisedGains`. One call here costs less than one `history` per strategy.

## Errors

In addition to the [common errors](../errors.md#common-errors):

| Status | `code` | Meaning |
|---|---|---|
| `400` | `required_index_missing::<field>` | A required field is missing or empty |
| `404` | `unknown_strategy` | Unknown strategy, or a strategy of another organization |
| `412` | `autotrading_not_installed` | Create or update: the module is not installed in your organization |
| `412` | `autotrading_not_enabled` | Create or update: the module is installed and not active |
| `412` | `autotrading_bot_not_assigned` | Create: no bot serves the module |
| `412` | `organization_not_enabled` | Your organization is not enabled |
| `412` | `strategies_limit_reached` | Create: your organization reached its number of strategies |
| `412` | `custody_not_enabled` | Create: a `DCA` needs the custody of your organization enabled |
| `412` | `capital_below_engaged` | Update: the new ceiling is under the cost of the positions held |
| `412` | `asset_holds_position` | Update: an asset left out still holds a position |
| `412` | `regime_change_forbidden` | Update: `DCA` ↔ real time while a position is open |
| `412` | `strategy_closed` | The strategy is `CLOSING` or `CLOSED` |
| `412` | `strategy_state_changed` | Pause, resume or close: another transition won the race |
| `416` | `invalid_capital` | `capital` is not a valid amount above zero |
| `416` | `invalid_installment` | `installment` is not valid, or below the purchase minimum of the platform |
| `416` | `installment_above_capital` | `installment` is above `capital` |
| `416` | `too_many_assets` | More than fifteen assets |
| `416` | `order_limits_contradictory` | `minOrderAmount` is above the largest purchase allowed, `capital × maxOrderPercent / 100` |
| `416` | `invalid_stop_loss_percent` | Not a percentage above zero and up to 100 |
| `416` | `invalid_take_profit_percent` | The same |
| `416` | `invalid_trailing_stop_percent` | The same |
| `416` | `invalid_max_order_percent` | The same |
| `416` | `invalid_min_order_amount` | Not valid, below the purchase minimum of the platform, or above `capital` |
| `416` | `invalid_auto_pause_loss` | Not a percentage above zero and up to 100 |
| `416` | `invalid_auto_pause_streak` | Not a whole number from one |
| `422` | `invalid_name` | `name` is empty or longer than 120 characters |
| `422` | `invalid_asset` | An asset is unknown or unavailable, or `assets` is not a list |
| `422` | `invalid_risk` | `risk` is not one of the five profiles |
| `422` | `invalid_frequency` | `frequency` is unknown, or `AUTO` on a `DCA` |
| `422` | `invalid_end_date` | `endDate` is not a day in the future |
| `422` | `invalid_allocation` | `allocation` is not `AUTO` |
| `422` | `invalid_reinvest` | `reinvest` is not a boolean value |
| `422` | `invalid_closing` | `closing` is not `SELL_ALL` or `KEEP` |
| `422` | `invalid_notify_mode` | `notifyMode` is not one of the four modes |
| `422` | `invalid_include_closed` | `includeClosed` is not a boolean value |
| `422` | `invalid_action` | The transition is not `PAUSE`, `RESUME` or `CLOSE` |
| `422` | `invalid_stop_loss` | The switch is not a boolean value |
| `422` | `invalid_take_profit` | The same |
| `422` | `invalid_trailing_stop` | The same |
| `422` | `invalid_order_limits` | The same |
| `422` | `invalid_auto_pause` | The same |

Checked before any request, so nothing is sent: an empty `strategy`, a model without a uuid, an enumerated value outside its list (`risk`, `frequency`, `allocation`, `closing`, `notifyMode`) and a malformed amount raise a `ValueError`; an argument of the wrong type — a `strategy` that is neither a string nor a `Strategy` / `Created`, an `assets` that is not a sequence of assets, a bare string included, a switch that is not a boolean — raises a `TypeError` ([Invalid arguments](../errors.md#invalid-arguments)).

## Related

- [Bots](bot.md) — the bot that serves the module and holds the funds; a strategy that is not `CLOSED` keeps it from being detached or closed
- [Bank accounts](bank.md) — the EUR account of the bot, which funds the purchases and receives the sales
- [Trading](trading.md) — the orders a strategy places, and what they became
- [Custody wallets](custody.md) — where a `DCA`, and a `KEEP` closing, deliver the assets
- [Amounts](../concepts.md#amounts) — why this resource answers its EUR amounts as strings
- [Pagination](../concepts.md#pagination) — `offset`, `limit`, `Page`, and the window of the journal
- [Query booleans](../concepts.md#query-booleans) — `includeClosed`
- [Webhooks](webhooks.md) — `aitrading.setup`, `aitrading.action`
- [Errors](../errors.md#common-errors) — the exception, the error codes and the common codes
