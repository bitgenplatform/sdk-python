# Configuration

A `BitgenClient` is built once per set of credentials and reused — it can be shared between threads: it holds those credentials, the target environment, the request timeout and, with a login and a password, the session it opened ([Session](#session)). Its arguments are keyword-only.

```python
from bitgen import BitgenClient, Env

client = BitgenClient(
    scope="YOUR_ORGANIZATION_SCOPE",
    apiKey="YOUR_API_KEY",
    env=Env.PRODUCTION,  # default
    timeout=30,  # seconds, default 30
)
```

## Credentials

`scope` is the uuid of your organization. It travels as the `BITGEN-Scope` header, and it is the organization the SDK uses wherever the API expects yours. With a key it is always given, and the API checks it is the organization that owns the key, refusing the call otherwise. With a session it says which of the organizations the user collaborates in the call is made in, and it may come later: the user signs in first, and the application chooses among the organizations of the session ([Scope](#scope)).

What authenticates the calls comes in **exactly one** of three ways:

| Way | Arguments | For |
|---|---|---|
| API key | `apiKey` | A server-to-server integration. The raw key, shown once when an administrator of the organization creates it — in the BITGEN interface, or with `client.apikeys.create()` and a session ([API keys](resource/apikeys.md#create)). Travels as the `Api-key` header. |
| User | `login`, `password`, `remember` | An interface of your own, where each person acts under their own account: the SDK signs in and the calls carry the rights of that user ([Session](#session)). |
| Session already open | `token` | A session opened earlier — by this SDK or elsewhere — whose token you kept ([Session already open](#session-already-open)). |

Giving none of them, or two, raises a `ValueError` from the constructor ([Validation](#validation)).

A missing key, an unknown, revoked or expired key, or a `scope` that is not the key's organization, is refused with a `401` ([Common errors](errors.md#common-errors)).

## Session

With `login` and `password`, the SDK signs in on `client.auth.login()` — or on the first call, once an organization is chosen —, carries the token of the session on every request as `Authorization: Bearer`, and signs in again when the session has run out. A session lasts an hour, or a week with `remember=True`.

```python
from bitgen import BitgenClient

client = BitgenClient(
    login="user@example.com",
    password="THEIR_PASSWORD",
    remember=True,  # a week instead of an hour, default False
)
```

Signing in answers the organizations of the user, and the application gives the one it chooses to `client.useScope()` ([Sign in](resource/auth.md#methods)).

A client shared between threads opens **one** session, not one per thread: signing in, renewing and signing out are serialized, the threads that waited carrying the session the first of them obtained.

The rights of the calls are then those the user holds, not those of a key, and the `scope` is read for what it says — a key only has to match its own organization. The routes that aim at a customer — their EUR account, their wallets, their account — require that customer to belong to the organization of the `scope`: `403 forbidden_role` otherwise, `404 unknown_user` on the account routes. Listing the customers answers what is attached to the user: the customers of every organization they collaborate in. An account carrying a second factor needs its code before anything else goes through, and the whole of it — the session, its token, the sign-out — is `client.auth` ([Sign in](resource/auth.md)).

`login` and `password` travel in a body, never in a header or a URL: any non-empty string goes, accents included.

## Session already open

`token` is a session token already obtained — from `client.auth.session()` of another client, or from a sign-in made elsewhere. The SDK sends it as is and never signs in: when the API refuses it, the call fails with `401 token_missmatch` ([Sign in › Errors](resource/auth.md#errors)), as the SDK has no password to open another session with. Keep the organization chosen with the token and give it as `scope`; without it, `client.account.get()` reads the organizations to choose from again.

```python
from bitgen import BitgenClient

client = BitgenClient(
    scope="YOUR_ORGANIZATION_SCOPE",
    token="A_SESSION_TOKEN",
)
```

## Scope

With a key, `scope` is the organization of the key and is given to the constructor. With a session it may come later: signing in answers the organizations of the user — `organizations` of the session ([Sign in](resource/auth.md#login)) —, the application chooses one, the only one or the one the person picks, and gives it with `client.useScope()`. Until then, a call that works in an organization raises a `ValueError` before any request is sent, the sign-in included. These go without: `client.auth` — signing in, the second factor, signing out —, `client.account.get()`, and the public calls of [Your account](resource/account.md) — a forgotten password, signing up, an activation.

`client.useScope()` also moves the following calls to another organization — the credentials stay as they are. For a user who belongs to several, it is how one client serves them all; for a key, the organization is the key's own and `useScope` only leads to refusals.

```python
client.useScope("ANOTHER_ORGANIZATION_SCOPE")
```

## Environments

| `env` | Constant | URL |
|---|---|---|
| `production` | `Env.PRODUCTION` (default) | `https://api.bitgen.com` |
| `sandbox` | `Env.SANDBOX` | `https://api.sandbox.bitgen.com` |

`Env` holds these names as constants (`Env.VALUES` lists them): pass the constant. Anything else is refused before any request ([Validation](#validation)).

On `sandbox`, two behaviours differ from production. Purchases are capped per customer and per calendar day — the crypto is bought with test tokens, whose supply is limited: beyond the cap `buy()` answers `429 daily_buy_limit_exceeded`. And the bank provider takes the deposit declaration and reports the deposit itself, so `credit()` answers `201` with an empty body and no `uuid`, the incoming movement appearing in `pending.in` a second later. Everything else — the routes, the parameters, the answers and the codes — is identical.

## Custom host

To reach the API through another hostname — a container, a tunnel — give `host` instead of `env`:

```python
from bitgen import BitgenClient

client = BitgenClient(
    scope="YOUR_ORGANIZATION_SCOPE",
    apiKey="YOUR_API_KEY",
    host="my-hostname",  # bare hostname: no scheme, port or path
    port=8080,  # default 80
    isSsl=False,  # default True (https)
)
```

`isSsl=False` sends the credentials unencrypted: only towards a local container or a tunnel, never across a network.

## Timeout

`timeout` is the maximum time, in seconds, the SDK waits for the API to answer — the whole request, from the connection to the last byte of the answer: `30` by default, `0` disables it; an `int` or a `float` (`0.5`). When it expires, the call raises a `BitgenError` with `status` `0` and `code` `request_timeout` ([No HTTP response](errors.md#no-http-response)).

## Requests

Every request carries the headers `BITGEN-Scope` — once a scope is given —, `Content-Type: application/json`, `Accept: application/json`, `User-Agent: bitgen-sdk-python/<version>` — where `<version>` is the installed version of the SDK — and the one that authenticates it: `Api-key` with a key, `Authorization: Bearer` with a session. A call that answers `401` while a session is carried is sent **once more**, with a session opened again — and once only; with a key, or with a `token` the SDK cannot renew, the `401` surfaces as it is. A call that answers `401` was refused at the entry of the route, before anything was done: sending it again cannot repeat an operation. TLS certificates are verified against the certificates of the system — or against those named by the `SSL_CERT_FILE` / `SSL_CERT_DIR` environment variables of OpenSSL, for a private certificate authority. Redirects are never followed. The SDK connects directly: it does not read the proxy variables of the environment.

## Validation

An invalid configuration raises a `ValueError` from the constructor — or a `TypeError` when an argument has the wrong type — before any request is sent: no credentials or more than one way of them, a key without `scope`, empty `scope`, `apiKey` or `token` (or one that is not printable ASCII), empty `login` or `password`, `env` that is not one of `Env.VALUES`, `host` that is not a bare hostname, `port` outside 1–65535, `timeout` that is not a number of seconds between `0` and `2147483`. The values of `scope`, `apiKey`, `token`, `env` and `host` never appear in the message. Every other invalid argument is refused the same way, by the method that receives it ([Invalid arguments](errors.md#invalid-arguments)).

## Options

| Argument | Type | Default | Description |
|---|---|---|---|
| `scope` | `str \| None` | `None` | Organization uuid — required with `apiKey`; with a session, it may be given later by `client.useScope()` ([Scope](#scope)) |
| `apiKey` | `str \| None` | `None` | API key — exclusive with `login` / `password` and with `token` |
| `login` | `str \| None` | `None` | Email of the user to sign in as, with `password` |
| `password` | `str \| None` | `None` | Their password |
| `token` | `str \| None` | `None` | Token of a session already open |
| `remember` | `bool` | `False` | With `login` / `password`: a session of a week instead of an hour |
| `env` | `str` | `Env.PRODUCTION` | Target environment — an `Env` constant |
| `host` | `str \| None` | `None` | Custom hostname, used instead of `env` |
| `port` | `int \| None` | `80` | Port, with `host` |
| `isSsl` | `bool` | `True` | `https` or `http`, with `host` |
| `timeout` | `int \| float` | `30` | Request timeout in seconds, `0` = none |
