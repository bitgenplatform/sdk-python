"""What an integrator writes — checked with `mypy --strict` against the installed wheel (see the `package` job of the
CI). Every `# type: ignore[...]` is a mistake mypy must catch: `warn_unused_ignores` fails if it stops catching it."""

from __future__ import annotations

from collections.abc import Mapping
from decimal import Decimal
from typing import Any

from bitgen import VERSION, Asset, BitgenClient, BitgenError, Env, Page, UnexpectedAnswerError
from bitgen.models import (
    Account,
    Alert,
    AlertInspection,
    AlertSeverity,
    AlertState,
    AlertType,
    Apikey,
    ApikeyDuration,
    ApikeyLog,
    ApikeyState,
    Application,
    AssetRef,
    AssetState,
    AssetTickerDetail,
    AuthSession,
    AutotradingPortfolio,
    BankAccount,
    BankDirection,
    Collaboration,
    CollaborationMatch,
    CollaborationRole,
    CollaborationState,
    Collaborator,
    Core,
    CoreSetting,
    CoreState,
    CoreType,
    Created,
    CreatedApikey,
    CustodyPortfolio,
    Customer,
    CustomerDashboard,
    CustomerMatch,
    CustomerNotification,
    DashboardOperation,
    DeliveryLog,
    Extension,
    History,
    HubMember,
    HubRole,
    HubSubscription,
    IdentityDocument,
    IdentityMode,
    IdentityStep,
    IncomeSource,
    Invoice,
    KycIdentity,
    Locale,
    MatchedPerson,
    Me,
    Order,
    OrderCreated,
    OrderState,
    Organization,
    OrganizationCategory,
    OrganizationConfig,
    OrganizationDashboard,
    OrganizationHubBrief,
    OrganizationListItem,
    Person,
    ScheduledEnding,
    SearchMatch,
    StakingMovement,
    StakingMovementKind,
    StakingMovementState,
    StakingOperation,
    StakingPortfolio,
    StakingPosition,
    StakingPositionState,
    Strategy,
    StrategyAssets,
    StrategyClosing,
    StrategyFrequency,
    StrategyHistory,
    StrategyJournalEntry,
    StrategyJournalEvent,
    StrategyNotifyMode,
    StrategyRisk,
    StrategyState,
    Subscriber,
    SubscriberState,
    TfaMode,
    TradingDirection,
    Transaction,
    TransactionAlert,
    TransactionDirection,
    TransactionSource,
    TransactionState,
    TravelRulePerson,
    TravelRulePlatform,
    UserOrganization,
    UserSummary,
    Wallet,
    WalletType,
    WebhookEvent,
    WebhookEventName,
    WebhookSubscriptions,
    WebhookType,
)
from bitgen.models import Asset as AssetModel
from bitgen.resources import (
    ApikeysResource,
    AssetResource,
    AuthResource,
    AutotradingResource,
    BankResource,
    BotResource,
    CoreResource,
    CustodyResource,
    CustomerResource,
    DashboardResource,
    ExtensionResource,
    IdentityResource,
    SearchResource,
    StakingResource,
    TradingResource,
    TransactionResource,
    WebhooksResource,
)

# --- valid usage -------------------------------------------------------------------------------------------------
client = BitgenClient(scope="YOUR_ORGANIZATION_SCOPE", apiKey="YOUR_API_KEY", env=Env.SANDBOX, timeout=10)
custom = BitgenClient(scope="s", apiKey="k", host="my-hostname", port=8080, isSsl=False, timeout=0.5)
environment: str = Env.SANDBOX
assets: tuple[str, ...] = Asset.VALUES
version: str = VERSION


def uuid_of(item: Mapping[str, Any]) -> str:
    return str(item["uuid"])


page: Page[str] = Page.from_dict({"count": 1, "items": [{"uuid": "a"}]}, uuid_of)
items: list[str] = page.items
count: int = page.count

auth: AuthResource = client.auth
resource: AssetResource = client.asset
customers: CustomerResource = client.customer
bank: BankResource = client.bank
custody: CustodyResource = client.custody
trading: TradingResource = client.trading
transactions: TransactionResource = client.transaction
cores: CoreResource = client.core
staking: StakingResource = client.staking
webhooks: WebhooksResource = client.webhooks
apikeys: ApikeysResource = client.apikeys
bots: BotResource = client.bot
autotrading: AutotradingResource = client.autotrading


