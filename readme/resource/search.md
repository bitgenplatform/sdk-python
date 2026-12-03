# Search

Finds people, hubs and organizations from a few characters typed — what a search field of an interface calls on each keystroke. Each domain answers twice: **suggestions**, a `SearchMatch` per match (the uuid found, and the text that names it), and the **same search in detail**, each match read in full. The `find*` methods look one thing up by an exact value instead.

Examples use `client`, a `BitgenClient` configured with a login and a password ([Configuration](../configuration.md#session)).

## Methods

| Method | What it does | Returns |
|---|---|---|
| `customers(query)` | Customers whose email holds the text | `list[SearchMatch]` |
| `customersDetailed(query)` | Customers whose email or uuid holds the text, read in full | `list[CustomerMatch]` |
| `collaborators(query)` | Collaborators whose email holds the text | `list[SearchMatch]` |
| `collaboratorsDetailed(query)` | The active links of the people whose email or uuid holds the text | `list[CollaborationMatch]` |
| `accounts(query)` | Every person whose email holds the text | `list[SearchMatch]` |
| `accountsDetailed(query)` | Every person whose email or uuid holds the text, read in full | `list[Person]` |
| `hubs(query)` | The hubs of the caller whose name holds the text | `list[SearchMatch]` |
| `hubsDetailed(query)` | The same, by name or uuid, read in full | `list[OrganizationHubBrief]` |
| `organizations(query)` | The organizations of the caller whose name holds the text | `list[SearchMatch]` |
| `organizationsDetailed(query)` | The same, by name, uuid, registration number or VAT number, read in full | `list[Organization]` |
| `findCustomer(value, by)` | The customer whose uuid or email is the value | `SearchMatch \| None` |
| `findCollaborator(value, by)` | The collaborator whose uuid or email is the value | `SearchMatch \| None` |
| `findHub(value, by)` | The hub whose uuid or name is the value | `SearchMatch \| None` |
| `findOrganization(value, by)` | The organization whose uuid, name, registration number or VAT number is the value | `SearchMatch \| None` |

Models used by this resource, importable from `bitgen.models`: `SearchMatch`, `CustomerMatch`, `CollaborationMatch`, `MatchedPerson`, `Person`, `Organization`, `OrganizationHubBrief`.

How every search answers:

- the text is compared **without case**, anywhere in the field: `acme` finds `jane@acme.com`;
- a text of a single character — or of spaces around one — answers an empty list: the API asks for two, the SDK sends what it is given;
- **at most five matches per criterion**, in no set order, and no page to ask for the next ones: type more to narrow. A detailed search compares several fields and puts their matches together, without duplicates — up to ten, twenty for the organizations;
- closed accounts, closed organizations and closed hubs are never answered.

Only `organizations()`, `organizationsDetailed()`, `findOrganization()` and `collaboratorsDetailed()` take an API key. The other methods need a session, and a client built on a key is refused before any request is sent. With a key, the organizations answered are the one of the key only.

### SearchMatch

| Attribute | Type | Description |
|---|---|---|
| `id` | `str` | The uuid of what was found — a person, a hub, an organization |
| `label` | `str` | The text that names it: the email of a person, the name of a hub or an organization |

## Customers

```
client.search.customers(query: str) -> list[SearchMatch]
```

Customers of the organization of the scope whose email holds the text. Technical customers ([Bots](bot.md)) are never answered.

```python
for match in client.search.customers("jane"):
    print(match.id, match.label)  # CUSTOMER_UUID jane.doe@example.com
```

## CustomersDetailed

```
client.search.customersDetailed(query: str) -> list[CustomerMatch]
```

The same customers, found by email or by uuid, each read in full: a `CustomerMatch` is the `Customer` of [Customers](customer.md#list), without `alert`, which this answer does not carry.

```python
for customer in client.search.customersDetailed("jane"):
    print(customer.account.firstname, customer.identity.state)
```

## Collaborators

```
client.search.collaborators(query: str) -> list[SearchMatch]
```

People who hold a role above the plain customer one in the organization of the scope, whose email holds the text — one suggestion per person.

```python
matches = client.search.collaborators("@acme.com")
```

## CollaboratorsDetailed

```
client.search.collaboratorsDetailed(query: str) -> list[CollaborationMatch]
```

The **links** of those people — one match per active link of the organization of the scope, a person found by email or by uuid. The people on both ends of the link and the organization come whole.

```python
for link in client.search.collaboratorsDetailed("john"):
    lastname = link.collaborator.account.lastname if link.collaborator else None
    print(lastname, link.roles, link.organization.name)
```

### CollaborationMatch

A `Collaboration` of [Collaborators › get](collaborator.md#get), with these differences:

| Attribute | Type | Description |
|---|---|---|
| `isAvailable` | `bool` | `False` once the link is closed |
| `collaborator` | `MatchedPerson \| None` | The person the link attaches: a `Person` without `collaborations` |
| `manager` | `MatchedPerson \| None` | Whoever is responsible for them, read the same way |
| `organization` | `Organization` | The organization of the link, read in full |

## Accounts

```
client.search.accounts(query: str) -> list[SearchMatch]
```

Every person of the organization of the scope whose email holds the text — customers and collaborators alike.

```python
matches = client.search.accounts("doe")
```

## AccountsDetailed

```
client.search.accountsDetailed(query: str) -> list[Person]
```

The same people, found by email or by uuid, each read as [Collaborators › accounts](collaborator.md#accounts) answers them, with the links they hold.

```python
people = client.search.accountsDetailed("doe")
```

## Hubs

```
client.search.hubs(query: str) -> list[SearchMatch]
```

The hubs the caller is a member of whose name holds the text.

```python
matches = client.search.hubs("group")
```

## HubsDetailed

```
client.search.hubsDetailed(query: str) -> list[OrganizationHubBrief]
```

The same hubs, found by name or by uuid, read in full.

```python
for hub in client.search.hubsDetailed("group"):
    print(hub.name, hub.state)  # ACME Group ENABLED
```

## Organizations

```
client.search.organizations(query: str) -> list[SearchMatch]
```

The organizations the caller collaborates in, or administers through a hub, whose name holds the text.

```python
matches = client.search.organizations("acme")
```

## OrganizationsDetailed

```
client.search.organizationsDetailed(query: str) -> list[Organization]
```

The same organizations, found by name, uuid, registration number or VAT number, each read as [Organizations › get](organization.md#get) answers it.

```python
for organization in client.search.organizationsDetailed("FR12345678901"):
    print(organization.name, organization.registrationNumber)
```

## FindCustomer

```
client.search.findCustomer(value: str, by: str = 'uuid') -> SearchMatch | None
```

The customer whose uuid — or, with `by="login"`, whose email — **is** the value, compared without case. `None` when there is none, and for a value of a single character.

```python
customer = client.search.findCustomer("jane.doe@example.com", "login")

print(customer.id if customer else "no such customer")
```

Any other `by` is sent as is, and the API answers `400 invalid_index`.

## FindCollaborator

```
client.search.findCollaborator(value: str, by: str = 'uuid') -> SearchMatch | None
```

The collaborator whose uuid or email is the value — the same lookup among the collaborators.

```python
collaborator = client.search.findCollaborator("COLLABORATOR_UUID")
```

## FindHub

```
client.search.findHub(value: str, by: str = 'uuid') -> SearchMatch | None
```

The hub of the caller whose uuid or name (`by="name"`) is the value.

```python
hub = client.search.findHub("ACME Group", "name")
```

## FindOrganization

```
client.search.findOrganization(value: str, by: str = 'uuid') -> SearchMatch | None
```

The organization of the caller whose uuid, name, registration number or VAT number is the value — `by` is one of `uuid`, `name`, `registrationNumber`, `vat`. A convenient way to put a name on a uuid.

```python
organization = client.search.findOrganization("ORGANIZATION_UUID")

print(organization.label if organization else None)  # ACME
```

A value that holds a `/` cannot be looked up: it is sent encoded, and the API answers `404 not_found`.

## Errors

In addition to the [common errors](../errors.md#common-errors):

| Status | Code | Meaning |
|---|---|---|
| `400` | `invalid_index` | `by` is not one of the fields the lookup accepts |
| `403` | `forbidden_permission` | The caller does not hold the right this call needs in this organization |
| `403` | `identity_not_verified` | The identity file of the caller is not validated, and this organization asks for it |
| `403` | `unauthorized_user` | The `scope` is an organization the platform does not know |
| `404` | `not_found` | The value of a `find*` method holds a `/` |
| `410` | `organization_closed` | The organization is closed |

## Related

- [Customers](customer.md) — the customer behind a `SearchMatch` of `customers()`
- [Collaborators](collaborator.md) — the people and the links of an organization, page by page
- [Organizations](organization.md) — an organization read on its own
- [Hubs](hub.md) — a hub read on its own, its members and its organizations
- [Errors](../errors.md)
