"""The installed wheel against the test server: `PYTHONPATH=<repo> <blank venv>/bin/python tests/package/smoke.py`,
where only the wheel is installed — `bitgen` must come from site-packages, not from `src/`."""

from __future__ import annotations

import hashlib
import hmac
import time
from collections.abc import Callable
from pathlib import Path
from typing import Any

import bitgen
from bitgen import Asset, BitgenClient, BitgenError
from bitgen.models import (
    AlertState,
    ApikeyDuration,
    ApikeyState,
    AssetState,
    BankDirection,
    CollaborationRole,
    CollaborationState,
    CoreState,
    CoreType,
    InvoiceState,
    KycIdentity,
    Locale,
    OrderState,
    OrganizationDashboard,
    OrganizationMode,
    StakingMovementKind,
    StakingMovementState,
    StakingPositionState,
    StrategyExitReason,
    StrategyFrequency,
    StrategyJournalEvent,
    StrategyRisk,
    StrategyState,
    SubscriberState,
    TfaMode,
    TradingDirection,
    TransactionSource,
    TransactionState,
    TravelRulePlatform,
    WebhookEventName,
)
from tests.server import Server
from tests.server.docs import DocsHandler
from tests.server.router import RouterHandler

KEY = "SECRET-KEY-NEVER-SHOWN"


def refused(call: Callable[[], object], status: int, code: str) -> None:
    """`call` must raise a `BitgenError` carrying exactly this status and code"""
    try:
        call()
    except BitgenError as error:
        assert (error.status, error.code) == (status, code), (error.status, error.code)
    else:
        raise AssertionError(f"expected {status} {code}, the call answered without an error")


