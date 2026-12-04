"""The entry point of the SDK."""

from __future__ import annotations

import re

from bitgen._http import base_url
from bitgen._http import timeout as timeout_
from bitgen._http.auth import ApiKeyCredentials, Credentials, SessionCredentials
from bitgen._http.client import HttpClient
from bitgen._http.transport import HttpTransport
from bitgen.constants import Env
from bitgen.resources.account import AccountResource
from bitgen.resources.alert import AlertResource
from bitgen.resources.apikeys import ApikeysResource
from bitgen.resources.asset import AssetResource
from bitgen.resources.auth import AuthResource
from bitgen.resources.autotrading import AutotradingResource
from bitgen.resources.bank import BankResource
from bitgen.resources.bot import BotResource
from bitgen.resources.collaborator import CollaboratorResource
from bitgen.resources.core import CoreResource
from bitgen.resources.custody import CustodyResource
from bitgen.resources.customer import CustomerResource
from bitgen.resources.dashboard import DashboardResource
from bitgen.resources.extension import ExtensionResource
from bitgen.resources.hub import HubResource
from bitgen.resources.identity import IdentityResource
from bitgen.resources.invitation import InvitationResource
from bitgen.resources.invoice import InvoiceResource
from bitgen.resources.organization import OrganizationResource
from bitgen.resources.search import SearchResource
from bitgen.resources.staking import StakingResource
from bitgen.resources.trading import TradingResource
from bitgen.resources.transaction import TransactionResource
from bitgen.resources.webhooks import WebhooksResource
from bitgen.version import VERSION

_PRINTABLE_ASCII = re.compile(r"[\x20-\x7E]+")


class BitgenClient:
    """One instance per set of credentials — an API key, or the login and password of a user; the resources hang off it
    (`client.auth`, `client.customer`, `client.bank`, `client.custody`, `client.trading`, `client.transaction`,
    `client.staking`, `client.core`, `client.webhooks`, `client.apikeys`, `client.asset`, `client.bot`,
    `client.autotrading`, `client.account`, `client.organization`, `client.collaborator`, `client.invitation`). An
    invalid configuration raises a `ValueError` (or a `TypeError` on a wrong type) here, before any request is sent.

    ```python
    client = BitgenClient(scope="YOUR_ORGANIZATION_SCOPE", apiKey="YOUR_API_KEY", env=Env.SANDBOX)
    client = BitgenClient(login="user@example.com", password="THEIR_PASSWORD")  # the scope is chosen after signing in
    ```
    """

    auth: AuthResource
    """The session of a user: sign-in, second factor, sign-out"""
    customer: CustomerResource
    """The customers of the organization: creation, listing, accounts"""
    bank: BankResource
    """The EUR account of each customer"""
    custody: CustodyResource
    """The crypto wallets of each customer, per asset: deposit addresses, balances, on-chain withdrawals"""
    trading: TradingResource
    """Purchases and sales of crypto for a customer, through the exchange of the platform"""
    transaction: TransactionResource
    """The journal of the fiat and crypto movements of the organization, read-only"""
    staking: StakingResource
    """Staking positions of the customers: providers, movements, rewards, portfolio"""
    core: CoreResource
    """The catalogue of the connectors of the platform, read-only"""
    webhooks: WebhooksResource
    """The webhooks of the organization: endpoint and secret, subscriptions, delivery logs, catalogue, `verify`"""
    apikeys: ApikeysResource
    """The API keys of the organization and the journal of their calls; creating and revoking a key"""
    asset: AssetResource
    """The catalogue of assets, tickers and EUR price histories"""
    bot: BotResource
    """The technical customers the organization runs for its own account, and the modules they serve"""
    autotrading: AutotradingResource
    """The strategies of the automated-trading module, which the organization runs for its own account"""
    account: AccountResource
    """The account of the signed-in person, and the public calls around a session"""
    organization: OrganizationResource
    """The organizations of the caller"""
    collaborator: CollaboratorResource
    """The people of an organization and the roles they hold"""
    invitation: InvitationResource
    """The invitations received and sent"""
    search: SearchResource
    """People, hubs and organizations found from a few characters typed"""
    extension: ExtensionResource
    """The extensions of the BITGEN store, and the ones an organization installed"""
    identity: IdentityResource
    """The verification of a person (KYC) or of a business (KYB): questionnaire, documents, renewal, review"""
    dashboard: DashboardResource
    """The figures of a home screen: the dashboard of an organization and the one of a customer"""
    invoice: InvoiceResource
    """The invoices of the organization, and the link to their PDF"""
    alert: AlertResource
    """The compliance alerts of the organization, and what its compliance does with them"""
    hub: HubResource
    """The hubs of the signed-in person: their members, their organizations, their subscription"""

    def __init__(
        self,
        *,
        scope: str | None = None,
        apiKey: str | None = None,
        env: str = Env.PRODUCTION,
        host: str | None = None,
        port: int | None = None,
        isSsl: bool = True,
        timeout: int | float = timeout_.DEFAULT,
        login: str | None = None,
        password: str | None = None,
        token: str | None = None,
        remember: bool = False,
    ) -> None:
        """Exactly one way to authenticate: `apiKey`, `login` with `password`, or `token`.

        :param scope: uuid of the organization the calls are made in (`BITGEN-Scope` header) — required with `apiKey`;
            a session may sign in without it and be given it by `useScope()`
        :param apiKey: the raw key of a machine integration (`Api-key` header)
        :param env: target environment, one of the `Env` constants — `Env.PRODUCTION` by default
        :param host: custom hostname (bare: no scheme, port or path), used instead of `env`
        :param port: port — with `host` (default 80) or `Env.LOCALHOST` (default 3002)
        :param isSsl: `https` (default) or `http`, with `host`
        :param timeout: request timeout in seconds, `30` by default, `0` = none
        :param login: email of the user to sign in as, with `password`
        :param password: their password
        :param token: token of a session already open, sent as is and never renewed
        :param remember: with `login` / `password`: a session of a week instead of an hour
        """
        # A key always names its organization; a session may choose it after signing in
        if scope is not None or apiKey is not None:
            _require_header_value("" if scope is None else scope, "scope")
        self._http = HttpClient(
            HttpTransport(),
            scope,
            _resolve_credentials(apiKey, login, password, token, remember),
            base_url.resolve(env, host, port, isSsl),
            timeout_.resolve(timeout),
            f"bitgen-sdk-python/{VERSION}",
        )
        self.auth = AuthResource(self._http)
        self.customer = CustomerResource(self._http)
        self.bank = BankResource(self._http)
        self.custody = CustodyResource(self._http)
        self.trading = TradingResource(self._http)
        self.transaction = TransactionResource(self._http)
        core = CoreResource(self._http)  # built first: the staking providers are read from the core catalogue
        self.staking = StakingResource(self._http, core)
        self.core = core
        self.webhooks = WebhooksResource(self._http)
        self.apikeys = ApikeysResource(self._http)
        self.asset = AssetResource(self._http)
        self.bot = BotResource(self._http)
        self.autotrading = AutotradingResource(self._http)
        self.account = AccountResource(self._http)
        self.organization = OrganizationResource(self._http)
        self.collaborator = CollaboratorResource(self._http)
        self.invitation = InvitationResource(self._http)
        self.search = SearchResource(self._http)
        self.extension = ExtensionResource(self._http)
        self.identity = IdentityResource(self._http)
        self.dashboard = DashboardResource(self._http)
        self.invoice = InvoiceResource(self._http)
        self.alert = AlertResource(self._http)
        self.hub = HubResource(self._http)

    def useScope(self, scope: str) -> None:
        """Work in this organization from now on — its uuid replaces the `scope` of the configuration, the credentials
        stay. With a session, it is how the organization chosen among the `organizations` of the sign-in is given."""
        _require_header_value(scope, "scope")
        self._http.useScope(scope)


