# Extensions

An extension is an application of the BITGEN store an organization adds to its own: a back-office for its managers, automated trading… `client.extension` reads the catalogue and the extensions an organization installed, asks for one, and pauses, cancels or takes one up again.

**These calls cost money.** A paid extension asked for is invoiced at once, and taking one up again may invoice a new period: the [Billing](#billing) section says when.

Examples use `client`, a `BitgenClient` configured with a login and a password ([Configuration](../configuration.md#session)): asking for an extension and changing its course need a session, reading takes an API key too.

## Methods

| Method | What it does | Returns |
|---|---|---|
| `list()` | The catalogue of the store | `Page[Extension]` |
| `get(extension)` | One extension of the catalogue | `Extension` |
| `installed(organization)` | The extensions an organization installed | `Page[Application]` |
| `request(extension, organization)` | Asks for an extension | `Created` |
| `activate(application)` | Takes an extension up again, or withdraws a pause or a cancellation to come | `str \| None` |
| `suspend(application)` | Pauses an extension | `ScheduledEnding \| None` |
| `cancel(application)` | Cancels an extension | `ScheduledEnding \| None` |

Models used by this resource, importable from `bitgen.models`: `Extension`, `ExtensionPrice`, `ExtensionConfig`, `ExtensionRef`, `Application`, `ApplicationExtension`, `ApplicationBot`, `ApplicationRef`, `ScheduledEnding`, `Created`, `OrganizationRef` — and the constant classes `ApplicationState`, `ApplicationEnding`, `ExtensionState`, `ExtensionCategory`.

The organization a call acts on is the one given — the scope of the client when none is. A signed-in user works on every organization they administer; an API key reads its own only.

### Billing

- **Asking for a free extension** activates it at once, and emails the owner of the organization.
- **Asking for a paid extension** leaves it `ApplicationState.PENDING`: the setup fee and the first period are invoiced to the organization, and BITGEN activates the extension once the invoice is paid. An extension priced `by` `user` multiplies its amount by the user quota of the plan of the organization, which needs a subscription.
- **Pausing or cancelling** while a paid period runs is scheduled at its end: the extension keeps working until then. Otherwise it applies at once.
- **Taking up a paused extension** whose paid period has ended invoices a new one, and the extension waits in `ApplicationState.PENDING` again.

## List

```
client.extension.list() -> Page[Extension]
```

Every extension of the store, the disabled ones included — `state` tells them apart. Not paginated.

```python
from bitgen.models import ExtensionState

for extension in client.extension.list().items:
    if extension.state == ExtensionState.ENABLED:
        print(extension.label["en"], extension.price.amount, extension.price.cycle)  # Automated trading 350.0 monthly
```

### Extension

| Property | Type | Description |
|---|---|---|
| `uuid` | `str` | The extension |
| `state` | `str` | `ExtensionState.ENABLED`, or `DISABLED`: withdrawn from the store |
| `name` | `str` | Technical name, e.g. `auto-trading` |
| `category` | `str` | `AI`, `CGP` or `MISC` |
| `label` | `dict[str, str]` | Name, `{ fr, en }` |
| `description` | `dict[str, str]` | Description, `{ fr, en }` |
| `config` | `ExtensionConfig` | How the BITGEN interface shows it: `version`, `url`, `access`, `logo` and `banner` (`data:` URIs) |
| `price` | `ExtensionPrice` | `setup` once, then `amount` every `cycle` (floats) (`monthly`, `yearly`… `free`), `by` the `organization` or per `user` |

## Get

```
client.extension.get(extension: ExtensionRef) -> Extension
```

One extension of the catalogue, by uuid or by model. Unknown: `404 unknown_extension`.

```python
extension = client.extension.get("EXTENSION_UUID")
```

## Installed

```
client.extension.installed(organization: OrganizationRef | None = None) -> Page[Application]
```

The extensions an organization installed, whatever their state. Not paginated.

```python
from bitgen.models import ApplicationState

for application in client.extension.installed().items:
    if application.state == ApplicationState.ENABLED and application.ending:
        print(application.extension.uuid, application.ending, application.endingAt)  # a pause or a cancellation to come
```

### Application

| Property | Type | Description |
|---|---|---|
| `uuid` | `str` | The installed application — what `activate`, `suspend` and `cancel` take |
| `createdAt` | `int` | When it was asked for, epoch seconds |
| `state` | `str` | `ENABLED`; `PENDING` until its invoice is paid; `SUSPENDED`, paused by the organization or at the end of an unpaid period; `LOCKED`, stopped by BITGEN — only BITGEN lifts it |
| `extension` | `ApplicationExtension` | `{ uuid, state }` of the extension — [List](#list) names it |
| `bot` | `ApplicationBot \| None` | `{ uuid, state, login }` of the bot that runs it for the organization ([Bots](bot.md)) |
| `nextPaymentAt` | `int \| None` | The end of the period paid, epoch seconds |
| `ending` | `str \| None` | `SUSPEND` or `CANCEL`, asked for and not applied yet |
| `endingAt` | `int \| None` | When it applies, epoch seconds |

## Request

```
client.extension.request(extension: ExtensionRef, organization: OrganizationRef | None = None) -> Created
```

Asks for an extension of the catalogue — free, it is active at once; paid, it is invoiced and waits ([Billing](#billing)). Answers the `uuid` of the installed application.

```python
asked = client.extension.request("EXTENSION_UUID")

print(asked.uuid)  # APPLICATION_UUID
```

An extension already installed answers `409 extension_already_installed`.

## Activate

```
client.extension.activate(application: ApplicationRef) -> str | None
```

Two cases:

- the application still works and a pause or a cancellation is scheduled: **the end is withdrawn**, and the answer is `None`;
- the application is paused: **it is taken up again**, and the answer is its new state — `ApplicationState.ENABLED`, or `ApplicationState.PENDING` when a new period has to be paid first.

```python
state = client.extension.activate("APPLICATION_UUID")
```

An application still `PENDING` answers `403 application_pending_locked`, one stopped by BITGEN `403 application_locked`, one active with nothing scheduled `409 application_not_activable`, and one whose cancellation is under way `412 extension_cancel_in_progress`.

## Suspend

```
client.extension.suspend(application: ApplicationRef) -> ScheduledEnding | None
```

Pauses an application. While a paid period runs, the pause is scheduled at its end and the answer says when — a `ScheduledEnding` (`ending` `SUSPEND`, `endingAt`); otherwise it applies at once and the answer is `None`.

```python
ending = client.extension.suspend("APPLICATION_UUID")

print(ending.endingAt if ending else "paused now")
```

Only an active application can be paused (`409 application_not_suspendable`), and not once its cancellation is scheduled (`412 extension_cancel_scheduled`).

## Cancel

```
client.extension.cancel(application: ApplicationRef) -> ScheduledEnding | None
```

Cancels an application, the same way: at the end of the paid period when one runs, at once otherwise. A cancellation replaces a pause scheduled before it.

```python
ending = client.extension.cancel("APPLICATION_UUID")
```

## Errors

In addition to the [common errors](../errors.md#common-errors):

| Status | Code | Meaning |
|---|---|---|
| `400` | `required_index_missing::extension` | `request`: no extension given |
| `403` | `forbidden_permission` | The caller does not hold the right this call needs in this organization |
| `403` | `identity_not_verified` | The identity file of the caller is not validated, and this organization asks for it |
| `403` | `application_pending_locked` | The application awaits the payment of its invoice |
| `403` | `application_locked` | The application was stopped by BITGEN |
| `404` | `unknown_extension` | No such extension |
| `404` | `unknown_application` | No such installed application |
| `404` | `unknown_organization` | No such organization |
| `409` | `extension_already_installed` | `request`: the organization has it already |
| `409` | `application_not_activable` | `activate`: active, with nothing scheduled to withdraw |
| `409` | `application_not_suspendable` | `suspend`: the application is not active |
| `410` | `organization_closed` | With a session: the organization is closed |
| `412` | `application_not_app` | `activate`, `suspend`, `cancel`: the uuid is the one of the connectors of the organization, not of an installed extension |
| `412` | `organization_without_owner` | The organization has no owner to invoice |
| `412` | `organization_without_subscription` | `request`, `activate`: an extension priced per user needs a subscription |
| `412` | `organization_without_address` | `activate`: invoicing a new period needs the address of the organization |
| `412` | `plan_users_quota_missing` | `request`, `activate`: the plan of the organization carries no user quota |
| `412` | `extension_cancel_in_progress` | `activate`: the cancellation is under way |
| `412` | `extension_cancel_scheduled` | `suspend`: a cancellation is scheduled already |

## Related

- [Connectors](core.md) — the other half of what an organization installs: its bank, exchange, custodian…
- [Bots](bot.md) — the bot an extension runs for the organization
- [Automated trading](autotrading.md) — the extension `auto-trading`, once installed
- [Errors](../errors.md)
