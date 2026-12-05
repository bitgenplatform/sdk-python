## [1.2.3] - 2026-12-05

### Added
- `role` in `client.customer.create()`: the role of the person — `CollaborationRole.USER` (default), or a collaborator's role up to `ADMIN`

### Changed
- `manager` of `customer.create` is optional with a session, where the person signed in follows the customer; with an API key it is still required, and now refused with a `ValueError` before any request when missing or empty
- `customer.create` refuses a role it does not give (`ROLE_APP`, `ROLE_OWNER`, any other value) with a `ValueError` before any request
- Documentation: [Customers](readme/resource/customer.md) — creating a collaborator, the role kept only when the manager holds it, and the errors of `create` (role, manager, seats of the plan)
- Documentation: the rights of [API keys](readme/resource/apikeys.md#rights) list every right an administrator may give, 66 instead of 38, and say which open nothing with a key

## [1.2.2] - 2026-12-04

### Added
- `AuthSession.organizations`: the organizations of the user, answered by `login()`, `tfa()` and `client.account.activate()`, kept by `session()`

### Changed
- `scope` may be left out with a session: the user signs in, then `client.useScope()` gives the organization chosen
- Without a scope, a call that needs one is refused with a `ValueError` before any request; signing in, signing out, `client.account.get()` and the public calls of the account go without
- `client.account.get()` goes with or without a scope
- Documentation: [Sign in](readme/resource/auth.md) shows how to choose the organization, and its diagram the step

## [1.2.1] - 2026-12-03

### Changed
- Documentation: [Identity](readme/resource/identity.md) carries a diagram of the states of an identity file
- Documentation: [Sign in](readme/resource/auth.md) carries a diagram of the session: sign-in, second factor, renewal, sign-out
- Documentation: [Invitations](readme/resource/invitation.md) says which email to send again: the invitation or the activation

## [1.2.0] - 2026-12-03

### Added
- `client.auth`: sign in with a login and a password — `login()`, `tfa()`, `logout()`, `session()`, `use()`
- `token` in the constructor: carry a session opened elsewhere
- `client.useScope()`: work in another organization
- `client.account`: the account of the signed-in person, sign-up, activation and password reset
- `client.organization`: `list()`, `get()`, `update()`, `close()`, `config()`, `configure()`
- `client.collaborator`: the people of an organization and their links
- `client.invitation`: accept, decline or resend an invitation, resend an activation email
- `client.search`: find customers, collaborators, accounts, hubs and organizations
- `client.extension`: the extension store and the extensions installed
- `client.core`: `config()` and `configure()`, the connectors of an organization
- `client.identity`: KYC and KYB — questionnaire, documents, renewal, review by the compliance
- `client.dashboard`: the dashboard of an organization or of a customer
- `client.apikeys`: `create()` and `revoke()`
- `client.invoice`: list the invoices and download one
- `client.alert`: list, inspect and act on the compliance alerts
- `client.customer`: `freeze()`, `unfreeze()`, `address()`, `collaborations()`
- `client.hub`: the hubs, their members, their organizations and their subscription
- `client.transaction`: the compliance decisions — `validate()`, `complete()`, `freeze()`, `fail()`, `seize()`, `escalate()`, `request()`
- `client.custody`: `freeze()`, `unfreeze()`, `resync()`, `dismiss()` a wallet
- `IdentityStep`: `selected` and `history`
- Constants: `CollaborationRole`, `CollaborationState`, `InvitationAction`, `OrganizationMode`, `TfaMode`, `ApplicationState`, `ApplicationEnding`, `IdentityDocument`, `IdentityDocumentType`, `IdentityRenewal`, `IncomeSource`, `NetIncome`, `CryptoExperience`, `BusinessActivity`, `DashboardAction`, `ApikeyDuration`, `InvoiceState`, `AlertState`, `AlertSeverity`, `AlertType`, `CustomerNotification`, `HubRole`, `HubState`
- The models of each resource, listed on its page

### Changed
- `apiKey` is optional in the constructor: `login` with `password`, or `token`, can stand in its place
- A `401` while a session is carried is retried once with a new session; a session about to run out is renewed before the call
- `client.auth.login()` during a live session answers that session; a sign-in that opens none fails with `session_not_opened`
- A client shared between threads opens one session, not one per thread
- A call reserved to a signed-in person raises a `ValueError` with an API key, before any request
- API keys, session tokens and passwords are replaced by `[redacted]` in a `BitgenError`, even JSON-escaped
- An error body that starts as an API error answers the code of that error
- `client.apikeys` names a key by its uuid only
- Documentation: new pages [Sign in](readme/resource/auth.md), [Your account](readme/resource/account.md), [Organizations](readme/resource/organization.md), [Collaborators](readme/resource/collaborator.md), [Invitations](readme/resource/invitation.md), [Search](readme/resource/search.md), [Extensions](readme/resource/extension.md), [Identity](readme/resource/identity.md), [Dashboard](readme/resource/dashboard.md), [Invoices](readme/resource/invoice.md), [Compliance alerts](readme/resource/alert.md), [Hubs](readme/resource/hub.md)
- Documentation: [API keys](readme/resource/apikeys.md) covers creating and revoking a key, and the rights each method needs
- Documentation: [Connectors](readme/resource/core.md), [Customers](readme/resource/customer.md), [Transactions](readme/resource/transaction.md) and [Custody wallets](readme/resource/custody.md) cover their new methods

## [1.1.2] - 2026-11-28

### Removed
- `client.autotrading` — the `reinvest` keyword is gone, from `create()` and `update()` as from the `Strategy` model: a strategy engages at most its `capital`, and what a sale brings stays on the EUR account of the bot. To put a gain to work, raise `capital` or create another strategy

## [1.1.1] - 2026-11-28

### Changed
- `client.autotrading` — `journal()` can answer one more `reason` on a `failed` line, `buy_not_converted`: the purchase was executed but none of the target asset was obtained, and what the euros were converted into stays on the order
- Documentation: what becomes of what is left on the exchange when an order is `PARKED` — the platform sells it and credits the EUR account with what that sale brings, through a sale that carries a `reference` prefixed `residual:` and shows up in `list()`; BITGEN recovers by hand only what that sale cannot carry. The `reference` of an order is not only one you gave it: the platform sets one on the sale it opens itself

## [1.1.0] - 2026-11-28

### Added
- `client.autotrading` — a new resource: the module an organization installs to invest for its own account, driven by strategies. `create()` and `update()` carry the whole frame, required fields positional and the rest by keyword (`update()` replaces it field for field), `list()` and `get()` read the strategies, `pause()` / `resume()` / `close()` drive them, `history()` answers the curve, the performance and the same window on BTC, `journal()` what the strategy did — inside a window of ten thousand lines — and `portfolio()` aggregates the live ones. The bot assigned to the module holds the funds; the guard rails of a strategy (stop loss, take profit, trailing stop, purchase bounds, automatic pause) are applied by the platform without ever asking the engine, and `capital` is a ceiling it never goes past. **Every EUR amount of this resource is a string**, in and out — an `int`, a `float` or a `Decimal` passed on a write is sent as a decimal string. Models `Strategy`, `StrategyGuards`, `StrategyHistory`, `StrategyRatios`, `StrategyDistribution`, `StrategyJournalEntry`, `AutotradingPortfolio`, the `StrategyAssets` a write takes, and the constant classes `StrategyState`, `StrategyRisk`, `StrategyFrequency`, `StrategyAllocation`, `StrategyClosing`, `StrategyNotifyMode`, `StrategyJournalEvent`, `StrategyExitReason`, `StrategyIdleReason`. A risk profile, a pace, a closing mode, a notification mode or an allocation outside its list is refused before any request, with the list in the message — the allocation accepting only `AUTO`; so is an `assets` that is not a sequence of assets — a bare string included, which would otherwise slip through letter by letter
- `WebhookEventName` carries the two events of the resource, `aitrading.setup` and `aitrading.action` — the trading events stay silent for the orders of a bot
- `client.bot` — a new resource: the technical customers an organization runs for its own account. `create()` takes nothing and answers the bot, `list()` and `get()` read the bots with the modules they serve, `assign()` and `detach()` attach a module, `modules()` lists them, `close()` closes the bot. Both reads answer the identity of a bot and its modules, and nothing more: the details of the account behind it are read through `client.customer`. Models `Bot`, `BotApplication`, `BotExtension`, and the constant classes `BotState`, `BotApplicationState`, `ExtensionState`, `ExtensionCategory`. Two calls create two bots: the route carries no idempotency key, so a replay after a timeout creates a duplicate. Both the customer quota and the bot quota are counted over the scope of the subscription — the organization, or the hub it belongs to when the subscription is taken there — while the list only ever answers the bots of the organization itself.

### Changed
- `client.bot` — `detach()` and `close()` now answer `412 bot_has_strategies` and `412 unable_to_delete_has_strategy` while a strategy of the automated trading module is not `CLOSED`
- `readme/concepts.md`: the EUR amounts of `client.autotrading` are strings, and its journal is the one paginated list with a bound
- The pages of `client.customer` and `client.transaction` say that the **bots** of an organization are left out of them, and point to the Bots page
- Documentation: a `500` is no longer the API's answer to a request it does not recognize — an unknown URL answers `404 not_found`, and a method the API does not allow `405 method_not_allowed`

## [1.0.4] - 2026-10-09

### Changed
- Documentation: the `scope` placeholder in the examples is now `YOUR_ORGANIZATION_SCOPE` (was `YOUR_SCOPE_UUID`) — the uuid of the organization that owns the key

## [1.0.3] - 2026-10-07

### Added
- `customer.create()` takes a `canLogin: bool | None` keyword argument (default `True`): `False` creates a customer who cannot sign in to the BITGEN web application — the activation then answers only their `uuid` instead of a session. For an organization that drives everything through the API with its own interface
- `bank.withdraw()` takes an `idempotencyKey: str | None` keyword argument (64 characters max, unique per customer): an identical replay reserves the amount once and returns the same `transaction`, the same key with a different amount is refused with `412 idempotency_amount_mismatch`, an invalid key with `422 invalid_idempotency_key`. A key identifies one withdrawal for good, a failed one included

### Changed
- `readme/resource/customer.md`: creating a customer from an email that already has an active, KYC-validated account no longer attaches it immediately — the person is invited and the attachment takes effect when they accept, so the customer is not usable on the financial routes until then. `409 user_already_assigned` now fires only when the person is already a **customer** of another organization
- `readme/resource/customer.md`: the `409 account_unavailable` window is **14 days**, not 15 minutes — an email belonging to an account still being created is refused for two weeks, the time the person has to answer their invitation
- `readme/resource/bank.md`: `reference` identifies one deposit and one only — same amount, idempotent; different amount, `412 reference_amount_mismatch`; over 218 characters, `416 reference_too_long`
- `readme/resource/custody.md`: new `409 withdraw_replay_mismatch` — same `idempotencyKey` replayed with a different amount or destination address. An identical replay still returns the existing movement
- `readme/resource/bank.md`: the `transaction` returned by `withdraw()` — its line in the journal is opened by the compliance analysis within a minute of the call, so reading the journal before that answers `404 unknown_transaction`. Bank details sent with a withdrawal are written to the account even when the withdrawal is then refused
- `readme/resource/staking.md`: `stake()` with a customer uuid it cannot use now answers `403 org_forbidden` instead of `404 unknown_user`

## [1.0.2] - 2026-09-23

### Changed
- Documentation only, no code change. `readme/resource/bank.md`: `credit()` on a provider that reports the deposit itself answers `201` with an empty body and no `uuid` (it answered `202` before) — `uuid` is `''`, the movement appears in `pending.in_` a second later
- `readme/resource/trading.md`: new `429 daily_buy_limit_exceeded` on `buy()` — **sandbox only**, purchases are capped per customer and per calendar day because the sandbox buys with test tokens. No such cap exists in production

## [1.0.0] - 2026-09-19

### Added
- `BitgenClient` with keyword-only arguments (`scope`, `apiKey`, `env`, `host`, `port`, `isSsl`, `timeout`); `env` is one of the `bitgen.Env` constants
- `Env` (`PRODUCTION`, `SANDBOX`) and `Asset` (`BTC`, `ETH`, `USDC`, `XRP`, `SOL` — provisional list) string constants: every enumerated value is a constant on a frozen class listing its `VALUES`
- `BitgenError` with `status` (the HTTP status) and `code` (the stable error code of the API); `str(error)` is `"<code> (HTTP <status>)"`
- `request_timeout` / `network_error` errors (`status` `0`, transport error in `__cause__`)
- `timeout` option, in seconds (default `30`, `0` disables), bounding the whole request
- Invalid arguments raise a `ValueError` (or a `TypeError` on a wrong type) before any request
- `User-Agent: bitgen-sdk-python/<version>` header on every request
- `Page[T]` for paginated lists (`count`, `items`); `UnexpectedAnswerError` for a 2xx answer that is not the shape the API promises
- `customer` resource (`create` with the `needActivation` / `notify` options, `list`, `get`, `update`) and its models — `Identity` as `KycIdentity` / `KybIdentity`; `UserRef` (`str | Created | Customer | Account | UserSummary | OrderUser`) wherever a customer is expected
- `bank` resource (`get`, `operations`, `withdraw`, `credit`) and its models — amounts as `str`, `int`, `float` or `Decimal`
- `custody` resource (`wallets`, `wallet`, `portfolio`, `withdraw` with `TravelRulePerson` / `TravelRulePlatform`) and its models
- `trading` resource (`buy`, `sell`, `get`, `list`) and its models
- `transaction` resource (`list`, `get`) and its models
- `staking` resource (`providers`, `stake`, `list`, `movements`, `get`, `rewards`, `unstake`, `operations`, `portfolio`) and its models
- `core` resource (`list`, `get`) and its models
- `webhooks` resource (`activate`, `updateEndpoint`, `regenerate`, `list`, `subscribe`, `archive`, `reactivate`, `logs`, `catalog`, `catalogItem`) and its models, with `verify()` to check a received delivery (HMAC signature, freshness, envelope) — the headers as any `dict`, WSGI `environ`, framework `headers` object or list of `(name, value)` pairs
- `apikeys` resource (`list`, `get`, `logs`) and its models
- Every method that expects the uuid of an object the SDK returns also takes the model itself (`Order`, `StakingMovement`, `StakingPosition`, `Core`, `Transaction`, `Subscriber`, `WebhookType`, `Apikey`)
- `asset` resource (`list`, `get`, `tickers`, `ticker`) and its models under `bitgen.models` (`Asset`, `AssetTicker`, `AssetFees`, `AssetNetwork`…, the `AssetState` constants, the shared `History`); every method that expects an asset also takes an `Asset` / `AssetRef` model
- No dependency beyond the standard library; Python 3.11 or later; fully typed (`py.typed`)