def _resolve_credentials(
    apiKey: str | None, login: str | None, password: str | None, token: str | None, remember: bool
) -> Credentials:
    """The credentials of the configuration: exactly one way among a key, a login with its password, and a token of a
    session already open. The values are checked here, before any request, and never echoed in a message."""
    ways = [apiKey is not None, login is not None or password is not None, token is not None]
    if ways.count(True) != 1:
        raise ValueError("exactly one of apiKey, login with password, and token is needed")
    if apiKey is not None:
        _require_header_value(apiKey, "apiKey")
        return ApiKeyCredentials(apiKey)
    if token is not None:
        _require_header_value(token, "token")
        return SessionCredentials(None, None, remember, token)
    # login and password travel in a body, not in a header: any non-empty string goes
    _require_text(login, "login")
    _require_text(password, "password")
    return SessionCredentials(login, password, remember, None)


def _require_text(value: object, name: str) -> None:
    """A value the API receives in a body and that must not be empty — the value itself is never echoed. An argument
    left out is a `ValueError` like an empty one: it is the way of authenticating that is incomplete, not the type."""
    if value is not None and not isinstance(value, str):
        raise TypeError(f"{name} must be a non-empty string")
    if value is None or value.strip() == "":
        raise ValueError(f"{name} must be a non-empty string")


def _require_header_value(value: object, name: str) -> None:
    """Non-empty printable ASCII (a header value) — the value itself is never echoed"""
    if not isinstance(value, str):
        raise TypeError(f"{name} must be a non-empty string")
    if value == "":
        raise ValueError(f"{name} must be a non-empty string")
    if not _PRINTABLE_ASCII.fullmatch(value):
        raise ValueError(f"{name} contains invalid characters (printable ASCII expected)")