def journey() -> None:
    created: Created = client.customer.create(
        "jean@valjean.fr", "MANAGER_UUID", locale=Locale.FR, organization=OrganizationCategory.B2B
    )
    colleague: Created = client.customer.create("ada@acme.fr", "MANAGER_UUID", role=CollaborationRole.EMPLOYEE)
    del colleague
    listed: Page[Customer] = client.customer.list(offset=0, limit=50, includeClosed=False)
    account: Account = client.customer.get(created)
    same: Account = client.customer.get(listed.items[0])
    client.customer.update(account, locale=Locale.EN, notifications={"login": True})
    if isinstance(account.identity, KycIdentity):
        income: str | None = account.identity.form.source_income
        del income
    eur: BankAccount = client.bank.get(created)
    pending_in: float = eur.pending.in_
    curve: History | None = eur.history
    operations = client.bank.operations(created, direction=BankDirection.DEPOSIT, from_=1, to=2)
    label: str | None = operations.items[0].info
    withdrawal: str = client.bank.withdraw(created, Decimal("50.00"), iban="FR76").transaction
    deposit: Created = client.bank.credit("100.00", user=created, reference="ref")
    wallets: list[Wallet] = client.custody.wallets(created)
    wallet: Wallet = client.custody.wallet(created, Asset.ETH)
    by_model: Wallet = client.custody.wallet(created, wallet.asset)
    treasury: bool = wallet.type == WalletType.TREASURY
    portfolio: CustodyPortfolio = client.custody.portfolio(created)
    custody_uuid: str | None = portfolio.uuid
    sent: str | None = client.custody.withdraw(
        created, wallet.asset, "0.05", "0xdef", idempotencyKey="k", travelRule=TravelRulePlatform("Kraken")
    ).transaction
    person: TravelRulePerson = TravelRulePerson(lastname="Valjean")
    placed: OrderCreated = client.trading.buy(created, Asset.ETH, Decimal("25.00"), reference="order-42")
    order: Order = client.trading.get(placed.tunnel)
    again_order: Order = client.trading.get(order)
    done: bool = order.state == OrderState.DONE
    received: float | None = order.received
    orders: Page[Order] = client.trading.list(
        user=order.user, direction=TradingDirection.SELL, asset=order.asset, limit=10
    )
    sale: OrderCreated = client.trading.sell(created, order.asset, "0.01")
    del (
        same,
        pending_in,
        curve,
        label,
        withdrawal,
        deposit,
        wallets,
        by_model,
        treasury,
        custody_uuid,
        sent,
        person,
        again_order,
        done,
        received,
        orders,
        sale,
    )


def ledger(created: Created, order: Order) -> None:
    journal: Page[Transaction] = client.transaction.list(
        user=created,
        status=TransactionState.PENDING,
        source=TransactionSource.CUSTODY,
        direction=TransactionDirection.OUT,
        asset=order.asset,
        limit=100,
    )
    transaction: Transaction = client.transaction.get(journal.items[0])
    transaction = client.transaction.get(transaction.uuid)
    owner: UserSummary | None = transaction.owner
    alert: TransactionAlert | None = transaction.alert
    credited: bool = transaction.credited
    if owner is not None:
        by_owner: Page[Transaction] = client.transaction.list(user=owner)
        del by_owner
    providers: Page[Core] = client.staking.providers(Asset.SOL)
    provider: Core = providers.items[0]
    enabled: bool = provider.state == CoreState.ENABLED and provider.type == CoreType.STAKING
    minimum: Any = provider.config[0].data.value
    movement_created: Created = client.staking.stake(created, Asset.SOL, "2", provider.name)
    movement: StakingMovement = client.staking.get(movement_created.uuid)
    again_movement: StakingMovement = client.staking.get(movement)
    position: StakingPosition = movement.staking
    active: bool = position.state == StakingPositionState.ENABLED
    completed: bool = movement.state == StakingMovementState.COMPLETED
    rewards: str | None = position.data.rewards
    client.staking.rewards(position)
    client.staking.rewards(position.uuid, Decimal("0.01"))
    client.staking.unstake(position, "1")
    client.staking.unstake(position.uuid)
    movements: Page[StakingMovement] = client.staking.list(user=movement.owner, direction=StakingMovementKind.STAKE)
    in_progress: Page[StakingMovement] = client.staking.movements(user=created, offset=0, limit=10)
    staking_operations: Page[StakingOperation] = client.staking.operations(created, limit=50)
    operation_movement: str | None = staking_operations.items[0].movement
    staking_portfolio: StakingPortfolio = client.staking.portfolio(created)
    capital: float = staking_portfolio.balances.capital
    capital_curve: History = staking_portfolio.histories.capital
    connectors: Page[Core] = client.core.list(type=CoreType.RAMP, state=CoreState.ENABLED)
    by_asset: Page[Core] = client.core.list(asset=movement.asset)
    core: Core = client.core.get(position.core.uuid)
    again_core: Core = client.core.get(core)
    core_asset: AssetRef | None = core.asset
    del (
        journal,
        alert,
        credited,
        enabled,
        minimum,
        again_movement,
        active,
        completed,
        rewards,
        movements,
        in_progress,
        operation_movement,
        capital,
        capital_curve,
        connectors,
        by_asset,
        again_core,
        core_asset,
    )


