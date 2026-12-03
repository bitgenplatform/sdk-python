# Bots

A bot is a technical customer your organization runs **for its own account**: an account like any other, flagged as a bot, whose financial moves are those of a customer but whose funds belong to the organization. It is left out of the assets under management and of the customer count, it does not appear among your customers or in the journal of transactions, and it cannot sign in to the BITGEN web application — its identity is validated at creation.

A bot serves one or more **modules**, the extensions installed in your organization ([Extensions](extension.md)); a module is served by one bot at most. `client.bot` creates bots, lists them, reads one, attaches it to a module and closes it.

`list()` and `get()` answer the identity of a bot and its modules, and **nothing more** — this is a dedicated entry point, not a view of an account. The details of the account behind a bot (contact details, identity file, settings) are read through [`client.customer`](customer.md), where the `bot` field tells a bot from a customer.

Examples use `client`, a configured `BitgenClient` ([Configuration](../configuration.md)). Wherever the API expects your organization, the SDK sends the `scope` of the client.

## Methods

| Method | What it does | Returns |
|---|---|---|
| `create()` | Creates a bot in your organization | `Created` |
| `list(...)` | Lists the bots of your organization | `Page[Bot]` |
| `get(bot)` | Reads one bot | `Bot` |
| `assign(bot, module)` | Attaches the bot to a module | `None` |
| `detach(bot, module)` | Detaches the bot from a module | `None` |
| `modules(bot)` | Lists the modules a bot serves | `Page[BotApplication]` |
| `close(bot)` | Closes the bot | `None` |

Models of this resource, under `bitgen.models`: `Created`, `Bot`, `BotApplication`, `BotExtension` — and the constant classes `BotState`, `BotApplicationState`, `ExtensionState`, `ExtensionCategory`.

## Create

```
client.bot.create() -> Created
```

Takes nothing: the platform writes everything — the login, the name, a validated identity, and an account that cannot sign in. The bot is supervised by the owner of your organization, who receives the emails addressed to it.

```python
bot = client.bot.create()

print(bot.uuid)  # BOT_UUID
```

Returns a `Created` — its `uuid` is the bot, and is accepted by every other method of this resource.

**Two calls create two bots**: the route carries no idempotency key, so a replay after a timeout creates a duplicate, which you then have to close.

A bot takes one seat in the customer quota of your plan and one in its bot quota, counted over the scope of your **subscription** — your organization, or the hub it belongs to when the subscription is taken there — while `list()` only ever answers the bots of your own organization: a refusal is therefore possible even when the list looks short. An organization without an active subscription answers `426 subscription_required`, a quota that is reached `426 quota_exceeded` or `426 bots_quota_exceeded`.

## List

```
client.bot.list(*, includeClosed: bool | None = None, offset: int | None = None, limit: int | None = None) -> Page[Bot]
```

