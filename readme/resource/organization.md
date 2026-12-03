# Organizations

An organization is what a customer, a wallet, an order or an API key belongs to. A signed-in person works in every organization they collaborate in and reads them all here; a client built on an API key knows only its own, the one its scope names ([Configuration](../configuration.md)).

BITGEN opens the organizations: this resource lists, reads, changes and closes them.

The organization a call acts on is **the one given**, not the scope of the client: pass it, or leave it out to act on the scope.

Examples use `client`, a `BitgenClient` configured with a login and a password ([Configuration](../configuration.md#session)).

## Methods

| Method | What it does | Returns |
|---|---|---|
| `list(offset, limit, includeClosed)` | The organizations of the caller | `Page[OrganizationListItem]` |
| `get(organization)` | One organization — the scope when nothing is given | `Organization` |
| `update(organization, ...)` | Changes it, or hands its ownership over | `None` |
| `close(organization)` | Closes it and revokes its API keys | `None` |
| `config(organization)` | The configuration: what its customers may do and receive, its look | `OrganizationConfig` |
| `configure(settings, organization)` | Changes it — merged key by key | `None` |

Models of this resource, importable from `bitgen.models`: `Organization`, `OrganizationListItem`, `UserOrganization`, `OrganizationRef`, `OrganizationFees`, `OrganizationOptions`, `OrganizationOwner`, `OrganizationHubBrief`, `OrganizationHubDetails`, `Fee`, `OrganizationConfig`, `OrganizationConfigGlobal`, `OrganizationConfigInterface` — and the constant classes `OrganizationMode`, `CustomerNotification`.

Wherever an organization is expected, give its uuid or a model that carries one — an `Organization`, an item of `list()`, or one of the organizations of `client.account.get()`.

## List

```
client.organization.list(*, offset: int | None = None, limit: int | None = None, includeClosed: bool | None = None) -> Page[OrganizationListItem]
```

| Argument | Type | Description |
|---|---|---|
| `offset` | `int \| None` | Default 0 |
| `limit` | `int \| None` | Default 10, up to 50 |
| `includeClosed` | `bool \| None` | Default `False`: the organizations that were closed are left out |

A signed-in person reads the organizations of the hubs they belong to and those they have an active link with — **an invitation awaiting an answer is not one of them**, and is read in `client.account.get()`. A client built on an API key reads the one of its scope.

```python
organizations = client.organization.list(limit=50)

print(organizations.count)  # 1
print(organizations.items[0].name)  # ACME
```

An item of this list is an `OrganizationListItem`: the same attributes as a single read, except that its `address` is **the text of the address** and its `hub` carries no date.

## Get

```
client.organization.get(organization: OrganizationRef | None = None) -> Organization
```

```python
organization = client.organization.get()

print(organization.name)  # ACME
print(organization.owner.login if organization.owner else None)  # jean@valjean.fr
print(organization.address.address if organization.address else None)  # 470 Prom. des Anglais, 06200 Nice
```

Returns an `Organization`:

| Attribute | Description |
|---|---|
| `uuid` | Identifier of the organization |
| `createdAt` | Epoch seconds |
| `state` | `ENABLED`, or `CLOSED` once it is closed |
| `address` | An `AccountAddress`, or `None` |
| `hub` | The hub it belongs to, or `None` |
| `name`, `registrationNumber`, `vat` | How it is identified |
| `options` | `canMandate`, and whether an API key may act for it |
| `mode` | One of `OrganizationMode.VALUES` |
| `fees` | The historical fee grid — the plan of the organization is what bills today |
| `owner` | Who owns it, or `None` |

## Update

```
client.organization.update(organization: OrganizationRef, *, name: str | None = None, registrationNumber: str | None = None, vat: str | None = None, mode: str | None = None, address: str | None = None, options: OrganizationOptionsInput | None = None, hub: str | None = None, owner: str | None = None) -> None
```

| Argument | Type | Description |
|---|---|---|
| `name`, `registrationNumber`, `vat` | `str \| None` | How it is identified |
| `mode` | `str \| None` | One of `OrganizationMode.VALUES` |
| `address` | `str \| None` | Rewrites its address |
| `options` | `dict \| None` | The options BITGEN knows; whether an API key may act for the organization is BITGEN's to set |
| `hub` | `str \| None` | Attaches it to that hub — which asks for the rights on it |
| `owner` | `str \| None` | **Hands the ownership over** |

Everything is optional, and a field left out keeps its value. `owner` moves the ownership: whoever held it loses it, and the person named receives it — on the link they already had, or on a link opened for them. Giving the ownership to someone who held no role yet takes a seat in the plan of the organization, and `426` says the plan has none left.

`hub` attaches the organization to that hub: the person administers its membership, the hub is open (`410 hub_closed`) and the organization belongs to no other hub (`412 organization_already_hubbed`).

**A refused call may already have changed part of the organization**: the ownership moves first, then the address, then the hub, each written on its own. A `426` leaves the former owners without the ownership and nobody holding it; a refusal on `hub` leaves the new owner and the new address in place. Give `owner` and `hub` each in a call of their own, and read the organization again after a refusal.

```python
client.organization.update("ORGANIZATION_UUID", name="ACME SAS", owner="OTHER_UUID")
```

## Close

```
client.organization.close(organization: OrganizationRef) -> None
```

Closes the organization, **revokes every API key it had** and detaches it from its hub. It is refused while a collaborator is still attached: take them off first ([Collaborators](collaborator.md#remove)).

```python
client.organization.close("ORGANIZATION_UUID")
```

## Config

```
client.organization.config(organization: OrganizationRef | None = None) -> OrganizationConfig
```

| Argument | Type | Description |
|---|---|---|
| `organization` | `OrganizationRef \| None` | Its uuid or a model — the scope of the client when left out |

What the customers of the organization may do on their own, the emails they receive, and the look of its interface. Any role of the organization reads it, a customer included; a client built on an API key gets a `ValueError` before any request.

```python
from bitgen.models import CustomerNotification

config = client.organization.config()

print(config.global_.user_can_actions)  # True
print(config.global_.users_notifications[CustomerNotification.BANK_CREDITED])  # False
print(config.interface.color)  # #1A1145
```

Returns an `OrganizationConfig`:

| Field | Description |
|---|---|
| `uuid` | The configuration |
| `state` | `CREATED` |
| `global_` | An `OrganizationConfigGlobal` — `global` is a word of Python: `domain` (or `None`); `user_can_actions` — `True` lets the customers withdraw euros or crypto, buy, sell, stake, claim their rewards and unstake on their own, `False` refuses them `403 user_actions_disabled` (an API key and the people of the organization are never refused); `users_notifications` — the emails BITGEN sends to the customers, by `CustomerNotification`, `True` for the ones sent. Both read the configuration as the API reads it: `1` and the texts `"1"`, `"true"`, `"on"`, `"yes"` — in any case, between spaces —, which a configuration written by another client may hold, count as `True`; `apps_access` — which BITGEN applications the organization shows, kept for the BITGEN interface |
| `interface` | An `OrganizationConfigInterface`: `logo` (a `data:` URI), `color` and `textColor` (`#RRGGBB`) — `None` when not set |
| `data` | The whole configuration as stored, any other key `configure()` wrote included — a branch left empty reads `[]` there, the way the API writes an empty object, and `configure()` takes it back as such |

A configuration never written reads every key empty: **the customers may not act on their own, and receive none of the eight emails**.

## Configure

```
client.organization.configure(settings: Mapping[str, Any], organization: OrganizationRef | None = None) -> None
```

| Argument | Type | Description |
|---|---|---|
| `settings` | `Mapping[str, Any]` | The keys to change, as `config()` reads them in `data`: `{"global": {…}, "interface": {…}}` |
| `organization` | `OrganizationRef \| None` | Its uuid or a model — the scope of the client when left out |

**What is sent is merged into the configuration, key by key**: a key left out keeps its value, a key sent replaces it. The owner and the administrators of the organization, or of its hub, change it, on an active organization — **it applies to the customers at once**. So that nothing is wiped out by mistake, the SDK refuses before any request settings that are not a mapping, a `global`, `interface`, `users_notifications` or `apps_access` that is not a mapping, a switch neither a `bool` nor `None`, and a `domain`, `logo`, `color` or `textColor` neither a `str` nor `None` — an empty list counts as an empty mapping, as the API answers one.

```python
from bitgen.models import CustomerNotification

client.organization.configure(
    {
        "global": {"user_can_actions": True, "users_notifications": {CustomerNotification.BANK_CREDITED: True}},
        "interface": {"color": "#1A1145"},
    }
)
```

## Errors

In addition to the [common errors](../errors.md#common-errors):

| Status | Code | Meaning |
|---|---|---|
| `400` | `invalid_organization_mode` | `mode` is not one of `OrganizationMode.VALUES` |
| `403` | `hub_not_addressable_by_api` | A hub is given, and an API key never reaches one |
| `403` | `missing_scope` | No organization was given, and the client carries no scope |
| `403` | `identity_not_verified` | The identity file of the person is not validated, and this organization asks for it |
| `403` | `forbidden_permission` | `configure`: the role of the person does not change the configuration |
| `404` | `unknown_organization` | No such organization |
| `404` | `unknown_hub` | No such hub |
| `404` | `unknown_user` | The owner named has no account |
| `410` | `organization_closed` | The organization is closed, or not active |
| `410` | `hub_closed` | The hub named is closed |
| `412` | `organization_already_hubbed` | The organization already belongs to another hub |
| `422` | `invalid_include_closed` | `includeClosed` is neither `True` nor `False` |
| `424` | `organization_has_collaborations` | Collaborators are still attached to the organization |
| `426` | `subscription_required` | The organization has no active subscription |
| `426` | `quota_feature_missing` | Its plan carries no seat quota |
| `426` | `users_quota_exceeded` | Its plan has no seat left |

## Related

- [Collaborators](collaborator.md) — the people of an organization and their roles
- [Your account](account.md) — the organizations of the signed-in person, invitations included
- [API keys](apikeys.md) — the keys of an organization
- [Hubs](hub.md) — the hubs an organization belongs to, their members and their subscription
- [Errors](../errors.md)