def deliveries(raw_body: bytes, received: dict[str, str], environ: dict[str, Any]) -> None:
    client.webhooks.activate("https://example.com/bitgen")
    client.webhooks.updateEndpoint("https://example.com/bitgen/v2")
    client.webhooks.regenerate()
    subscriptions: WebhookSubscriptions = client.webhooks.list(includeArchived=True)
    secret: str = subscriptions.secret
    subscription: Subscriber = subscriptions.items[0]
    archived: bool = subscription.state == SubscriberState.ARCHIVED
    kind: WebhookType = subscription.webhook
    created: Created = client.webhooks.subscribe(WebhookEventName.CUSTODY_SENT)
    by_uuid: Created = client.webhooks.subscribe("WEBHOOK_UUID")
    by_model: Created = client.webhooks.subscribe(kind)
    client.webhooks.archive(created.uuid)
    client.webhooks.reactivate(subscription)
    attempts: Page[DeliveryLog] = client.webhooks.logs(subscription, offset=0, limit=10)
    http_code: int | None = attempts.items[0].http_code
    payload: dict[str, Any] = attempts.items[0].payload
    catalog: Page[WebhookType] = client.webhooks.catalog()
    item: WebhookType = client.webhooks.catalogItem(catalog.items[0])
    label: str = item.label
    event: WebhookEvent = client.webhooks.verify(raw_body, received, secret)
    same: WebhookEvent = client.webhooks.verify(raw_body.decode(), environ, secret, tolerance=60)
    strict: WebhookEvent = client.webhooks.verify(raw_body, received, secret, 0.5)
    asgi: WebhookEvent = client.webhooks.verify(raw_body, [(b"x-bitgen-signature", b"sha256=...")], secret)
    name: str = event.event
    delivered: bool = name == WebhookEventName.CUSTODY_SENT
    data: Any = event.data
    stamp: int = event.timestamp
    window: int = WebhooksResource.DEFAULT_TOLERANCE
    keys: Page[Apikey] = client.apikeys.list(includeRevoked=True, limit=50)
    key: Apikey = client.apikeys.get(keys.items[0])
    revoked: bool = key.state == ApikeyState.REVOKED
    permissions: list[str] = key.permissions
    owner_login: str | None = key.organization.owner.login if key.organization.owner else None
    calls: Page[ApikeyLog] = client.apikeys.logs(key, offset=0, limit=50)
    outcome: str | None = calls.items[0].error
    created_key: CreatedApikey = client.apikeys.create("backend", ["PERMISSION_NAME"], ApikeyDuration.ONE_YEAR)
    secret_key: str = created_key.apiKey
    invoices: Page[Invoice] = client.invoice.list(offset=0, limit=50)
    invoice: Invoice = invoices.items[0]
    invoice_link: str = client.invoice.download(invoice)
    invoice_vat: float = invoice.data.items[0].vat
    invoiced_organization: str | None = invoice.data.organization.name if invoice.data.organization else None
    alerts: Page[Alert] = client.alert.list(
        status=AlertState.OPEN, severity=AlertSeverity.CRITICAL, type=AlertType.AML, limit=50
    )
    inspection: AlertInspection = client.alert.inspect(alerts.items[0])
    last_event: str | None = inspection.context.last_event_at
    client.alert.report(alerts.items[0], "Suspicion confirmed")
    client.alert.confirmDeclaration(alerts.items[0], "TRACFIN_REFERENCE")
    client.apikeys.revoke(key)
    del (
        archived,
        by_uuid,
        by_model,
        http_code,
        payload,
        label,
        same,
        strict,
        asgi,
        delivered,
        data,
        stamp,
        window,
        revoked,
        permissions,
        owner_login,
        outcome,
        secret_key,
        invoice_link,
        invoice_vat,
        invoiced_organization,
        last_event,
    )


