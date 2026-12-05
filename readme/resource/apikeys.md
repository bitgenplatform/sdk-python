# API keys

An API key belongs to your organization: it is valid until it expires or is revoked, and every call made with it is journaled. `client.apikeys` reads the keys of your organization and the journal of their calls, creates a key and revokes one.

Examples use `client`, a `BitgenClient` configured with a login and a password ([Configuration](../configuration.md#session)): creating a key needs a session, reading and revoking take an API key too. Wherever the API expects your organization, the SDK sends the `scope` of the client.

- **Creating** is for the owner and the administrators of the organization, or of its hub. A key carries only rights the person who creates it holds in the organization, and its secret is given once, in the answer.
- **Revoking** is for the same people, or for a key BITGEN allowed to revoke keys. A revoked key is refused from the next call on — a key may revoke itself. It stays listed with `includeRevoked`, `ApikeyState.REVOKED`.
- **A key is named by its uuid**, or by an `Apikey` — never by its secret: any other string is refused before any request, so that the secret never travels in a path.

## Methods

| Method | What it does | Returns |
|---|---|---|
| `list(...)` | Lists the keys of your organization | `Page[Apikey]` |
| `get(apikey)` | Reads one key | `Apikey` |
| `logs(apikey, ...)` | Lists the calls made with a key | `Page[ApikeyLog]` |
| `create(name, permissions, duration)` | Creates a key — with a session | `CreatedApikey` |
| `revoke(apikey)` | Revokes a key | `None` |

Models of this resource, under `bitgen.models`: `Apikey`, `ApikeyOrganization`, `ApikeyHub`, `ApikeyOwner`, `ApikeyLog`, `CreatedApikey` — and the constant classes `ApikeyState` and `ApikeyDuration`.

## List

```
client.apikeys.list(*, includeRevoked: bool | None = None, offset: int | None = None, limit: int | None = None) -> Page[Apikey]
```

| Argument | Type | Description |
|---|---|---|
| `includeRevoked` | `bool \| None` | Also returns the `ApikeyState.REVOKED` keys — default `False` ([Query booleans](../concepts.md#query-booleans)) |
| `offset`, `limit` | `int \| None` | [Pagination](../concepts.md#pagination) |

```python
page = client.apikeys.list(includeRevoked=True)

for key in page.items:
    print(key.name, key.state, key.expireAt)  # backend ENABLED 1735689600
```

Returns a page of `Apikey` ([get](#get)).

## Get

```
client.apikeys.get(apikey: str | Apikey) -> Apikey
```

`apikey` is the uuid of the key, or an `Apikey`.

```python
from datetime import UTC, datetime

key = client.apikeys.get("3f6c2a9e-8b14-4d27-9e05-c1a7b4d3e812")

print(key.state, datetime.fromtimestamp(key.expireAt, UTC).date())  # ENABLED 2025-01-01
```

Returns an `Apikey`:

| Property | Description |
|---|---|
| `uuid` | The key |
| `state` | `ApikeyState.ENABLED` or `ApikeyState.REVOKED` — a string; the `ApikeyState` constants name the known values |
| `name` | Label given at creation |
| `permissions` | What the key is allowed to do, as given at its creation — a list of strings |
| `expireAt`, `createdAt` | Epoch seconds |
| `organization` | `ApikeyOrganization`: `uuid`, `state`, `name`, `hub`, `owner` — `hub` is an `ApikeyHub` (`uuid`, `state`, `name`, `options`: internal) or `None`, `owner` is the owner of the organization, an `ApikeyOwner` (`uuid`, `login`, `firstname`, `lastname`) or `None` |

An unknown uuid answers `404 unknown_apikey`. The secret of the key is never returned: it is given once, by [create](#create).

## Logs

```
client.apikeys.logs(apikey: str | Apikey, *, offset: int | None = None, limit: int | None = None) -> Page[ApikeyLog]
```

`apikey` is the uuid of the key, or an `Apikey`.

| Argument | Type | Description |
|---|---|---|
| `offset`, `limit` | `int \| None` | [Pagination](../concepts.md#pagination) |

```python
page = client.apikeys.logs("3f6c2a9e-8b14-4d27-9e05-c1a7b4d3e812", offset=0, limit=50)

for call in page.items:
    print(call.date, call.path, call.status, call.error or "ok")  # 1701000000 GET /custody/… 200 ok
```

Returns a page of `ApikeyLog`, one entry per call made with the key: `date` (epoch seconds), `path` (`"GET /custody/…"`), `payload` (the inputs of the call as a JSON string, personal data masked), `status` (the HTTP status answered), `error` (response body of the failed call, `None` when the call succeeded).

## Create

```
client.apikeys.create(name: str, permissions: Sequence[str], duration: str) -> CreatedApikey
```

Needs a session: a client built on an API key is refused before any request (`ValueError`).

| Argument | Type | Description |
|---|---|---|
| `name` | `str` | A label, 1 to 255 characters — two keys may carry the same one; `"0"` is read as empty by the API: `400 required_index_missing::name` |
| `permissions` | `Sequence[str]` | What the key may do: each right a non-empty string, held by the person in the organization — BITGEN gives their names |
| `duration` | `str` | How long the key is valid: `ApikeyDuration.ONE_MONTH`, `THREE_MONTHS` or `ONE_YEAR` |

```python
from bitgen.models import ApikeyDuration

created = client.apikeys.create("backend", ["PERMISSION_NAME"], ApikeyDuration.ONE_YEAR)

secret = created.apiKey  # keep it now, in your secret store: it is never given again
```

Returns a `CreatedApikey`: `apiKey`, the secret of the key — what a client built on this key takes as `apiKey` —, and `name`. Its `repr()` shows `[redacted]` in place of the secret. The answer carries no uuid: [list](#list) finds the key.

An empty name or one over 255 characters, an empty list of rights or a blank right, and a duration outside `ApikeyDuration.VALUES` raise a `ValueError` before any request; a name, a right or a duration that is not a string, or rights that are not a sequence — a single string included —, a `TypeError`.

### Rights

A key carries the rights given at its creation, by name, and each call checks one: a key without it answers `403 forbidden_permission`. The person who creates the key gives only rights they hold in the organization (`403 cannot_delegate_permission` otherwise): the last column says which role holds each one. The owner and the administrators of the hub of the organization give any of them; `all`, every right at once, can never be given. Some rights open nothing with a key: the call they guard takes a session, or no route of this documentation checks them. They are listed so that every right a key carries can be read.

| Right | Methods | Given by |
|---|---|---|
| `asset.read` | `asset`: `list`, `get`, `tickers`, `ticker` | Owner, administrator |
| `network.read` | No method of the SDK | Owner, administrator |
| `customer.read` | `customer.list`, `collaborator.accounts` | Owner, administrator |
| `customer.write` | `customer.create`, `identity`: `survey`, `upload`, `renew` | Owner, administrator |
| `customer.admin` | `invitation.resend` | Owner, administrator |
| `account.read` | `customer`: `get`, `collaborations` — `dashboard`: `organization`, `customer` | Owner, administrator |
| `account.write` | `customer.update` | Owner, administrator |
| `account.admin` | None with a key — `account.close` is kept for the administrators of BITGEN | Owner, administrator |
| `bank.read` | `bank`: `get`, `operations` | Owner, administrator |
| `bank.write` | `bank`: `withdraw`, `credit` | Owner, administrator |
| `bank.admin` | No call checks it today: it opens nothing | Owner, administrator |
| `custody.read` | `custody`: `wallets`, `wallet`, `portfolio` | Owner, administrator |
| `custody.write` | `custody.withdraw` — and `custody.wallet` for a wallet that does not exist yet, which it creates | Administrator |
| `custody.admin` | No call checks it today: it opens nothing | Owner, administrator |
| `trading.read` | `trading`: `get`, `list` | Owner, administrator |
| `trading.write` | `trading`: `buy`, `sell` | Administrator |
| `trading.admin` | No call checks it today: it opens nothing | Owner, administrator |
| `transaction.read` | `transaction`: `list`, `get` | Owner, administrator |
| `transaction.write` | No call checks it today: it opens nothing | Administrator |
| `transaction.admin` | None with a key — `transaction`: `validate`, `complete`, `freeze`, `fail`, `seize`, `escalate`, `request` take the session of the compliance | Owner, administrator |
| `invoice.read` | `invoice`: `list`, `download` | Owner, administrator |
| `alert.read` | `alert.list` — the other methods of `alert` take a session | Owner, administrator |
| `alert.write` | None with a key — `alert`: `report`, `confirmDeclaration` take the session of the compliance | Administrator |
| `alert.admin` | None with a key — `alert`: `proceed`, `ignore`, `escalate`, `request` take the session of the compliance | Administrator |
| `intelligence.read` | No method of the SDK | Owner, administrator |
| `intelligence.write` | No method of the SDK | Administrator |
| `intelligence.admin` | No call checks it today: it opens nothing | Administrator |
| `staking.read` | `staking`: `list`, `movements`, `get`, `operations`, `portfolio` | Owner, administrator |
| `staking.write` | `staking`: `stake`, `rewards`, `unstake` | Administrator |
| `staking.admin` | No call checks it today: it opens nothing | Owner, administrator |
| `core.read` | `core`: `list`, `get`, `staking.providers` | Owner, administrator |
| `application.read` | `core.config`, `extension.installed` | Owner, administrator |
| `application.write` | None with a key — `core.configure` takes a session | Owner, administrator |
| `application.admin` | None with a key — `extension`: `request`, `activate`, `suspend`, `cancel` take a session | Owner, administrator |
| `extension.read` | `extension`: `list`, `get` | Owner, administrator |
| `bot.read` | `bot`: `list`, `get` | Owner, administrator |
| `bot.write` | `bot.create` | Owner, administrator |
| `bot.admin` | `bot`: `modules`, `assign`, `detach`, `close` | Owner, administrator |
| `aitrading.read` | `autotrading`: `list`, `get`, `history`, `journal`, `portfolio` | Owner, administrator |
| `aitrading.write` | `autotrading`: `create`, `update` | Owner, administrator |
| `aitrading.admin` | `autotrading`: `pause`, `resume`, `close` | Owner, administrator |
| `organization.read` | `organization`: `list`, `get`, `search`: `organizations`, `organizationsDetailed`, `findOrganization` | Owner, administrator |
| `organization.write` | No call checks it today: it opens nothing | Owner, administrator |
| `organization.admin` | `organization`: `update`, `close` | Owner, administrator |
| `configuration.read` | None with a key — `organization.config` takes a session | Owner, administrator |
| `configuration.write` | No call checks it today: it opens nothing | Owner, administrator |
| `configuration.admin` | None with a key — `organization.configure` takes a session | Owner, administrator |
| `hub.read` | None with a key — `search`: `hubs`, `hubsDetailed`, `findHub` take a session | Owner, administrator |
| `bff.search` | No call checks it today: it opens nothing | Owner, administrator |
| `bff.loadby` | No call checks it today: it opens nothing | Owner, administrator |
| `user.read` | `collaborator.list`, `search.collaboratorsDetailed` | Owner, administrator |
| `user.write` | No call checks it today: it opens nothing | Owner, administrator |
| `user.admin` | No call checks it today: it opens nothing | Owner, administrator |
| `collaboration.read` | `collaborator`: `collaborations`, `get` — and the link `customer.collaborations` answers: without this right, its list comes back empty | Owner, administrator |
| `collaboration.write` | `collaborator.add` | Owner, administrator |
| `collaboration.admin` | `collaborator`: `assign`, `update`, `remove`, `removeRole`, `invitation.resendActivation` | Owner, administrator |
| `webhooks.read` | `webhooks`: `list`, `logs` | Owner, administrator |
| `webhooks.write` | `webhooks`: `subscribe`, `archive`, `reactivate` | Owner, administrator |
| `webhooks.admin` | `webhooks`: `activate`, `updateEndpoint`, `regenerate` | Owner, administrator |
| `webhook.read` | `webhooks`: `catalog`, `catalogItem` | Owner, administrator |
| `apikey.read` | `apikeys`: `list`, `get`, `logs` | Owner, administrator |
| `apikey.write` | None with a key — `apikeys.create` takes a session | Owner, administrator |
| `apikey.admin` | `apikeys.revoke` | Owner, administrator |
| `access.read` | No method of the SDK | Owner, administrator |
| `role.read` | No method of the SDK | Owner, administrator |
| `permission.read` | No method of the SDK | Owner, administrator |

## Revoke

```
client.apikeys.revoke(apikey: str | Apikey) -> None
```

`apikey` is the uuid of the key, or an `Apikey`.

```python
client.apikeys.revoke("3f6c2a9e-8b14-4d27-9e05-c1a7b4d3e812")
```

The key is refused from its next call on (`401 api_key_missmatch`). Revoking a key already revoked answers the same.

## Errors

In addition to the [common errors](../errors.md#common-errors):

| Status | `code` | Meaning |
|---|---|---|
| `400` | `required_index_missing::<field>` | `create`: `name`, `permissions` or `duration` missing |
| `400` | `invalid_duration` | `create`: the duration is not one of `ApikeyDuration.VALUES` |
| `400` | `wildcard_permission_forbidden` | `create`: a key cannot carry every right at once |
| `400` | `unknown_permission_<name>` | `create`: no such right — its name ends the code |
| `403` | `apikey_creation_via_api_forbidden` | `create`: made with an API key |
| `403` | `cannot_delegate_permission` | `create`: a right the person does not hold in the organization |
| `403` | `forbidden_permission` | With a session: the role of the person does not allow it — the owner and the administrators read, create and revoke keys, a developer reads them |
| `403` | `identity_not_verified` | With a session: the organization asks for a validated identity file and the person has none |
| `404` | `unknown_apikey` | Unknown key, or a key of another organization |
| `404` | `unknown_organization` | With a session: the scope names no organization |
| `410` | `organization_closed` | With a session: the organization is closed |
| `412` | `api_disabled` | `create`: API access is not enabled for the organization |
| `422` | `invalid_include_revoked` | `includeRevoked` is not a boolean value |

## Related

- [Configuration](../configuration.md#credentials) — `scope` and `apiKey`
- [Errors](../errors.md#common-errors) — a missing, unknown, revoked or expired key
