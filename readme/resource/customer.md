# Customers

A customer is an end user of your organization on the BITGEN platform: a person (KYC) or a business (KYB) with a login, an identity file, settings and — once activated and verified — an EUR account, custody wallets, orders and staking positions. `client.customer` creates customers, lists them, reads or updates an account and lists its links; with a session, the compliance of your organization freezes an account, unfreezes it and writes its address. It is about the end users of your organization: the **bots** it runs for its own account are left out of `list()`, and are listed by [`client.bot`](bot.md).

Examples use `client`, a configured `BitgenClient` ([Configuration](../configuration.md)) — built with a session for `freeze`, `unfreeze` and `address` —, and `customer`, the `Created` returned by `create()`. A customer is designated by a `UserRef`: their uuid, or a model carrying it — `Created`, `Customer`, `Account` ([User references](../concepts.md#user-references)).

![Activation and identity: from the creation of a customer to the financial resources](../media/activation.svg)

## Methods

| Method | What it does | Returns |
|---|---|---|
| `create(...)` | Creates a customer — or, with a role, a collaborator — in your organization, and sends them the activation email | `Created` |
| `list(...)` | Lists the customers of your organization | `Page[Customer]` |
| `get(user)` | Reads one account: identity files, details, settings | `Account` |
| `update(user, ...)` | Updates the settings a key may write: theme, locale, notifications | `None` |
| `freeze(user)` | Freezes an account — a session of the compliance | `None` |
| `unfreeze(user)` | Unfreezes it: `ENABLED` again | `None` |
| `address(user, ...)` | Writes the postal address of an account — a session of the compliance | `None` |
| `collaborations(user, includeRevoked)` | The links of an account to organizations | `Page[Collaboration]` |

Models of this resource, under `bitgen.models`: `Created`, `Customer`, `CustomerAccount`, `AccountAddress`, `CustomerClient`, `CustomerAction`, `CustomerSetup`, `CustomerCollaborations`, `CollaboratorLink`, `ManagerLink`, `CustomerAlert`, `CustomerBusiness`, `Account`, `AccountNotifications`, `Identity` (`KycIdentity`, `KybIdentity`), `KycIdentityForm`, `KybIdentityForm`, `IdentityData`, `IdentityStep`, `Collaboration`, the `Notifications` input and the `UserRef` alias — and the constant classes `CustomerState`, `IdentityState`, `IdentityMode`, `Locale`, `OrganizationCategory`.

## Create

```
client.customer.create(email: str, manager: str | None = None, *, firstname: str | None = None, lastname: str | None = None, fin: str | None = None, needActivation: bool | None = None, notify: bool | None = None, canLogin: bool | None = None, locale: str | None = None, organization: str | None = None, role: str | None = None) -> Created
```

| Argument | Type | Description |
|---|---|---|
| `email` | `str` | Login of the customer — required |
| `manager` | `str \| None` | uuid of the collaborator of your organization who follows the person — required with an API key, refused before any request (`ValueError`) when missing or empty. With a session, the person signed in follows them and this value is not read — BITGEN's administrators excepted. The person is created in your organization |
| `firstname`, `lastname` | `str \| None` | Optional |
| `fin` | `str \| None` | Tax identification number of the customer — optional, 100 characters max |
| `needActivation` | `bool \| None` | Default `True`: BITGEN emails the customer an activation link and the account stays `CREATED` (the bank, custody, trading and staking resources do not accept it) until they activate. `False`: the account is usable right away and BITGEN sends no email — for an organization that handles activation and notifications with its own system, or through webhooks |
| `notify` | `bool \| None` | Default `True`: the customer receives BITGEN's emails (newsletter). `False`: none |
| `canLogin` | `bool \| None` | Default `True`: the customer may sign in to the BITGEN web application. `False`: they cannot, and the activation answers only their `uuid` instead of a session |
| `locale` | `str \| None` | `Locale.FR` (default) or `Locale.EN` — anything else is refused before any request |
| `organization` | `str \| None` | Category: `OrganizationCategory.CUSTOMER` (default) or `OrganizationCategory.B2B` — `B2B` also opens a KYB file. `BUSINESS` is reserved to BITGEN administrators: like any other value, the SDK refuses it before any request |
| `role` | `str \| None` | `CollaborationRole.USER` (default): a customer. `EMPLOYEE`, `DEV`, `RESPONSIBLE`, `COMPLIANCE`, `COMPLIANCE_ADMIN` or `ADMIN` make the person a collaborator, see below. Any other value is refused before any request |

```python
from bitgen.models import Locale, OrganizationCategory

customer = client.customer.create(
    "jean@valjean.fr",
    "MANAGER_UUID",
    firstname="Jean",
    lastname="Valjean",
    locale=Locale.FR,
    organization=OrganizationCategory.B2B,  # a business: a KYB file is opened too — CUSTOMER by default
)

print(customer.uuid)
```

By default the API creates the account and sends the customer an activation email. Until they click it, the account stays `CREATED` (`setup.needActivation` is `True`) and the bank, custody, trading and staking resources do not accept it — only `list`, where it appears as `CREATED`, and `get` see it ([Activation and identity](../concepts.md#activation-and-identity)).

```python
customer = client.customer.create(
    "jean@valjean.fr",
    "MANAGER_UUID",
    needActivation=False,  # you handle onboarding yourself
    notify=False,
)
```

With `needActivation=False` the account is usable right away and BITGEN sends no activation email — for an organization that handles activation and notifications with its own system, or through webhooks; with `notify=False` the customer receives no BITGEN email at all.

When the email already belongs to an active account whose KYC is validated, that account is **invited** to your organization instead of being created: a pending collaboration appears, a `customer.invitation.create` webhook is sent, and the attachment only takes effect once the person accepts. This holds whatever role you ask for. An active account without a validated KYC cannot be invited (`412 user_not_attachable`), a person who is already a **customer** of another organization cannot be invited as a customer (`409 user_already_assigned`) — being an employee elsewhere does not block anything —, a person already linked to your organization answers `409 collaboration_exists`, and an account still being created is refused for 14 days (`409 account_unavailable`).

With a role above `CollaborationRole.USER`, the person becomes a **collaborator** of your organization rather than a customer: `client.collaborator.list()` lists them, `client.customer.list()` does not.

```python
from bitgen.models import CollaborationRole

colleague = client.customer.create(
    "ada@acme.fr",
    "MANAGER_UUID",
    firstname="Ada",
    role=CollaborationRole.EMPLOYEE,
)
```

The role is given only if the manager holds it, or a higher one: otherwise the person is created — or invited — as a customer, without an error. With a session, the manager is the person signed in, and a role above their own is refused (`403 forbidden_role_above_editor`) — BITGEN's administrators excepted. A role above `CollaborationRole.USER` takes a seat in the user quota of your plan (`426 users_quota_exceeded` when none is left); the customer quota of your plan is checked too, for a collaborator as for a customer (`426 quota_exceeded`).

Returns a `Created`: the `uuid` of the customer — pass it as is to the other resources.

## List

```
client.customer.list(*, offset: int | None = None, limit: int | None = None, includeClosed: bool | None = None, manager: str | None = None) -> Page[Customer]
```

With an API key, the list answers the customers of the organization of the `scope`. With a session, it answers the customers of every organization the user collaborates in ([Sign in](auth.md)).

| Argument | Type | Description |
|---|---|---|
| `offset`, `limit` | `int \| None` | [Pagination](../concepts.md#pagination) |
| `includeClosed` | `bool \| None` | Also returns the `CLOSED` customers — default `False` ([Query booleans](../concepts.md#query-booleans)) |
| `manager` | `str \| None` | Only the customers whose direct manager is this collaborator (uuid) |

```python
page = client.customer.list(offset=0, limit=50)

for item in page.items:
    print(item.login, item.state)  # jean@valjean.fr ENABLED
```

Returns a page of `Customer`:

| Attribute | Description |
|---|---|
| `uuid`, `createdAt` | Identifier and creation time (epoch seconds) |
| `state` | `CustomerState.CREATED` (activation pending), `ENABLED`, `CLOSED` or `FROZEN` — a string; the `CustomerState` constants name the known values |
| `isAvailable` | `False` until the customer has activated their account, then `True` |
| `canLogin` | Whether the customer may sign in to the BITGEN web application |
| `login` | The email |
| `account` | `CustomerAccount`: `email`, `firstname`, `lastname`, `fin` (tax identification number), `birthdate` (date of birth, epoch seconds, or `None`), `phoneZone` and `phoneNumber` (dialing code, `+33` by default, and the number as an integer), `address` (`AccountAddress`: `uuid`, `address`, `state` — the state of the address record — or `None`), `referralCode` (the customer's own referral code, generated at creation) |
| `client` | `CustomerClient`: `roles` (platform roles of the account — always `ROLE_USER` for a customer), `hasTfa` (two-factor authentication enabled), `hasPhishing` (anti-phishing code enabled), `isValid` (`True` once the account has been activated) |
| `action.setup` | `CustomerSetup`: `theme` (theme of the BITGEN web application, `light` by default), `currency` (display currency, `EUR`), `locale` (language of the web application and of the emails: `Locale.FR` or `Locale.EN`), `choosenOrganization` (category chosen at signup: `OrganizationCategory.CUSTOMER`, `B2B` — a string, compare it with the constants), `needActivation` (activation email pending), `notify` (whether the customer accepts BITGEN emails), `onboarding` (whether the web onboarding has been completed) |
| `identity` | The KYC or KYB file of the customer ([Identity](#identity)) |
| `business` | The businesses of the customer, each with its KYB file: a list of `CustomerBusiness` (`identity`) |
| `collaborations.collaborator` | The customer's attachment to your organization, a list of `CollaboratorLink`: `uuid`, `state` (`WAIT` until activation, then `ENABLED`; `REVOKED` once removed), `roles` (`ROLE_USER` for a customer), `organization` (its name), `organizationUuid`, `manager` (uuid of the collaborator in charge of them) |
| `collaborations.manager` | Attachments where this account manages other people — always empty for a customer (a list of `ManagerLink`: `mandate`, `mandatedUntil`: CRM data, not needed for an integration) |
| `alert` | Active compliance alerts, a list of `CustomerAlert`: `uuid`, `state` (`OPEN`, `DECLARATED`, `CONFIRMED`), `severity` (`SUCCESS`, `WARNING`, `CRITICAL`), `sources` (the observations behind the alert — analysis data) |

## Get

```
client.customer.get(user: UserRef) -> Account
```

`user` is the customer, by uuid or by model ([User references](../concepts.md#user-references)).

```python
account = client.customer.get(customer)

print("activation pending" if account.setup.needActivation else "activated")
print(account.identity.state)  # VALIDATED once the verification is done
```

Returns an `Account`:

| Attribute | Description |
|---|---|
| `uuid` | The customer |
| `identity` | The KYC or KYB file of the customer ([Identity](#identity)) |
| `business` | The businesses of the customer, each with its KYB file: a list of `CustomerBusiness` |
| `account` | The same `CustomerAccount` as `Customer`, with `address` reduced to `uuid` and `address` (`state` is `None`) |
| `notifications` | `AccountNotifications` — email preferences: `login` (login-related emails), `newsletter` (BITGEN newsletter) |
| `setup` | The same `CustomerSetup` as `Customer.action.setup`: theme, display currency, language, category chosen at signup, activation pending, BITGEN emails accepted, onboarding completed |

An unknown customer answers `404 unknown_user`.

### Identity

`Identity` is the verification file of a person (`mode` `KYC`) or of a business (`KYB`). The questionnaire, the documents, their review and the renewal go through `client.identity` ([Identity](identity.md)): read the progress here. Whether a validated identity is required before the financial resources depends on your organization ([Activation and identity](../concepts.md#activation-and-identity)).

| Attribute | Description |
|---|---|
| `uuid` | The file |
| `state` | `IdentityState.CREATED`, `IN_PROGRESS`, `WAIT`, `PENDING`, `VALIDATED`, `REJECTED`, `FROZEN`, `EXPIRED` or `CLOSED` — a string; the `IdentityState` constants name the known values |
| `mode` | `IdentityMode.KYC` or `IdentityMode.KYB` — a string |
| `form` | On a `KycIdentity`, a `KycIdentityForm` — the answers of the KYC questionnaire: `european_residency` (boolean), `ppe` (politically exposed person, boolean), `ppp` (relative of a politically exposed person, boolean), `source_income`, `net_income`, `experience` (crypto experience); plus `score` (internal scoring) and `submittedAt`. On a `KybIdentity`, a `KybIdentityForm`: `activity` (business activity), `score`, `submittedAt` |
| `data.steps` | One `IdentityStep` per step, `status` and `submittedAt` — KYC: `info`, `selfie`, `identity`, `residency`; KYB: `info`, `kbis`, `status`, `domiciliation`, `rbe`. `selected`: `passport` or `id` on the step `identity`, `None` elsewhere. `history`: the decisions taken on the step, oldest first — `IdentityReview`: `action` (`validate`, `reject` or `request`), `reason` (or `None`), `at`, `by` (the uuid of the person who decided, or the name of the identity provider for an automatic check); an empty list until the first one |
| `data.verificationUrl` | URL of the identity verification when the provider hosts it, `None` otherwise |
| `data.hosted` | Whether the verification is hosted by the provider (`None` when the API does not say) |
| `data.notifications` | Internal flag |
| `validatedAt`, `expiresAt` | Epoch seconds, or `None` |
| `renewalNotifiedAt` | When the renewal reminder was sent (epoch seconds, or `None`) — an identity expires after 12 months (6 for a politically exposed person) |

`Identity` is a class hierarchy: a `KycIdentity` or a `KybIdentity`, each with its typed `form` — narrow with `isinstance`. A `mode` the SDK does not know yet gives a plain `Identity`, with the common fields only.

```python
from bitgen.models import KybIdentity, KycIdentity

identity = client.customer.get(customer).identity

if isinstance(identity, KycIdentity):
    print(identity.form.source_income)  # salary
elif isinstance(identity, KybIdentity):
    print(identity.form.activity)
```

## Update

```
client.customer.update(user: UserRef, *, theme: str | None = None, locale: str | None = None, notifications: Notifications | None = None) -> None
```

`user` is the customer, by uuid or by model.

| Argument | Type | Description |
|---|---|---|
| `theme` | `str \| None` | Theme of the BITGEN web application (`light` by default) |
| `locale` | `str \| None` | Language of the web application and of the emails: `Locale.FR` or `Locale.EN` — anything else is refused before any request |
| `notifications` | `Notifications \| None` | Email preferences, a dict `{"login": bool, "newsletter": bool}` (both keys optional) — `login` (login-related emails), `newsletter` (BITGEN newsletter) |

```python
from bitgen.models import Locale

client.customer.update(customer, locale=Locale.EN, notifications={"login": True, "newsletter": False})
```

These are the only settings an API key may write — the account details, the identity state and the address are not — and the SDK sends nothing else: an argument left to `None` is not sent. The API answers with an empty body; the method returns `None`.

## Freeze

```
client.customer.freeze(user: UserRef) -> None
```

`user` is the account, **by uuid** or by model — an email answers `404 unknown_user`. Needs a session of the compliance of the customer — the administrators and the compliance administrators of the organization, and a compliance officer for the customers of its branch ([Configuration](../configuration.md#session)); a client built on an API key gets a `ValueError` before any request.

**The freeze takes effect at once**: the account becomes `FROZEN`, every session of it ends, and its operations are refused until it is unfrozen. Freezing a frozen account changes nothing.

```python
client.customer.freeze(customer)
```

## Unfreeze

```
client.customer.unfreeze(user: UserRef) -> None
```

Makes the account `ENABLED`, with the same session — **whatever its state, frozen or not**: an account still awaiting its activation, frozen or never frozen, becomes `ENABLED` without it. Unfreeze only an account you froze, and freeze only an account that is active. Unfreezing an active account changes nothing.

```python
client.customer.unfreeze(customer)
```

## Address

```
client.customer.address(user: UserRef, *, address: str | None = None, uuid: str | None = None, main: str | None = None, asDefault: bool | None = None) -> None
```

`user` is the account, by uuid, email or model. Needs a session of the compliance of the customer — the administrators and the compliance administrators of the organization, and a compliance officer for the customers of its branch ([Configuration](../configuration.md#session)); a client built on an API key gets a `ValueError` before any request. The three forms of [`client.account.address()`](account.md#address): `address` alone writes the first address of the account, `uuid` with `address` rewrites that one, `main` makes an address already known the main one.

| Argument | Type | Description |
|---|---|---|
| `address` | `str \| None` | The address, as one line of text — alone, it writes the first address of the account |
| `uuid` | `str \| None` | With `address`: the address to rewrite |
| `asDefault` | `bool \| None` | With `uuid`: makes that one the main address |
| `main` | `str \| None` | Makes an address already known the main one |

```python
client.customer.address(customer, address="35 rue du Bac, 75007 Paris")
```

An account without an address yet takes `address` (`400 required_index_missing::address`), `uuid` and `main` playing no part. Once it has one, `address` alone answers `417 missing_address_identifier` — name the address to change with `uuid`, or choose the main one with `main` —, and an address of another account `404 unknown_address`.

## Collaborations

```
client.customer.collaborations(user: UserRef, *, includeRevoked: bool | None = None) -> Page[Collaboration]
```

`user` is the account, by uuid, email or model — with a key or a session.

| Argument | Type | Description |
|---|---|---|
| `includeRevoked` | `bool \| None` | Default `False`: the links that were revoked are left out; a link awaiting an answer — an invitation, or the account of a customer not yet activated — is never listed |

**Only the links to the organizations where the caller may read the collaborators are answered**: a key reads the link to its own organization, and gets an empty list without the right to read them ([Rights](apikeys.md#rights)). The list is not paginated: `count` is everything there is. Each item is a `Collaboration`, as [Collaborators](collaborator.md#get) answers it.

```python
links = client.customer.collaborations(customer)

print(links.items[0].organization.name)  # ACME
```

## Errors

In addition to the [common errors](../errors.md#common-errors):

| Status | `code` | Meaning |
|---|---|---|
| `400` | `invalid_fin` | `fin` (tax identification number) is longer than 100 characters, or not a scalar |
| `400` | `required_index_missing::address` | `address`: the account has none yet, and `address` is missing |
| `403` | `manager_not_in_scope` | `create`, with an API key: the manager is not an active collaborator of your organization |
| `403` | `forbidden_role_above_editor` | `create`, with a session: the role is above the one of the person signed in |
| `403` | `cannot_target_self` | `freeze`, `unfreeze`: the account is the caller's own |
| `403` | `forbidden_role` | `collaborations`, `address`, with a session: the person holds no role above this customer in your organization |
| `403` | `identity_not_verified` | `collaborations`, `address`, with a session: the identity file of the person is not validated, and your organization asks for it |
| `403` | `forbidden_account_freeze` | `freeze`: the caller is not the compliance of the customer |
| `403` | `forbidden_account_unfreeze` | `unfreeze`: the caller is not the compliance of the customer |
| `403` | `not_compliance` | `address`: the caller is not the compliance of the customer |
| `404` | `unknown_user` | Unknown customer, or one outside your organization (`get`, `freeze`…) — `freeze` and `unfreeze` take the uuid only; or unknown `manager` (`list`) |
| `404` | `unknown_address` | `address`: that address does not belong to the account |
| `409` | `user_already_assigned` | The person is already a **customer** of another organization. Being an employee elsewhere does not block anything: only the customer role is exclusive |
| `409` | `account_unavailable` | The email belongs to an account still being created (less than 14 days ago) |
| `409` | `collaboration_exists` | `create`: the email belongs to a person already linked to your organization |
| `412` | `user_not_attachable` | The email belongs to an active account without a validated KYC |
| `417` | `missing_address_identifier` | `address`: `address` alone on an account that has an address already, or none of `address`, `uuid` and `main` |
| `422` | `invalid_include_closed` | `includeClosed` is not a boolean value |
| `422` | `invalid_include_revoked` | `includeRevoked` is neither `True` nor `False` |
| `423` | `collaboration_lock_unavailable` | `create`: another call is writing the links of this person — send it again |
| `426` | `subscription_required` | `create`: your organization has no active subscription |
| `426` | `quota_feature_missing` | `create`: the plan of your organization carries no customer quota |
| `426` | `quota_exceeded` | `create`: the customer quota of your plan is reached |
| `426` | `users_quota_exceeded` | `create`, with a role above the customer one: the user quota of your plan has no seat left |

## Related

- [User references](../concepts.md#user-references) — uuid or a model with a `uuid`
- [Activation and identity](../concepts.md#activation-and-identity) — what a customer can do before and after activation, and when a validated identity is required
- [Bank accounts](bank.md) — the EUR account of a customer
- [Custody wallets](custody.md) — their crypto wallets
- [Identity](identity.md) — the questionnaire, the documents and their review, the renewal of a file
- [Compliance alerts](alert.md) — the other way a customer is blocked
- [Collaborators](collaborator.md) — the shape of a link
- [Webhooks](webhooks.md) — `user.created` and the `user.identity.*` events
