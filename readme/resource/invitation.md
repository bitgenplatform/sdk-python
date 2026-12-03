# Invitations

An invitation is opened when an organization attaches an account that **already exists**: the link waits, BITGEN emails the person, and they accept or decline. An account created from scratch has no invitation — it joins the organization by activating itself ([Your account](account.md#activate)).

These methods take the **link**, not the invitation: the `collaboration` of an organization of `client.account.get()`, or a link in `CollaborationState.WAIT` of `client.collaborator.list()`.

Two emails, two cases — which one to send again depends on how the person reached your organization:

| The person | What they received | To send it again |
|---|---|---|
| Already had an account, and your organization attached it | An **invitation**, to accept or decline | [`resend(collaboration)`](#resend), with the link |
| Was created by your organization, and never activated | An **activation** email | [`resendActivation(user)`](#resendactivation), with the customer |

Examples use `client`, a `BitgenClient` configured with a login and a password ([Configuration](../configuration.md#session)).

## Methods

| Method | What it does | Returns |
|---|---|---|
| `accept(collaboration)` | Accepts one's own invitation: the link becomes active | `None` |
| `decline(collaboration)` | Declines it: the link is revoked | `None` |
| `resend(collaboration)` | Emails the invitation again | `None` |
| `resendActivation(user)` | Emails the **activation** link again, for an account that never activated | `Created` |

Models used by this resource, importable from `bitgen.models`: `Collaboration`, `CollaborationLink`, `CollaborationRef`, `InvitationAction`, `Created`.

Accepting and declining need a session: they are the person's own answer, and a client built on an API key is refused before any request is sent. Resending is open to both.

## Accept

```
client.invitation.accept(collaboration: CollaborationRef) -> None
```

The link becomes active, and **the invitation is destroyed**: resending it afterwards answers `404 unknown_invitation`, and the link is then read without one. Whoever is responsible for the person is emailed.

```python
from bitgen.models import CollaborationState

me = client.account.get()

for organization in me.organizations:
    if organization.collaboration.state == CollaborationState.WAIT:
        client.invitation.accept(organization.collaboration.uuid)
```

Only the person invited answers their own invitation: anybody else gets `403 forbidden_invitation_action`.

## Decline

```
client.invitation.decline(collaboration: CollaborationRef) -> None
```

The link is revoked and the invitation destroyed. Nobody is emailed.

```python
client.invitation.decline("COLLABORATION_UUID")
```

## Resend

```
client.invitation.resend(collaboration: CollaborationRef) -> None
```

Emails the invitation again to the person invited. Open to whoever is responsible for the link and to the compliance of the organization.

```python
from bitgen.models import CollaborationState

people = client.collaborator.list(strict=True)

for person in people.items:
    for link in person.collaborations.manager:
        if link.state == CollaborationState.WAIT:
            client.invitation.resend(link.uuid)
```

A link that no longer waits answers `412 invitation_not_waiting`.

## ResendActivation

```
client.invitation.resendActivation(user: UserRef) -> Created
```

The other half of the subject: an account the organization created and that never activated gets its **activation** email again — useful right after a customer was created ([Customers](customer.md#create)).

```python
sent_to = client.invitation.resendActivation(customer)

print(sent_to.uuid)  # CUSTOMER_UUID
```

An account already activated answers `412 not_pending_activation`, and one outside the organization `404 unknown_customer`.

## Errors

In addition to the [common errors](../errors.md#common-errors):

| Status | Code | Meaning |
|---|---|---|
| `400` | `invalid_action` | The answer sent is neither accepting nor declining |
| `403` | `api_cannot_action_invitation` | An invitation is answered by the person, not by a key |
| `403` | `forbidden_invitation_action` | The invitation was not sent to the caller |
| `403` | `identity_not_verified` | The identity file of the caller is not validated, and this organization asks for it |
| `404` | `unknown_collaboration` | No such link |
| `404` | `unknown_invitation` | The link carries no invitation — it was answered, or never had one |
| `404` | `unknown_customer` | No such account in the organization |
| `412` | `invitation_not_waiting` | The link no longer awaits an answer |
| `412` | `organization_not_enabled` | The organization that invited is not active |
| `412` | `not_pending_activation` | The account has already activated |

## Related

- [Your account](account.md) — where the invitations received are read
- [Collaborators](collaborator.md) — where the invitations sent are read
- [Customers](customer.md) — creating a customer, which is what opens an invitation
- [Errors](../errors.md)
