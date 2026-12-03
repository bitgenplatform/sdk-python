# Collaborators

The people of an organization and the roles they hold. A **collaboration** is the link between a person and an organization: it carries roles, someone responsible for them, a state, and sometimes the invitation that opened it.

Two methods answer the **people** with their links, the others work on **one link** at a time. A link in `CollaborationState.WAIT` is an invitation under way, and [Invitations](invitation.md) is what answers it.

Examples use `client`, a `BitgenClient` configured with a login and a password ([Configuration](../configuration.md#session)).

## Methods

| Method | What it does | Returns |
|---|---|---|
| `list(...)` | The collaborators reachable, with their links | `Page[Collaborator]` |
| `accounts(...)` | Every person reachable, customers included | `Page[Person]` |
| `collaborations(organization, ...)` | The active links of one organization | `Page[Collaboration]` |
| `get(organization, collaboration)` | One link | `Collaboration` |
| `add(organization, collaborator, roles)` | Attaches a person to an organization | `Created` |
| `assign(organization, collaborator, ...)` | Adds a role, names who is responsible | `Created` |
| `update(organization, collaboration, ...)` | Replaces the roles, or who is responsible | `None` |
| `remove(organization, collaboration, ...)` | Revokes a link | `None` |
| `removeRole(organization, collaboration, role)` | Takes one role off a link | `None` |

Models of this resource, importable from `bitgen.models`: `Collaboration`, `Collaborator`, `Person`, `CollaborationRef`, `CollaborationMember`, `CollaborationOrganization`, `CollaborationInvitation`, `CollaborationLink`, `PendingInvitation`, `CollaborationRole`, `CollaborationState`.

The roles of a link go from `CollaborationRole.USER` to `CollaborationRole.ADMIN` by growing weight, and nobody hands out a role above their own. `CollaborationRole.OWNER` is read here, never written: ownership moves with the organization itself ([Organizations](organization.md#update)).

## List

```
client.collaborator.list(*, offset: int | None = None, limit: int | None = None, includeClosed: bool | None = None, strict: bool | None = None, manager: str | None = None) -> Page[Collaborator]
```

| Argument | Type | Description |
|---|---|---|
| `offset` | `int \| None` | Default 0 |
| `limit` | `int \| None` | Default 10, up to 50 |
| `includeClosed` | `bool \| None` | Default `False`: the accounts that were closed are left out |
| `strict` | `bool \| None` | Bounds the answer to the scope of the client, and to what the caller may see inside it |
| `manager` | `str \| None` | Only the people this collaborator is responsible for |

The people who hold a role above the plain customer one. **A signed-in person reads every organization they administer at once**, and the scope of the client changes nothing to it; `strict` is what bounds the answer to that one organization, and leaves out the people who outrank the caller. A client built on an API key always reads its own organization.

```python
collaborators = client.collaborator.list(limit=50)

print(collaborators.count)  # 1
print(collaborators.items[0].collaborations.collaborator[0].roles)  # ['ROLE_EMPLOYEE']
```

A `Collaborator` carries the account of the person, their identity file, their settings, and `collaborations`:

| Attribute | Description |
|---|---|
| `collaborations.collaborator` | The links where they are the collaborator, as `CollaboratorLink` |
| `collaborations.manager` | The links where they are the one responsible, as `ManagerLink` |

**Links awaiting an answer show on both ends**: a person invited carries a `WAIT` link among their own, and whoever invited them carries the same `uuid` among the links they are responsible for, with the email of the invited in `account`. Only revoked links are left out. That is how an interface lists the invitations under way.

## Accounts

```
client.collaborator.accounts(*, offset: int | None = None, limit: int | None = None, includeClosed: bool | None = None, strict: bool | None = None, manager: str | None = None) -> Page[Person]
```

Same arguments, same rules, and every person instead of the collaborators alone: the customers of the organization are there too. A `Person` is a `Collaborator` plus `isAvailable`, which turns `False` once the account is closed.

```python
people = client.collaborator.accounts(strict=True)

print(people.count)  # 1
print(people.items[0].bot)  # False
```

## Collaborations

```
client.collaborator.collaborations(organization: OrganizationRef, *, offset: int | None = None, limit: int | None = None) -> Page[Collaboration]
```

The **active** links of one organization — neither the ones awaiting an answer, nor the revoked ones.

```python
links = client.collaborator.collaborations("ORGANIZATION_UUID", limit=50)

print(links.count)  # 1
print(links.items[0].collaborator.login if links.items[0].collaborator else None)  # jean@valjean.fr
```

## Get

```
client.collaborator.get(organization: OrganizationRef, collaboration: CollaborationRef) -> Collaboration
```

The rights are judged on the organization **of the link**, which the organization given is not compared to.

```python
link = client.collaborator.get("ORGANIZATION_UUID", "COLLABORATION_UUID")

print(link.roles)  # ['ROLE_EMPLOYEE']
print(link.manager.login if link.manager else None)  # manager@acme.fr
```

Returns a `Collaboration`:

| Attribute | Description |
|---|---|
| `uuid` | Identifier of the link — what the invitation methods take |
| `createdAt` | Epoch seconds |
| `state` | `ENABLED`, `WAIT` while an invitation awaits an answer, `REVOKED` once taken off |
| `collaborator` | The person attached, as a `CollaborationMember` |
| `manager` | Who is responsible for them, or `None` |
| `organization` | The organization of the link, with its hub and its owner |
| `invitation` | The invitation that opened the link, while it is unanswered |
| `roles` | The roles the link carries |
| `mandate`, `mandatedAt` | The mandate given, and when |

## Add

```
client.collaborator.add(organization: OrganizationRef, collaborator: str, roles: Sequence[str]) -> Created
```

| Argument | Type | Description |
|---|---|---|
| `collaborator` | `str` | Who is attached: their uuid, or their email |
| `roles` | `Sequence[str]` | The roles of the link — values of `CollaborationRole` |

**The link is active at once, with nothing to accept**: invitations are opened by the creation of a customer on an account that already exists ([Customers](customer.md#create)).

On a link that already exists, **exactly one role** is accepted, and it is added to those in place — several at once answer `409 collaboration_exists`. A role above the plain customer one takes a seat in the plan of the organization.

```python
from bitgen.models import CollaborationRole

link = client.collaborator.add("ORGANIZATION_UUID", "CUSTOMER_UUID", [CollaborationRole.EMPLOYEE])

print(link.uuid)  # COLLABORATION_UUID
```

## Assign

```
client.collaborator.assign(organization: OrganizationRef, collaborator: str, *, role: str | None = None, manager: str | None = None) -> Created
```

| Argument | Type | Description |
|---|---|---|
| `collaborator` | `str` | The person whose link is changed |
| `role` | `str \| None` | A role to add to those in place |
| `manager` | `str \| None` | Who becomes responsible for them |

Works on a link that already exists, and brings it back to life if it was revoked. At least one of `role` and `manager` is needed. Whoever becomes responsible holds at least `CollaborationRole.EMPLOYEE` in the organization.

```python
client.collaborator.assign("ORGANIZATION_UUID", "CUSTOMER_UUID", manager="MANAGER_UUID")
```

## Update

```
client.collaborator.update(organization: OrganizationRef, collaboration: CollaborationRef, *, roles: Sequence[str] | None = None, manager: str | None = None) -> None
```

| Argument | Type | Description |
|---|---|---|
| `roles` | `Sequence[str] \| None` | **Replaces** the roles of the link |
| `manager` | `str \| None` | Who becomes responsible — `"none"` detaches whoever was |

At least one of the two is needed. Taking `CollaborationRole.OWNER` off the last owner of an organization answers `409 cannot_remove_last_owner`.

```python
from bitgen.models import CollaborationRole

client.collaborator.update("ORGANIZATION_UUID", "COLLABORATION_UUID", roles=[CollaborationRole.COMPLIANCE])
```

## Remove

```
client.collaborator.remove(organization: OrganizationRef, collaboration: CollaborationRef, *, rebalanceTo: str | None = None) -> None
```

| Argument | Type | Description |
|---|---|---|
| `rebalanceTo` | `str \| None` | Who takes over the people this collaborator was responsible for |

Revokes the link. When the person was responsible for others, `rebalanceTo` is needed, and whoever takes over holds at least `CollaborationRole.EMPLOYEE` in every organization concerned.

```python
client.collaborator.remove("ORGANIZATION_UUID", "COLLABORATION_UUID", rebalanceTo="OTHER_UUID")
```

## RemoveRole

```
client.collaborator.removeRole(organization: OrganizationRef, collaboration: CollaborationRef, role: str) -> None
```

Takes one role off the link. A role the link does not carry changes nothing. **Taking the last one revokes the link.** This call asks for no `rebalanceTo`: the links the person was responsible for leave their branch, and the person stays named as their manager. Hand them over with [Assign](#assign) before taking the last role off, when someone else should take them — [Remove](#remove) is the call that asks for a successor.

```python
from bitgen.models import CollaborationRole

client.collaborator.removeRole("ORGANIZATION_UUID", "COLLABORATION_UUID", CollaborationRole.COMPLIANCE)
```

## Errors

In addition to the [common errors](../errors.md#common-errors):

| Status | Code | Meaning |
|---|---|---|
| `400` | `invalid_collaboration_roles` | No role was given |
| `400` | `invalid_collaboration_role` | One of the roles given is not a role of the platform |
| `400` | `nothing_to_assign` | Neither `role` nor `manager` was given |
| `400` | `nothing_to_update` | Neither `roles` nor `manager` was given |
| `403` | `forbidden_role_out_of_range` | The role given is outside what a collaboration carries |
| `403` | `forbidden_role_above_editor` | The role given is above the one the caller holds |
| `403` | `forbidden_role` | The caller does not hold enough in this organization |
| `403` | `unknown_scope` | No organization to judge the role against |
| `403` | `missing_scope` | The answer was bounded to the scope, and the client carries none |
| `403` | `insufficient_role` | The caller administers no organization |
| `403` | `identity_not_verified` | The identity file of the caller is not validated, and this organization asks for it |
| `403` | `editor_not_superior_to_collaborator` | The caller does not outrank the person aimed at |
| `403` | `editor_not_superior_to_current_manager` | Whoever is responsible today outranks the caller |
| `403` | `bot_collaboration_locked` | The person aimed at is a bot: its link is BITGEN's to change |
| `404` | `unknown_collaboration` | No such link |
| `404` | `unknown_organization` | No such organization |
| `404` | `unknown_user` | No such account |
| `404` | `unknown_manager` | The person named to be responsible has no account |
| `404` | `unknown_role` | No such role on the platform |
| `406` | `collaboration_cycle_detected` | Whoever becomes responsible is already below the person aimed at |
| `409` | `collaboration_exists` | The link exists, and more than one role was given |
| `409` | `user_already_assigned` | A plain customer belongs to one organization only |
| `409` | `cannot_remove_last_owner` | An organization keeps at least one owner |
| `410` | `organization_closed` | The organization is closed |
| `412` | `collaborator_not_enabled` | The person aimed at is not an active account |
| `412` | `collaborator_identity_blocked` | Their identity file is blocked |
| `412` | `manager_insufficient_role` | Whoever becomes responsible does not hold enough in the organization |
| `412` | `unable_to_delete_has_managed_collaborations` | The person is responsible for others, and `rebalanceTo` is missing |
| `412` | `rebalance_target_insufficient_role` | Whoever takes over does not hold enough |
| `422` | `invalid_include_closed` | `includeClosed` is neither `True` nor `False` |
| `422` | `invalid_strict` | `strict` is neither `True` nor `False` |
| `423` | `collaboration_lock_unavailable` | Another call is writing this person's links: send it again |
| `426` | `subscription_required` | The organization has no active subscription |
| `426` | `quota_feature_missing` | Its plan carries no seat quota |
| `426` | `users_quota_exceeded` | Its plan has no seat left |
| `431` | `collaboration_path_too_long` | The chain of responsibility is too deep |

## Related

- [Invitations](invitation.md) — answering and resending the links awaiting an answer
- [Organizations](organization.md) — the organizations these links attach to
- [Your account](account.md) — the links of the signed-in person
- [Customers](customer.md) — the end users of the organization
- [Errors](../errors.md)