def own_account_and_people() -> None:
    me: Me = client.account.get()
    organizations: list[UserOrganization] = me.organizations
    secret: str | None = me.client.tfa.secret if me.client.tfa else None
    started: int = me.session.sessionStartAt
    waiting: list[UserOrganization] = [o for o in organizations if o.collaboration.state == CollaborationState.WAIT]
    invited_email: str | None = (
        waiting[0].collaboration.invitation.email if waiting and waiting[0].collaboration.invitation else None
    )
    client.account.update(theme="dark", locale=Locale.EN, notifications={"newsletter": False})
    client.account.address(address="35 rue du Bac, 75007 Paris")
    client.account.password("CURRENT_PASSWORD", "NEW_PASSWORD")
    client.account.tfa(TfaMode.ENABLED, "123456", secret)
    client.account.phishing("blue horse battery")
    own_links: Page[Collaboration] = client.account.collaborations(includeRevoked=True)
    client.account.close(rebalanceTo="OTHER_UUID")
    client.account.requestPasswordReset("jean@valjean.fr")
    client.account.resetPassword("CODE", "NEW_PASSWORD")
    signed_up: Created = client.account.register("jean@valjean.fr", "THEIR_PASSWORD", locale=Locale.FR)
    opened: AuthSession | None = client.account.activate(code="CODE")
    carried: AuthSession = client.auth.use(opened.token if opened else "A_SESSION_TOKEN")
    # a session signs in without a scope, and the application chooses among the organizations of the sign-in
    choosing = BitgenClient(login="jean@valjean.fr", password="THEIR_PASSWORD")
    offered: list[UserOrganization] = choosing.auth.login().organizations or []
    choosing.useScope(offered[0].uuid)

    organization: Organization = client.organization.get()
    listed: Page[OrganizationListItem] = client.organization.list(limit=50, includeClosed=True)
    text_address: str = listed.items[0].address
    hub_known_since: int | None = organization.hub.createdAt if organization.hub else None
    fee: float = organization.fees.exit.percent
    client.organization.update(organization, name="ACME SAS", options={"canMandate": True})
    client.organization.close(organization)

    collaborators: Page[Collaborator] = client.collaborator.list(strict=True, manager="MANAGER_UUID")
    everyone: Page[Person] = client.collaborator.accounts(includeClosed=True)
    closed: bool = not everyone.items[0].isAvailable
    links: Page[Collaboration] = client.collaborator.collaborations(organization, limit=50)
    link: Collaboration = client.collaborator.get(organization, links.items[0])
    responsible: str | None = link.manager.login if link.manager else None
    attached: Created = client.collaborator.add(organization, "CUSTOMER_UUID", [CollaborationRole.EMPLOYEE])
    client.collaborator.assign(organization, "CUSTOMER_UUID", role=CollaborationRole.COMPLIANCE)
    client.collaborator.update(organization, link, roles=[CollaborationRole.ADMIN], manager="none")
    client.collaborator.removeRole(organization, link, CollaborationRole.ADMIN)
    client.collaborator.remove(organization, link, rebalanceTo="MANAGER_UUID")

    client.invitation.accept(link)
    client.invitation.decline(waiting[0].collaboration if waiting else "COLLABORATION_UUID")
    client.invitation.resend("COLLABORATION_UUID")
    resent: Created = client.invitation.resendActivation("CUSTOMER_UUID")
    del (
        invited_email,
        started,
        own_links,
        signed_up,
        carried,
        text_address,
        hub_known_since,
        fee,
        collaborators,
        closed,
        responsible,
        attached,
        resent,
    )