def main() -> None:  # noqa: PLR0915 - one journey through every resource, it grows with them
    origin = Path(bitgen.__file__).resolve()
    assert "site-packages" in origin.parts, f"bitgen was imported from {origin}, not from the installed wheel"
    server = Server(RouterHandler).start()
    try:
        client = BitgenClient(
            scope="org-uuid", apiKey=KEY, host="127.0.0.1", port=server.port, isSsl=False, timeout=0.5
        )
        http = client._http  # the resources are not there yet: the HTTP layer stands for them
        echo = http.post("/ok", {"amount": "0.05"})
        assert echo["method"] == "POST" and echo["body"] == '{"amount":"0.05"}', echo
        headers = echo["headers"]
        assert headers["User-Agent"] == f"bitgen-sdk-python/{bitgen.VERSION}", headers
        assert headers["BITGEN-Scope"] == "org-uuid" and headers["Api-key"] == KEY, headers
        assert headers["Content-Length"] == str(len(echo["body"])), headers
        assert http.get("/empty") is None
        expected = {
            "/error": (412, "bank_rib_required"),
            "/hang": (0, "request_timeout"),
            "/redirect": (302, "Found"),
            "/text": (200, "plain text"),
            "/leak": (502, "Bad gateway while sending Api-key: [redacted]"),
            "/reflect": (0, "network_error"),
        }
        for path, (status, code) in expected.items():
            try:
                http.get(path)
            except BitgenError as error:
                assert (error.status, error.code) == (status, code), (path, error.status, error.code)
                chain = repr(error) + repr(error.__cause__) + repr(getattr(error.__cause__, "__cause__", None))
                assert KEY not in chain, path
            else:
                raise AssertionError(f"{path} answered without an error")
    finally:
        server.close()
    docs = Server(DocsHandler).start()
    try:
        # A client that signs in: the session is opened on the first call and its token carried from there
        signed_in = BitgenClient(
            scope="org-uuid",
            login="user@example.com",
            password="THEIR_PASSWORD",
            host="127.0.0.1",
            port=docs.port,
            isSsl=False,
            timeout=5,
        )
        session = signed_in.auth.login()
        assert (session.token, session.isTfaRequired) == ("A_SESSION_TOKEN", False), session

        # A session signs in without a scope: the organizations come with the sign-in, the application chooses one
        choosing = BitgenClient(
            login="user@example.com",
            password="THEIR_PASSWORD",
            host="127.0.0.1",
            port=docs.port,
            isSsl=False,
            timeout=5,
        )
        try:
            choosing.customer.list()
            raise AssertionError("a call that needs a scope went without one")
        except ValueError as without_scope:
            assert str(without_scope).startswith("This call needs a scope"), without_scope
        offered = choosing.auth.login().organizations or []
        assert len(offered) == 2, offered
        choosing.useScope(offered[0].uuid)
        assert choosing.customer.list().count == 1
        assert signed_in.asset.list().count == 4
        signed_in.auth.logout()
        assert signed_in.auth.session() is None

        client = BitgenClient(scope="org-uuid", apiKey=KEY, host="127.0.0.1", port=docs.port, isSsl=False, timeout=5)
        page = client.asset.list()
        assert page.count == 4 and [a.iso for a in page.items] == ["BTC", "ETH", "USDC", "SOL"], page
        eth = client.asset.get(Asset.ETH)
        assert (eth.state, eth.baseUnit, eth.ticker.price, len(eth.history.d)) == (AssetState.AVAILABLE, 18, 2031.5, 24)
        assert client.asset.get(eth).uuid == eth.uuid and client.asset.ticker(Asset.BTC).iso == "BTC"
        refused(lambda: client.asset.get(Asset.XRP), 404, "unknown_asset")  # not in the catalogue of the docs server
        created = client.customer.create("jean@valjean.fr", "MANAGER_UUID", locale=Locale.FR)
        assert created.uuid == "CUSTOMER_UUID", created
        account = client.customer.get(created)
        assert isinstance(account.identity, KycIdentity) and account.identity.form.source_income == "salary", account
        assert client.customer.list().items[0].login == "jean@valjean.fr"
        client.customer.update(created, locale=Locale.EN, notifications={"newsletter": False})
        eur = client.bank.get(account)
        assert (eur.message, eur.balance, eur.pending.in_) == ("BTGN-4242", 150.0, 0.0), eur
        assert (
            client.bank.operations(created, direction=BankDirection.DEPOSIT).items[0].direction == BankDirection.DEPOSIT
        )
        assert client.bank.withdraw(created, "50.00", iban="FR76").transaction == "transaction-1"
        assert client.bank.credit("100.00", user=created, reference="ref").uuid == "deposit-1"
        wallets = client.custody.wallets(created)
        assert [w.asset.iso for w in wallets] == ["ETH", "BTC"] and wallets[0].history is None, wallets
        wallet = client.custody.wallet(created, Asset.ETH)
        assert wallet.balance == "0.5" and wallet.history is not None and len(wallet.history.d) == 24, wallet
        assert client.custody.wallet(created, wallet.asset).uuid == wallet.uuid
        assert client.custody.portfolio(created).uuid == "custody-1"
        assert (
            client.custody.withdraw(
                created, Asset.ETH, "0.05", "0xdef", travelRule=TravelRulePlatform("Kraken")
            ).transaction
            == "transaction-2"
        )
        placed = client.trading.buy(created, Asset.ETH, "25.00", reference="order-42")
        assert (placed.tunnel, placed.state) == ("ORDER_UUID", OrderState.REGISTERED), placed
        order = client.trading.get(placed.tunnel)
        assert (order.state, order.received, client.trading.get(order).uuid) == (
            OrderState.DONE,
            0.0123,
            "ORDER_UUID",
        ), order
        assert client.trading.list(user=created, direction=TradingDirection.BUY).count == 2
        refused(lambda: client.trading.get("nope"), 404, "unknown_order")
        journal = client.transaction.list(user=created, status=TransactionState.PENDING, limit=100)
        assert journal.count == 3 and journal.items[1].source == TransactionSource.CUSTODY, journal
        transaction = client.transaction.get("BANK-TRANSFER-REF-42")  # by reference
        assert (transaction.uuid, transaction.credited, transaction.alert) == ("transaction-3", True, None), transaction
        assert transaction.owner is not None and transaction.owner.uuid == "CUSTOMER_UUID"
        assert client.transaction.get(transaction).uuid == "transaction-3"
        assert client.transaction.list(user=transaction.owner).count == 3  # the owner is a UserRef
        refused(lambda: client.transaction.get("nope"), 404, "unknown_transaction")
        providers = client.staking.providers(Asset.SOL)
        assert providers.count == 1 and providers.items[0].name == "figment_sol", providers
        assert providers.items[0].asset is not None and providers.items[0].asset.iso == "SOL"
        assert [f.name for f in providers.items[0].config][:3] == ["connector", "apr", "min_deposit"]
        assert client.staking.providers().count == 2 and client.core.list(type=CoreType.RAMP).count == 1
        assert client.core.list(state=CoreState.DISABLED).count == 0 and client.core.list().count == 5
        core = client.core.get("CORE_UUID")
        assert core.type == CoreType.STAKING and client.core.get(core).uuid == "CORE_UUID", core
        movement_created = client.staking.stake(created, Asset.SOL, "2", core.name)
        assert movement_created.uuid == "MOVEMENT_UUID", movement_created
        movement = client.staking.get(movement_created.uuid)
        assert (movement.kind, movement.state, movement.amount) == (
            StakingMovementKind.STAKE,
            StakingMovementState.COMPLETED,
            "2",
        ), movement
        position = movement.staking
        assert (position.uuid, position.state, position.data.rewards) == (
            "POSITION_UUID",
            StakingPositionState.ENABLED,
            "0.0123",
        )
        assert client.staking.get(movement).uuid == "MOVEMENT_UUID"
        client.staking.rewards(position)
        client.staking.rewards(position.uuid, "0.01")
        client.staking.unstake(position, "1")
        client.staking.unstake(position.uuid)
        assert client.staking.list(user=movement.owner, direction=StakingMovementKind.STAKE).count == 1
        assert client.staking.movements(user=created).count == 0
        operations = client.staking.operations(created, limit=50)
        assert operations.count == 2 and operations.items[1].event == "reward", operations
        assert operations.items[0].movement == "MOVEMENT_UUID" and operations.items[1].movement is None
        staking_portfolio = client.staking.portfolio(created)
        assert (staking_portfolio.balances.capital, len(staking_portfolio.histories.revenues.m)) == (256.8, 30)
        refused(lambda: client.staking.get("nope"), 404, "unknown_staking_movement")
        client.webhooks.activate("https://example.com/bitgen")
        client.webhooks.updateEndpoint("https://example.com/bitgen/v2")
        client.webhooks.regenerate()
        subscriptions = client.webhooks.list(includeArchived=True)
        assert subscriptions.secret.startswith("whsec_") and subscriptions.endpoint == "https://example.com/bitgen"
        assert [s.state for s in subscriptions.items] == [SubscriberState.ENABLED, SubscriberState.ARCHIVED]
        assert subscriptions.items[0].webhook.name == WebhookEventName.CUSTODY_SENT
        assert client.webhooks.subscribe(WebhookEventName.CUSTODY_SENT).uuid == "SUBSCRIBER_UUID"
        assert client.webhooks.subscribe(subscriptions.items[0].webhook).uuid == "SUBSCRIBER_UUID"
        client.webhooks.archive(subscriptions.items[0])
        client.webhooks.reactivate("SUBSCRIBER_UUID")
        attempts = client.webhooks.logs(subscriptions.items[0], limit=10)
        assert attempts.count == 2 and attempts.items[1].error == "connection refused", attempts
        assert attempts.items[0].payload["delivery_id"] == "delivery-1"
        catalog = client.webhooks.catalog()
        assert catalog.count == 5 and client.webhooks.catalogItem(catalog.items[0]).uuid == "WEBHOOK_UUID"
        refused(lambda: client.webhooks.catalogItem("nope"), 404, "unknown_webhook")
        secret = subscriptions.secret
        raw_body = b'{"delivery_id":"delivery-1","timestamp":1701000000,"event":"custody.sent","data":{"amount":"0.5"}}'
        timestamp = str(int(time.time()))
        digest = hmac.new(secret.encode(), timestamp.encode() + b"." + raw_body, hashlib.sha256).hexdigest()
        environ = {"HTTP_X_BITGEN_TIMESTAMP": timestamp, "HTTP_X_BITGEN_SIGNATURE": "sha256=" + digest}
        event = client.webhooks.verify(raw_body, environ, secret)
        assert (event.delivery_id, event.event, event.data) == (
            "delivery-1",
            WebhookEventName.CUSTODY_SENT,
            {"amount": "0.5"},
        )
        refused(lambda: client.webhooks.verify(raw_body, environ, "another-secret"), 0, "invalid_signature")
        refused(lambda: client.webhooks.verify(raw_body + b" ", environ, secret), 0, "invalid_signature")
        refused(lambda: client.webhooks.verify(raw_body, {}, secret), 0, "missing_signature")
        keys = client.apikeys.list(includeRevoked=True)
        assert keys.count == 1 and keys.items[0].state == ApikeyState.ENABLED, keys
        key = client.apikeys.get(keys.items[0])
        assert key.uuid == "3f6c2a9e-8b14-4d27-9e05-c1a7b4d3e812" and key.organization.owner is not None, key
        assert key.organization.owner.login == "ceo@acme.fr" and key.organization.hub is None
        calls = client.apikeys.logs(key, limit=50)
        assert calls.count == 2 and calls.items[1].status == 416, calls
        refused(lambda: client.apikeys.get("00000000-0000-4000-8000-000000000000"), 404, "unknown_apikey")
        new_key = signed_in.apikeys.create("backend", ["PERMISSION_NAME"], ApikeyDuration.ONE_YEAR)
        assert new_key.apiKey == "NEW_API_KEY_SECRET" and "NEW_API_KEY_SECRET" not in repr(new_key), new_key.name
        client.apikeys.revoke(key)
        try:
            client.apikeys.get("NEW_API_KEY_SECRET")
            raise AssertionError("a secret is refused as the name of a key")
        except ValueError as error:
            assert "NEW_API_KEY_SECRET" not in str(error), error

        invoices = client.invoice.list(limit=50)
        assert invoices.count == 1 and invoices.items[0].data.invoice.number == "BTGN-4F7K2M9QX1ZD", invoices
        assert invoices.items[0].state == InvoiceState.PENDING and invoices.items[0].amount == 420.0
        assert signed_in.invoice.download(invoices.items[0]).startswith("https://example.com/invoices/")
        refused(lambda: client.invoice.download("unknown"), 404, "unknown_invoice")

        alerts = signed_in.alert.list(status=AlertState.OPEN, limit=50)
        assert alerts.count == 1 and alerts.items[0].severity == "WARNING", alerts
        inspection = signed_in.alert.inspect(alerts.items[0])
        assert inspection.context.related_alerts_count == 2 and inspection.user["identity_state"] == "VALIDATED"
        signed_in.alert.proceed(alerts.items[0], "Checked")
        signed_in.alert.confirmDeclaration("ALERT_UUID", "TRACFIN_REFERENCE")
        try:
            client.alert.report("ALERT_UUID")
            raise AssertionError("a key is refused on alert.report")
        except ValueError as error:
            assert "needs a session" in str(error), error

        signed_in.customer.freeze("CUSTOMER_UUID")
        signed_in.customer.unfreeze("CUSTOMER_UUID")
        signed_in.customer.address("CUSTOMER_UUID", address="35 rue du Bac, 75007 Paris")
        links = client.customer.collaborations("CUSTOMER_UUID", includeRevoked=True)
        assert links.count == 1 and links.items[0].organization.name == "ACME", links
        try:
            client.customer.freeze("CUSTOMER_UUID")
            raise AssertionError("a key is refused on customer.freeze")
        except ValueError as error:
            assert "customer.freeze() needs a session" in str(error), error
        config = signed_in.organization.config()
        assert config.global_.user_can_actions and config.interface.color == "#1A1145", config
        signed_in.organization.configure({"interface": {"color": "#000000"}})

        signed_in.transaction.validate("TRANSACTION_UUID")
        signed_in.transaction.seize("TRANSACTION_UUID", iban="FR76", beneficiary="Trésor public", reference="SEIZURE")
        signed_in.custody.freeze("CUSTOMER_UUID", "ETH")
        try:
            client.transaction.validate("TRANSACTION_UUID")
            raise AssertionError("a key is refused on transaction.validate")
        except ValueError as error:
            assert "client.transaction.validate() needs a session" in str(error), error

        hubs = signed_in.hub.list()
        assert hubs.count == 1 and hubs.items[0].name == "ACME Group", hubs
        signed_in.hub.update(hubs.items[0], "ACME Holding")
        members = signed_in.hub.members("HUB_UUID")
        member_address = members.items[0].member.account.address
        assert member_address is not None and member_address.address == "8 rue de la Paix, 75002 Paris", members
        assert signed_in.hub.addMember("HUB_UUID", "paul@acme.fr", ["ROLE_HUB_ADMIN"]).uuid == "MEMBERSHIP_UUID"
        signed_in.hub.removeMember("HUB_UUID", "MEMBERSHIP_UUID")
        signed_in.hub.detach("HUB_UUID", signed_in.hub.organizations("HUB_UUID").items[0])
        subscription = signed_in.hub.subscription("HUB_UUID")
        assert subscription.label["en"] == "Growth offer" and subscription.features[0].label["fr"] == "Utilisateurs CRM"
        try:
            client.hub.list()
            raise AssertionError("a key is refused on hub.list")
        except ValueError as error:
            assert "client.hub.list() needs a session" in str(error), error

        bot = client.bot.create()
        assert bot.uuid == "BOT_UUID"
        bots = client.bot.list(includeClosed=True)
        assert bots.count == 1 and bots.items[0].login.startswith("bot_")
        read = client.bot.get(bot)
        assert read.uuid == bot.uuid and read.applications[0].extension.name == "auto-trading"
        module = client.bot.modules(bot).items[0]
        client.bot.assign(bot, module)
        client.bot.detach(bot, module)
        client.bot.close(bot)
        refused(lambda: client.bot.get("nope"), 404, "unknown_bot")

        strategy_created = client.autotrading.create(
            "Large cap momentum",
            "250.00",
            StrategyRisk.DYNAMIC,
            StrategyFrequency.AUTO,
            assets=[Asset.BTC, Asset.ETH],
            stopLoss=True,
            stopLossPercent="10",
        )
        assert strategy_created.uuid == "STRATEGY_UUID", strategy_created
        strategies = client.autotrading.list(includeClosed=True)
        assert strategies.count == 1 and strategies.items[0].name == "Large cap momentum", strategies
        strategy = client.autotrading.get(strategy_created)
        assert (strategy.state, strategy.capital, strategy.engaged) == (StrategyState.RUNNING, "250.00", "150.00")
        assert strategy.assets == ["BTC", "ETH"] and strategy.allocations == {}, strategy
        assert strategy.guards.trailingStopPercent == "8" and strategy.bot.login.startswith("bot_"), strategy
        client.autotrading.update(strategy, strategy.name, "400.00", StrategyRisk.DYNAMIC, StrategyFrequency.AUTO)
        client.autotrading.pause(strategy)
        client.autotrading.resume(strategy)
        client.autotrading.close(strategy)
        curve = client.autotrading.history(strategy)
        assert (curve.value, curve.unrealised, curve.performance.d) == ("162.81", "12.81", 1.16), curve
        assert curve.benchmark.all is None and len(curve.history.d) == 24, curve
        assert (curve.distribution[0].asset, curve.distribution[0].percent) == ("ETH", 62.39), curve
        strategy_journal = client.autotrading.journal(strategy, limit=50)
        assert strategy_journal.count == 3, strategy_journal
        assert strategy_journal.items[0].event == StrategyJournalEvent.SELL, strategy_journal
        assert strategy_journal.items[0].order == "ORDER_UUID", strategy_journal
        assert strategy_journal.items[1].reason == StrategyExitReason.TRAILING_STOP, strategy_journal
        totals = client.autotrading.portfolio()
        assert (totals.strategies, totals.value, totals.realisedGains) == (1, "162.81", "4.20"), totals
        refused(lambda: client.autotrading.get("nope"), 404, "unknown_strategy")

        # the session-side resources: one's own account, the organizations, the people, the invitations
        signed = signed_in
        me = signed.account.get()
        assert me.uuid == "CUSTOMER_UUID" and len(me.organizations) == 1, me
        assert me.client.tfa is not None and me.client.tfa.secret.startswith("CX23"), me
        waiting = me.organizations[0].collaboration
        assert waiting.state == CollaborationState.WAIT and waiting.uuid == "COLLABORATION_UUID", waiting
        assert waiting.invitation is not None and waiting.invitation.email == "jean@valjean.fr", waiting
        signed.account.update(theme="dark", locale=Locale.EN)
        signed.account.tfa(TfaMode.ENABLED, "123456", me.client.tfa.secret)
        signed.account.phishing("blue horse battery")
        own_links = signed.account.collaborations()
        assert own_links.count == 1 and own_links.items[0].roles == [CollaborationRole.EMPLOYEE], own_links
        signed.account.requestPasswordReset("jean@valjean.fr")
        signed_up = signed.account.register("new@valjean.fr", "THEIR_PASSWORD")
        assert signed_up.uuid == "CUSTOMER_UUID", signed_up
        activated = signed.account.activate(code="CODE_FROM_THE_EMAIL")
        assert activated is not None and activated.token == "A_SESSION_TOKEN", activated
        signed.auth.use(activated.token)

        organization = signed.organization.get()
        assert organization.name == "ACME" and organization.mode == OrganizationMode.ENTERPRISE, organization
        assert organization.hub is not None and organization.hub.isAvailable, organization
        organizations = signed.organization.list(limit=50)
        assert organizations.count == 1 and organizations.items[0].address.startswith("470 "), organizations
        assert not hasattr(signed.organization, "create")
        signed.organization.update(organization, name="ACME SAS")
        signed.organization.close(organization)

        collaborators = signed.collaborator.list(strict=True)
        assert collaborators.count == 1 and collaborators.items[0].login == "jean@valjean.fr", collaborators
        sent = collaborators.items[0].collaborations.manager[0]
        assert sent.state == CollaborationState.WAIT and sent.account == "jean@valjean.fr", sent
        people = signed.collaborator.accounts()
        assert people.count == 1 and people.items[0].isAvailable, people
        links = signed.collaborator.collaborations(organization, limit=50)
        assert links.count == 1 and links.items[0].organization.name == "ACME", links
        link = signed.collaborator.get(organization, links.items[0])
        assert link.manager is not None and link.manager.login == "manager@acme.fr", link
        added = signed.collaborator.add(organization, "CUSTOMER_UUID", [CollaborationRole.EMPLOYEE])
        assert added.uuid == "COLLABORATION_UUID", added
        signed.collaborator.assign(organization, "CUSTOMER_UUID", manager="MANAGER_UUID")
        signed.collaborator.update(organization, link, roles=[CollaborationRole.COMPLIANCE])
        signed.collaborator.removeRole(organization, link, CollaborationRole.COMPLIANCE)
        signed.collaborator.remove(organization, link, rebalanceTo="MANAGER_UUID")

        signed.invitation.accept(waiting.uuid)
        signed.invitation.decline(waiting.uuid)
        signed.invitation.resend(waiting.uuid)
        resent = signed.invitation.resendActivation("CUSTOMER_UUID")
        assert resent.uuid == "CUSTOMER_UUID", resent

        # the search: suggestions, a detailed search, a lookup, what is found nowhere, and what a key may not do
        matches = signed.search.customers("jane")
        assert matches[0].label == "jane.doe@example.com", matches
        found = signed.search.collaboratorsDetailed("john")
        assert found[0].collaborator is not None and found[0].organization.name, found
        assert signed.search.findOrganization("ACME", "name") is not None
        assert signed.search.findOrganization("unknown-organization", "name") is None

        # applications: the connectors of the organization, the store, an extension asked for, its course
        custody = signed.core.config()["CUSTODY"]
        assert custody.config[0].data.value == "***", custody
        signed.core.configure({"AML": {"enabled": True, "provider": "scorechain", "config": []}})
        assert signed.extension.list().items[0].name == "auto-trading"
        installed = signed.extension.installed().items[0]
        assert installed.bot is not None and installed.bot.uuid == "BOT_UUID", installed
        assert signed.extension.request("EXTENSION_UUID").uuid == "APPLICATION_UUID"
        suspended = signed.extension.suspend("APPLICATION_UUID")
        assert suspended is not None and suspended.ending == "SUSPEND", suspended
        assert signed.extension.cancel("APPLICATION_UUID") is None

        # identity: the questionnaire, a document, the renewal, and the review with a session
        answers: Any = {"source_income": "salary", "net_income": "under_15000", "experience": "never"}
        assert signed.identity.survey("CUSTOMER_UUID", answers) == "https://example.com/verification/SESSION_ID"
        signed.identity.upload(
            "CUSTOMER_UUID", {"mode": "residency", "residency": {"data": "JVBERi0xLjQK", "extension": "pdf"}}
        )
        assert signed.identity.renew("CUSTOMER_UUID", "KYC") == "reset"
        assert signed.identity.document("CUSTOMER_UUID", "residency") == ["JVBERi0xLjQK"]
        signed.identity.validate("CUSTOMER_UUID", "residency")

        # dashboard: the organization, and a customer
        board = signed.dashboard.organization()
        assert isinstance(board, OrganizationDashboard) and board.clients.active == 12, board
        assert signed.dashboard.customer("CUSTOMER_UUID").accounts.euro == 126.15
    finally:
        docs.close()
    resources = (
        "transport, auth, asset, customer, bank, custody, trading, transaction, core, staking, webhooks, apikeys, "
        "bot, autotrading, account, organization, collaborator, invitation, search, extension, identity, dashboard, "
        "invoice, alert, hub"
    )
    print(f"wheel smoke OK ({resources}) — bitgen {bitgen.VERSION} from {origin.parent}")


if __name__ == "__main__":
    main()