| Parameter | Type | Description |
|---|---|---|
| `includeClosed` | `bool \| None` | Also returns the `BotState.CLOSED` bots — default `False` ([Query booleans](../concepts.md#query-booleans)) |
| `offset`, `limit` | `int \| None` | [Pagination](../concepts.md#pagination) |

```python
from bitgen.models import BotState

page = client.bot.list(includeClosed=True)

for bot in page.items:
    print(bot.login, bot.state == BotState.ENABLED, len(bot.applications))
# bot_xTsIUym8872s@YOUR_ORGANIZATION_SCOPE True 1
```

Returns a `Page` of `Bot` ([Get](#get)).

## Get

```
client.bot.get(bot: str | Bot | Created) -> Bot
```

`bot` is the uuid of the bot, the `Created` of `create()`, or a `Bot` of `list()`. A closed bot stays readable, so that its state can be seen.

```python
from bitgen.models import BotApplicationState

bot = client.bot.get("BOT_UUID")

for module in bot.applications:
    print(module.extension.name, module.state == BotApplicationState.ENABLED)
# auto-trading True
```

Returns a `Bot`:

| Attribute | Description |
|---|---|
| `uuid` | The bot |
| `createdAt` | Epoch seconds |
| `state` | `BotState.ENABLED`, `BotState.FROZEN` or `BotState.CLOSED` |
| `isAvailable` | `False` once the bot is closed |
| `login` | `bot_<id>@<uuid of your organization>` — rewritten when the bot is closed |
| `applications` | The modules this bot serves, empty when it serves none — each a `BotApplication` ([Modules](#modules)) |

An unknown uuid, an account that is not a bot, or a bot of another organization all answer `404 unknown_bot`.

## Assign

```
client.bot.assign(bot: str | Bot | Created, module: str | BotApplication) -> None
```

`module` is the uuid of an installed application of your organization, or a `BotApplication` of `modules()`.

A module is served by one bot at most: when another bot already serves it, the call answers `412 application_already_assigned` — detach that one first. Attaching the **same** bot again succeeds and changes nothing.

```python
client.bot.assign("BOT_UUID", "MODULE_UUID")
```

Returns nothing. A failure raises a `BitgenError`.

## Detach

```
client.bot.detach(bot: str | Bot | Created, module: str | BotApplication) -> None
```

Detaching a module this bot does not serve succeeds and changes nothing. A bot must be detached from every module before it can be closed.

```python
client.bot.detach("BOT_UUID", "MODULE_UUID")
```

Returns nothing. A failure raises a `BitgenError`.

## Modules

```
client.bot.modules(bot: str | Bot | Created) -> Page[BotApplication]
```

The modules this bot serves. Not paginated: `count` is the length of the list.

```python
from bitgen.models import ExtensionCategory

page = client.bot.modules("BOT_UUID")

for module in page.items:
    print(module.extension.label["en"], module.extension.category == ExtensionCategory.AI)
# AI trading bot True
```

Returns a `Page` of `BotApplication`:

| Attribute | Description |
|---|---|
| `uuid` | The module — accepted by `assign()` and `detach()` |
| `createdAt` | Epoch seconds: when the module was installed |
| `state` | `BotApplicationState.ENABLED`, `PENDING` or `SUSPENDED` |
| `extension` | The extension the module runs — a `BotExtension`: `uuid`, `state` (`ExtensionState.ENABLED` or `DISABLED`), `name` (technical, e.g. `auto-trading`), `category` (`ExtensionCategory.AI`, `CGP` or `MISC`), `label` by language (`fr`, `en`) |

## Close

```
client.bot.close(bot: str | Bot | Created) -> None
```

Closes the bot: its state becomes `BotState.CLOSED` and its login is rewritten. A closed bot stays readable, one by one or with `includeClosed`.

The bot must serve no module and hold no open position — see [Errors](#errors).

```python
client.bot.close("BOT_UUID")
```

Returns nothing. A failure raises a `BitgenError`.

## Errors

In addition to the [common errors](../errors.md#common-errors):

| Status | `code` | Meaning |
|---|---|---|
| `404` | `unknown_bot` | Unknown bot, an account that is not a bot, or a bot of another organization |
| `404` | `unknown_application` | Unknown module, or a module of another organization |
| `412` | `organization_without_owner` | Creating a bot while your organization has no owner |
| `412` | `application_already_assigned` | The module is already served by another bot |
| `412` | `unable_to_delete_assigned_bot` | The bot still serves a module: detach it first |
| `412` | `unable_to_delete_has_balance` | Its EUR account is not empty |
| `412` | `unable_to_delete_has_open_transaction` | A transaction of the bot is still open |
| `412` | `unable_to_delete_has_pending_movement` | A bank movement is in progress |
| `412` | `unable_to_delete_has_crypto` | One of its custody wallets is not empty |
| `412` | `unable_to_delete_has_custody_movement` | A custody movement is in progress |
| `412` | `unable_to_delete_has_staking` | A staking position is open |
| `412` | `unable_to_delete_has_trading_order` | An order is in progress |
| `412` | `unable_to_delete_has_strategy` | A strategy of the automated trading module is not `CLOSED` yet ([Automated trading](autotrading.md)) |
| `412` | `bot_has_strategies` | `detach`: a strategy of that module is not `CLOSED` yet |
| `422` | `invalid_include_closed` | `includeClosed` is not a boolean value |
| `426` | `subscription_required` | Your organization has no active subscription |
| `426` | `quota_feature_missing` | The plan of your organization carries no customer quota, or no bot quota |
| `426` | `quota_exceeded` | The customer quota of your plan is reached |
| `426` | `bots_quota_exceeded` | The bot quota of your plan is reached |

## Related

- [Customers](customer.md) — the end users of your organization, and the details of the account behind a bot
- [Bank accounts](bank.md) — the EUR account of a bot, like that of a customer
- [Custody wallets](custody.md) — the crypto wallets of a bot
- [Trading](trading.md) — purchases and sales a bot makes for your own account
- [Automated trading](autotrading.md) — the strategies a bot runs; close them before detaching or closing it
- [Pagination](../concepts.md#pagination) — `offset`, `limit`, `Page`
- [Query booleans](../concepts.md#query-booleans) — `includeClosed`
- [Errors](../errors.md#common-errors) — the exception, the error codes and the common codes
