# Your account

The account of the person the client is signed in as: what they see of themselves, what they may change, and the public calls that surround a session — a forgotten password, and signing up. An account of someone else is read and written through [Customers](customer.md).

Everything here but the four public calls needs a session ([Sign in](auth.md)): a client built on an API key is refused before any request is sent, with a `ValueError`.

Examples use `client`, a `BitgenClient` configured with a login and a password ([Configuration](../configuration.md#session)).

## Methods

| Method | What it does | Returns |
|---|---|---|
| `get()` | The whole account: identity file, organizations, settings, security, session | `Me` |
| `update(...)` | Theme, language, notifications, email, tax number | `None` |
| `address(...)` | The postal address of the account | `None` |
| `password(oldPassword, password)` | Changes the password — **every session of the account ends** | `None` |
| `tfa(mode, code, secret)` | Turns the second factor on or off | `None` |
| `phishing(phishing)` | The anti-phishing sentence of the account | `None` |
| `collaborations(includeRevoked)` | The links to the organizations the person works in | `Page[Collaboration]` |
| `close(rebalanceTo)` | Closes the account | `None` |
| `requestPasswordReset(login)` | Emails the link that sets a new password — no credentials sent | `None` |
| `resetPassword(code, password)` | Sets the new password with the code of that email — no credentials sent | `None` |
| `register(login, password, ...)` | Signs up a new account — no credentials sent | `Created` |
| `activate(...)` | Activates an account, and answers the session it opened | `AuthSession \| None` |

Models of this resource, importable from `bitgen.models`: `Me`, `MeClient`, `MeTfa`, `MeSession`, `TfaMode`.

## Get

```
client.account.get() -> Me
```

The richest answer the API gives about a person, and the only one that carries their organizations, their security and their session — reading the account of someone else answers less ([Customers](customer.md#get)). It goes with or without a scope: it is where a client carrying a `token` finds the organizations to choose from ([Scope](../configuration.md#scope)).

```python
me = client.account.get()

print(me.account.email)  # jean@valjean.fr
print(len(me.organizations))  # 1
print(me.client.hasTfa)  # False
```

Returns a `Me`:

| Attribute | Description |
|---|---|
| `uuid` | Identifier of the person |
| `identity` | Their KYC or KYB file ([Activation and identity](../concepts.md#activation-and-identity)) |
| `business` | The identity files of the businesses they own |
| `organizations` | The organizations they work in — empty when there are none |
| `account` | Email, names, tax number, birthdate, phone, address, referral code |
| `notifications` | `login`: an email on every sign-in; `newsletter`: BITGEN's news |
| `client` | Roles held on the platform, and the state of the security of the account |
| `setup` | Theme, currency, language, and whether the account still awaits activation |
| `session` | When the session in use started and ends, and whether it was opened for a week |

An organization of `organizations` is a `UserOrganization`: the organization itself ([Organizations](organization.md#get)) plus the `collaboration` that attaches the person to it — its `uuid`, its `roles`, and a `state` of `CollaborationState.ENABLED` or `CollaborationState.WAIT`. **A `WAIT` link is an invitation awaiting an answer**, and its `invitation` says who it was sent to; that `uuid` is what [Invitations](invitation.md) take.

`client.tfa` is filled **only while the second factor is off**: a secret and the URI an authenticator reads, drawn again on every read. Show the one you read, then confirm that very one with `tfa()`.

## Update

```
client.account.update(*, theme: str | None = None, locale: str | None = None, notifications: Notifications | None = None, email: str | None = None, fin: str | None = None) -> None
```

| Argument | Type | Description |
|---|---|---|
| `theme` | `str \| None` | Theme of the web application |
| `locale` | `str \| None` | `Locale.FR` or `Locale.EN` — language of the application and of the emails |
| `notifications` | `Notifications \| None` | `{"login": bool, "newsletter": bool}` — what BITGEN emails the person |
| `email` | `str \| None` | Changes the email, and the login with it |
| `fin` | `str \| None` | Tax identification number, 100 characters max |

A field left out keeps its value. Names, phone and address are not of this call: BITGEN leaves them to the compliance of the organization.

```python
from bitgen.models import Locale

client.account.update(theme="dark", locale=Locale.EN, notifications={"newsletter": False})
```

An email another account already holds answers `409 email_already_used`.

## Address

```
client.account.address(*, address: str | None = None, uuid: str | None = None, main: str | None = None, asDefault: bool | None = None) -> None
```

| Argument | Type | Description |
|---|---|---|
| `address` | `str \| None` | The address, as one line of text |
| `uuid` | `str \| None` | The address to rewrite, where the account has several |
| `main` | `str \| None` | Makes an address already known the main one |
| `asDefault` | `bool \| None` | With `uuid`: makes that one the main address |

Three forms, and the API says which one it got: `address` alone writes the first address of the account, `uuid` with `address` rewrites that one, `main` promotes one. BITGEN opens this call to the compliance of the organization.

```python
client.account.address(address="35 rue du Bac, 75007 Paris")
```

## Password

```
client.account.password(oldPassword: str, password: str) -> None
```

**Every session of the account ends**, the one that made the call included: the next call signs in again with the credentials of the configuration, so a client built on a login and a password keeps working — one built on a token alone does not, and needs the new one.

```python
client.account.password("CURRENT_PASSWORD", "NEW_PASSWORD")
```

Neither password ever appears in a `BitgenError`, whatever the API answers.

## Tfa

```
client.account.tfa(mode: str, code: str, secret: str | None = None) -> None
```

| Argument | Type | Description |
|---|---|---|
| `mode` | `str` | `TfaMode.ENABLED` turns it on, `TfaMode.DISABLED` off |
| `code` | `str` | The six digits of the authenticator of the person |
| `secret` | `str \| None` | Turning it on: the secret read in `get()` |

```python
from bitgen.models import TfaMode

me = client.account.get()
# show me.client.tfa.qrc as a QR code, then confirm with the code it produces
if me.client.tfa is not None:
    client.account.tfa(TfaMode.ENABLED, "123456", me.client.tfa.secret)
```

Once it is on, a sign-in answers a session that waits: the code goes to `client.auth.tfa(code)` ([Sign in](auth.md#tfa)).

## Phishing

```
client.account.phishing(phishing: str) -> None
```

The sentence BITGEN repeats in its emails, so the person recognizes them.

```python
client.account.phishing("blue horse battery")
```

## Collaborations

```
client.account.collaborations(*, includeRevoked: bool | None = None) -> Page[Collaboration]
```

| Argument | Type | Description |
|---|---|---|
| `includeRevoked` | `bool \| None` | Default `False`: the links that were revoked are left out |

The active links of the person, as whole `Collaboration` models ([Collaborators](collaborator.md#get)) — the list is not paginated. **Links awaiting an answer are not here**: they are in `get()`, among the organizations. The links of someone else are read with `client.customer.collaborations()` ([Customers](customer.md#collaborations)).

```python
links = client.account.collaborations()

print(links.count)  # 1
print(links.items[0].roles)  # ['ROLE_EMPLOYEE']
```

## Close

```
client.account.close(*, rebalanceTo: str | None = None) -> None
```

| Argument | Type | Description |
|---|---|---|
| `rebalanceTo` | `str \| None` | Who takes over the people this account was responsible for |

Closes the account. BITGEN keeps this call for its own administrators: a person cannot close their own account through the API.

## RequestPasswordReset

```
client.account.requestPasswordReset(login: str) -> None
```

Emails that account a link, good for **fifteen minutes**. **No credentials are sent**, and the answer is the same whether the account exists or not, whether an email went out or not: the call never says who has an account.

```python
client.account.requestPasswordReset("jean@valjean.fr")
```

## ResetPassword

```
client.account.resetPassword(code: str, password: str) -> None
```

**No credentials are sent.** Every session of the account ends. Only two refusals come out of this call — `411 bad_password` on a password too weak, and `424 account_resources_locked` past the fifteen minutes; anything else answers as if it had worked, and changes nothing.

```python
client.account.resetPassword("CODE_FROM_THE_EMAIL", "NEW_PASSWORD")
```

## Register

```
client.account.register(login: str, password: str, *, referral: str | None = None, locale: str | None = None) -> Created
```

| Argument | Type | Description |
|---|---|---|
| `login` | `str` | Email of the account to open — it becomes its login |
| `password` | `str` | Its password |
| `referral` | `str \| None` | Referral or invitation code, where BITGEN asks for one |
| `locale` | `str \| None` | `Locale.FR` (default) or `Locale.EN` |

Signs up an account of its own, which then activates itself with the code BITGEN emails it. **No credentials are sent**, and this is never how a customer of your organization is created — that is `client.customer.create()` ([Customers](customer.md#create)).

```python
created = client.account.register("jean@valjean.fr", "THEIR_PASSWORD")

print(created.uuid)  # CUSTOMER_UUID
```

`410 register_service_closed` says BITGEN does not take sign-ups on this platform.

## Activate

```
client.account.activate(*, code: str | None = None, hash: str | None = None, uuid: str | None = None, password: str | None = None) -> AuthSession | None
```

| Argument | Type | Description |
|---|---|---|
| `code` | `str \| None` | Activation code of the email, for an account that signed up |
| `hash` | `str \| None` | The other half of the link, where the email carries both |
| `uuid` | `str \| None` | With `hash` and `password`: the account whose password is being set |
| `password` | `str \| None` | The password to set, for an account an organization created |

**No credentials are sent.** Two forms: an account that signed up on its own activates with its `code`, and an account an organization created sets its password with `uuid`, `hash` and `password`. Activating also accepts the invitation of the organization that created the account, if there was one.

The answer is the session the API opened — carry it with `client.auth.use()` — or `None` when BITGEN only confirmed the account, which happens for an account that may not sign in. That session carries the `organizations` of the account, as a sign-in does ([Sign in](auth.md#login)). Like the other public calls, it goes without a scope.

```python
session = client.account.activate(code="CODE_FROM_THE_EMAIL")

if session is not None:
    client.auth.use(session.token)  # the client carries that session from now on
```

## Errors

In addition to the [common errors](../errors.md#common-errors):

| Status | Code | Meaning |
|---|---|---|
| `400` | `invalid_fin` | The tax number is longer than 100 characters |
| `400` | `invalid_password_strength` | The new password does not hold the policy of the platform |
| `400` | `invalid_tfa_secret` | The secret given is not the Base32 secret just read |
| `401` | `invalid_old_password` | The password in use does not match |
| `401` | `tfa_corrupted` | BITGEN cannot read the secret stored for this account |
| `403` | `platform_admin_required` | Closing an account is kept for BITGEN's administrators |
| `403` | `not_compliance` | The address of an account is written by the compliance of its organization |
| `403` | `bad_referrer` | The referral code given designates nobody |
| `404` | `unknown_address` | That address does not belong to the account |
| `404` | `unknown_user` | No such account, or it is outside the scope in use |
| `406` | `bad_identity_state` | The state given for an identity file is not one of its states |
| `406` | `account_unavailable` | The activation link designates nobody |
| `409` | `account_unavailable` | An account already holds this email |
| `409` | `email_already_used` | Another account already holds this email |
| `409` | `tfa_already_enabled` | The second factor is already on |
| `410` | `register_service_closed` | BITGEN does not take sign-ups on this platform |
| `410` | `account_unavailable` | The account was created too long ago to be activated now |
| `411` | `bad_password` | The password does not hold the policy of the platform |
| `412` | `account_unavailable` | The account does not await an activation |
| `417` | `missing_address_identifier` | `address` alone on an account that has an address already, or none of `address`, `uuid` and `main` |
| `417` | `bad_code` | The activation code does not match |
| `422` | `invalid_include_revoked` | `includeRevoked` is neither `True` nor `False` |
| `423` | `service_restricted` | BITGEN only takes sign-ups that carry a referral code |
| `424` | `account_resources_locked` | The code for a new password is past its fifteen minutes |

## Related

- [Sign in](auth.md) — opening the session these calls need
- [Organizations](organization.md) — the organizations of the account
- [Collaborators](collaborator.md) — the people of an organization and their roles
- [Invitations](invitation.md) — answering an invitation read in `get()`
- [Customers](customer.md) — the account of someone else
- [Errors](../errors.md)