def searches() -> None:
    suggestions: list[SearchMatch] = client.search.accounts("doe")
    label: str = suggestions[0].label
    customers: list[CustomerMatch] = client.search.customersDetailed("jane")
    firstname: str | None = customers[0].account.firstname
    links: list[CollaborationMatch] = client.search.collaboratorsDetailed("john")
    person: MatchedPerson | None = links[0].collaborator
    organization_name: str = links[0].organization.name
    people: list[Person] = client.search.accountsDetailed("doe")
    hubs: list[OrganizationHubBrief] = client.search.hubsDetailed("group")
    organizations: list[Organization] = client.search.organizationsDetailed("acme")
    found: SearchMatch | None = client.search.findOrganization("ACME", "name")
    resource: SearchResource = client.search
    del label, firstname, person, organization_name, people, hubs, organizations, found, resource


def installs() -> None:
    settings: dict[str, CoreSetting] = client.core.config()
    provider: str | None = settings["CUSTODY"].provider if "CUSTODY" in settings else None
    client.core.configure({"AML": {"enabled": True, "provider": "scorechain", "config": []}}, "ORGANIZATION_UUID")
    catalogue: Page[Extension] = client.extension.list()
    price: float = catalogue.items[0].price.amount
    installed: Page[Application] = client.extension.installed()
    bot_login: str | None = installed.items[0].bot.login if installed.items[0].bot else None
    asked: Created = client.extension.request(catalogue.items[0])
    state: str | None = client.extension.activate(asked.uuid)
    ending: ScheduledEnding | None = client.extension.suspend(installed.items[0])
    cancelled: ScheduledEnding | None = client.extension.cancel(asked.uuid)
    resource: ExtensionResource = client.extension
    del provider, price, bot_login, state, ending, cancelled, resource


def verifies(step: IdentityStep) -> None:
    url: str | None = client.identity.survey(
        "CUSTOMER_UUID",
        {"source_income": IncomeSource.SALARY, "net_income": "under_15000", "experience": "never", "ppe": False},
    )
    client.identity.upload(
        "CUSTOMER_UUID", {"mode": IdentityDocument.RESIDENCY, "residency": {"data": "x", "extension": "pdf"}}
    )
    renewal: str = client.identity.renew("CUSTOMER_UUID", IdentityMode.KYC)
    files: list[str] = client.identity.document("CUSTOMER_UUID", IdentityDocument.RESIDENCY)
    client.identity.validate("CUSTOMER_UUID", "residency")
    client.identity.reject("CUSTOMER_UUID", "identity", "expired")
    client.identity.request("CUSTOMER_UUID", "residency", "too old")
    selected: str | None = step.selected
    reasons: list[str | None] = [review.reason for review in step.history]
    resource: IdentityResource = client.identity
    del url, renewal, files, selected, reasons, resource


def reads_the_dashboards() -> None:
    board: OrganizationDashboard | CustomerDashboard = client.dashboard.organization()
    if isinstance(board, OrganizationDashboard):
        total: float = board.aum.total
        latest: list[DashboardOperation] = board.transactions
        value: float | None = latest[0].value
        del total, value
    customer: CustomerDashboard = client.dashboard.customer("CUSTOMER_UUID")
    staking: float = customer.accounts.staking
    resource: DashboardResource = client.dashboard
    del staking, resource


def governs_the_customers(signed_in: BitgenClient) -> None:
    signed_in.customer.freeze("CUSTOMER_UUID")
    signed_in.customer.unfreeze("CUSTOMER_UUID")
    signed_in.customer.address("CUSTOMER_UUID", address="35 rue du Bac, 75007 Paris")
    links: Page[Collaboration] = client.customer.collaborations("CUSTOMER_UUID", includeRevoked=True)
    config: OrganizationConfig = signed_in.organization.config()
    acts: bool = config.global_.user_can_actions
    emailed: bool = config.global_.users_notifications.get(CustomerNotification.BANK_CREDITED, False)
    color: str | None = config.interface.color
    signed_in.organization.configure({"global": {"users_notifications": {CustomerNotification.BANK_CREDITED: True}}})
    del links, acts, emailed, color


def runs_its_hubs(signed_in: BitgenClient) -> None:
    hubs = signed_in.hub.list(includeClosed=True)
    hub: OrganizationHubBrief = hubs.items[0]
    signed_in.hub.update(hub, "ACME Holding")
    created: Created = signed_in.hub.addMember(hub, "paul@acme.fr", [HubRole.ADMIN])
    signed_in.hub.updateMember(hub, created.uuid, (HubRole.ADMIN,))
    members: Page[HubMember] = signed_in.hub.members(hub)
    address: str | None = None
    first = members.items[0].member.account.address
    if first is not None:
        address = first.address
    signed_in.hub.removeMember(hub, members.items[0])
    signed_in.hub.detach(hub, signed_in.hub.organizations(hub).items[0])
    subscription: HubSubscription = signed_in.hub.subscription(hub)
    label: str = subscription.label.get("en", "")
    price: float = subscription.price
    del address, label, price


