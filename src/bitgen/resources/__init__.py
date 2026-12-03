"""The resources of the API, hung off `BitgenClient` (`client.auth`, `client.customer`, `client.bank`, `client.custody`,
`client.trading`, `client.transaction`, `client.staking`, `client.core`, `client.webhooks`, `client.apikeys`,
`client.asset`, `client.bot`, `client.autotrading`, `client.account`, `client.organization`, `client.collaborator`,
`client.invitation`, `client.search`, `client.extension`, `client.identity`, `client.dashboard`,
`client.invoice`, `client.alert`, `client.hub`). Importable for type annotations."""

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

__all__ = [
    "AccountResource",
    "AlertResource",
    "ApikeysResource",
    "AssetResource",
    "AuthResource",
    "AutotradingResource",
    "BankResource",
    "BotResource",
    "CollaboratorResource",
    "CoreResource",
    "CustodyResource",
    "CustomerResource",
    "DashboardResource",
    "ExtensionResource",
    "HubResource",
    "IdentityResource",
    "InvitationResource",
    "InvoiceResource",
    "OrganizationResource",
    "SearchResource",
    "StakingResource",
    "TradingResource",
    "TransactionResource",
    "WebhooksResource",
]