def decides_for_the_compliance(signed_in: BitgenClient, customer: Created) -> None:
    signed_in.transaction.validate("TRANSACTION_UUID")
    signed_in.transaction.freeze("TRANSACTION_UUID")
    signed_in.transaction.fail("TRANSACTION_UUID", iban="FR7630006000011234567890189")
    signed_in.transaction.seize("TRANSACTION_UUID", iban="FR76", beneficiary="Trésor public", reference="SEIZURE")
    signed_in.transaction.seize("TRANSACTION_UUID", address="0xabc", tag="1")
    signed_in.transaction.escalate("TRANSACTION_UUID")
    signed_in.custody.freeze(customer, "ETH")
    signed_in.custody.resync(customer, "ETH")


def catalogue() -> None:
    assets: Page[AssetModel] = client.asset.list()
    eth: AssetModel = client.asset.get(Asset.ETH)
    again: AssetModel = client.asset.get(eth)
    by_ref: AssetModel = client.asset.get(AssetRef("asset-eth", "ETH", "Ethereum"))
    state: str = eth.state
    available: bool = state == AssetState.AVAILABLE
    decimals: int = eth.baseUnit
    price: float = eth.ticker.price
    logo: str | None = eth.logo
    prices: History = eth.history
    epoch, value = prices.d[0]
    stamp: int = epoch
    quote: float = value
    detail: AssetTickerDetail = client.asset.ticker(Asset.BTC)
    iso: str = detail.iso
    del assets, again, by_ref, available, decimals, price, logo, stamp, quote, iso


def strategies() -> None:
    universe: StrategyAssets = ["BTC", Asset.ETH, AssetRef("asset-eth", "ETH", "Ethereum")]
    # a universe the integrator already holds as a `list[str]`: refused if the argument were typed `list`
    codes: list[str] = ["BTC", "ETH"]
    created: Created = client.autotrading.create(
        "Large cap momentum",
        Decimal("250.00"),
        StrategyRisk.DYNAMIC,
        StrategyFrequency.AUTO,
        assets=universe,
        closing=StrategyClosing.SELL_ALL,
        notifyMode=StrategyNotifyMode.THRESHOLDS,
        stopLoss=True,
        stopLossPercent="10",
        takeProfit=True,
        takeProfitPercent=25,
        trailingStop=False,
        orderLimits=True,
        maxOrderPercent=25,
        minOrderAmount="10",
        autoPause=True,
        autoPauseLoss=5,
        autoPauseStreak=3,
    )
    dca: Created = client.autotrading.create(
        "Monthly ether",
        "1200.00",
        StrategyRisk.DCA,
        StrategyFrequency.MONTHLY,
        installment=Decimal("100.00"),
        endDate="2027-01-31",
    )
    page: Page[Strategy] = client.autotrading.list(includeClosed=True, offset=0, limit=10)
    strategy: Strategy = client.autotrading.get(created)
    again: Strategy = client.autotrading.get(strategy)
    running: bool = strategy.state == StrategyState.RUNNING
    ceiling: str = strategy.capital
    due: str | None = strategy.installment
    weights: dict[str, str] = strategy.allocations
    resting: str | None = strategy.idleReason
    next_pass: int | None = strategy.nextRunAt
    guard_percent: str = strategy.guards.trailingStopPercent
    holder: str = strategy.bot.login
    owner: str = strategy.organization.name
    client.autotrading.update(
        strategy,
        strategy.name,
        "400.00",
        StrategyRisk.DYNAMIC,
        StrategyFrequency.AUTO,
        assets=codes,
        stopLoss=True,
        stopLossPercent="8",
    )
    client.autotrading.pause(strategy)
    client.autotrading.resume(created.uuid)
    client.autotrading.close(dca)
    curve: StrategyHistory = client.autotrading.history(strategy)
    worth: str = curve.value
    gained: float | None = curve.performance.d
    against: float | None = curve.benchmark.all
    share: float = curve.distribution[0].percent
    journal: Page[StrategyJournalEntry] = client.autotrading.journal(strategy, offset=0, limit=50)
    line: StrategyJournalEntry = journal.items[0]
    bought: bool = line.event == StrategyJournalEvent.BUY
    reason: str | None = line.reason
    order: str | None = line.order
    totals: AutotradingPortfolio = client.autotrading.portfolio()
    live: int = totals.strategies
    del (
        page,
        again,
        running,
        ceiling,
        due,
        weights,
        resting,
        next_pass,
        guard_percent,
        holder,
        owner,
        worth,
        gained,
        against,
        share,
        bought,
        reason,
        order,
        live,
    )


try:
    pass
except BitgenError as error:
    status: int = error.status
    code: str = error.code
    message: str = str(error)
    cause: BaseException | None = error.__cause__
except UnexpectedAnswerError as unexpected:
    text: str = str(unexpected)

# --- mistakes mypy must catch -----------------------------------------------------------------------------------
BitgenClient(scope=1, apiKey="k")  # type: ignore[arg-type]
BitgenClient("s", "k")  # type: ignore[misc]
BitgenClient(scope="s", apiKey="k", port="80")  # type: ignore[arg-type]
BitgenClient(scope="s", apiKey="k", isSsl="no")  # type: ignore[arg-type]
BitgenClient(scope="s", apiKey="k", timeout="30")  # type: ignore[arg-type]
Env.SANDBOX = "x"  # type: ignore[misc]
wrong: Page[int] = Page.from_dict({}, uuid_of)  # type: ignore[arg-type]
number: int = BitgenError(416, "invalid_amount").code  # type: ignore[assignment]
client.asset.get(42)  # type: ignore[arg-type]
client.asset.ticker(AssetRef("u", "ETH", "Ethereum"))  # type: ignore[arg-type]
AssetState.AVAILABLE = "x"  # type: ignore[misc]
decimals_as_text: str = client.asset.get(Asset.ETH).baseUnit  # type: ignore[assignment]
client.customer.create("jean@valjean.fr", "m", role=5)  # type: ignore[arg-type]
client.customer.create("jean@valjean.fr", "m", "Jean")  # type: ignore[misc]
client.customer.get(AssetRef("u", "ETH", "Ethereum"))  # type: ignore[arg-type]
client.customer.update("c", notifications={"sms": True})  # type: ignore[arg-type]
client.bank.withdraw("c", [50])  # type: ignore[arg-type]
client.bank.operations("c", from_="1")  # type: ignore[arg-type]
client.custody.withdraw("c", Asset.ETH, "1", "0xdef", travelRule={"platform": "Kraken"})  # type: ignore[arg-type]
client.custody.withdraw("c", Asset.ETH, "1")  # type: ignore[call-arg]
client.trading.get(OrderCreated("o", OrderState.REGISTERED))  # type: ignore[arg-type]
client.trading.list(direction=OrderState.DONE, user=Created("c"))  # a str is a str: the SDK checks the value at runtime
client.trading.buy("c", Asset.ETH, "25", "ref")  # type: ignore[misc]
client.transaction.get(Created("t"))  # type: ignore[arg-type]
client.transaction.list("c")  # type: ignore[misc]
client.transaction.list(limit="100")  # type: ignore[arg-type]
client.core.get(AssetRef("u", "ETH", "Ethereum"))  # type: ignore[arg-type]
client.core.list(CoreType.STAKING)  # type: ignore[misc]
client.staking.stake("c", Asset.SOL, "2")  # type: ignore[call-arg]
client.staking.stake("c", Asset.SOL, "2", provider=42)  # type: ignore[arg-type]
client.staking.get(StakingPosition)  # type: ignore[arg-type]
client.staking.rewards(OrderCreated("o", OrderState.REGISTERED))  # type: ignore[arg-type]
client.staking.unstake("p", [1])  # type: ignore[arg-type]
client.staking.list("c")  # type: ignore[misc]
client.staking.operations("c", 0, 10)  # type: ignore[misc]
client.staking.providers(42)  # type: ignore[arg-type]
client.webhooks.activate(endpoint=None)  # type: ignore[arg-type]
client.webhooks.list(True)  # type: ignore[misc]
client.webhooks.subscribe(Created("sub"))  # type: ignore[arg-type]
client.webhooks.archive(WebhookType("u", SubscriberState.ENABLED, WebhookEventName.CUSTODY_SENT, "{}", "{}"))  # type: ignore[arg-type]
client.webhooks.logs("sub", 0, 10)  # type: ignore[misc]
client.webhooks.catalogItem(Created("wh"))  # type: ignore[arg-type]
client.webhooks.verify(b"{}", {"X-BITGEN-Signature": "x"})  # type: ignore[call-arg]
client.webhooks.verify(b"{}", "X-BITGEN-Signature: x", "secret")  # type: ignore[arg-type]
client.webhooks.verify(b"{}", [("X-BITGEN-Signature", "x", "extra")], "secret")  # type: ignore[list-item]
client.webhooks.verify(b"{}", [b"x-bitgen-signature: x"], "secret")  # type: ignore[list-item]
client.webhooks.verify(b"{}", {}, "secret", "300")  # type: ignore[arg-type]
client.webhooks.verify({"delivery_id": "d"}, {}, "secret")  # type: ignore[arg-type]
client.apikeys.get(Created("key"))  # type: ignore[arg-type]
client.apikeys.list(True)  # type: ignore[misc]
client.apikeys.logs("key", limit="10")  # type: ignore[arg-type]
client.autotrading.create("Name", "250.00")  # type: ignore[call-arg]
client.autotrading.create("Name", "250.00", StrategyRisk.DCA, StrategyFrequency.DAILY, ["BTC"])  # type: ignore[misc]
client.autotrading.create("Name", "250.00", StrategyRisk.DCA, StrategyFrequency.DAILY, assets=42)  # type: ignore[arg-type]
client.autotrading.create("Name", "250.00", StrategyRisk.DCA, StrategyFrequency.DAILY, assets=[42])  # type: ignore[list-item]
client.autotrading.create("Name", "250.00", StrategyRisk.DCA, StrategyFrequency.DAILY, stopLoss="yes")  # type: ignore[arg-type]
client.autotrading.get(42)  # type: ignore[arg-type]
client.autotrading.get(AssetRef("asset-eth", "ETH", "Ethereum"))  # type: ignore[arg-type]
client.autotrading.list(True)  # type: ignore[misc]
client.autotrading.journal("STRATEGY_UUID", 0, 10)  # type: ignore[misc]
client.autotrading.update("STRATEGY_UUID", "Name", "250.00", StrategyRisk.DCA)  # type: ignore[call-arg]
StrategyState.RUNNING = "x"  # type: ignore[misc]
engaged_as_a_number: float = client.autotrading.portfolio().engaged  # type: ignore[assignment]
client.account.get("CUSTOMER_UUID")  # type: ignore[call-arg]
client.account.update("dark")  # type: ignore[misc]
client.account.tfa(TfaMode.ENABLED)  # type: ignore[call-arg]
client.account.register("jean@valjean.fr")  # type: ignore[call-arg]
client.organization.create("ACME", "834477747", "FR23834477747", "1 rue de Paris", "premium")  # type: ignore[attr-defined]
client.organization.get(42)  # type: ignore[arg-type]
client.organization.update("ORGANIZATION_UUID", "ACME SAS")  # type: ignore[misc]
client.collaborator.add("ORGANIZATION_UUID", "CUSTOMER_UUID")  # type: ignore[call-arg]
client.collaborator.list(0, 10)  # type: ignore[misc]
client.collaborator.get("ORGANIZATION_UUID", 42)  # type: ignore[arg-type]
client.invitation.accept(Created("collab"))  # type: ignore[arg-type]
client.search.customers(42)  # type: ignore[arg-type]
client.extension.request(42)  # type: ignore[arg-type]
ending_is_never_a_state: str = client.extension.cancel("APPLICATION_UUID")  # type: ignore[assignment]
client.identity.survey("CUSTOMER_UUID", {"activity": 42})  # type: ignore[typeddict-item]
renewal_is_never_none: None = client.identity.renew("CUSTOMER_UUID", "KYC")  # type: ignore[assignment]
dashboard_is_never_an_organization: OrganizationDashboard = client.dashboard.organization()  # type: ignore[assignment]
client.dashboard.customer()  # type: ignore[call-arg]
client.identity.reject("CUSTOMER_UUID", "identity")  # type: ignore[call-arg]
client.search.findOrganization("ACME", by=None)  # type: ignore[arg-type]
found_is_never_a_list: list[SearchMatch] = client.search.findCustomer("jane")  # type: ignore[assignment]
CollaborationRole.OWNER = "x"  # type: ignore[misc]
