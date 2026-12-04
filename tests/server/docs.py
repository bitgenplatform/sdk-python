"""The documentation server: the examples of README.md and readme/ run against it, it answers realistic bodies route by
route — extended with every resource. An unknown route is a `500` text, as the API answers."""

from __future__ import annotations

import json
from typing import Any
from urllib.parse import parse_qs, unquote, urlsplit

from tests.server import QuietHandler

NOW = 1_700_000_000


def ticker(price: float, marketcap: float, rank: int, change: float) -> dict[str, Any]:
    return {"price": price, "marketcap": marketcap, "rank": rank, "percentChange24h": change}


def history(current: float) -> dict[str, list[list[float]]]:
    def series(points: int, step: int) -> list[list[float]]:
        return [[NOW - (points - 1 - i) * step, round(current * (0.9 + i / points / 10), 2)] for i in range(points)]

    return {
        "d": series(24, 3600),
        "w": series(7, 86400),
        "m": series(30, 86400),
        "y": series(12, 2592000),
        "all": series(24, 2592000),
    }


def curve(current: float) -> dict[str, list[list[float]]]:
    """`history()` whose last point is pinned to the current value, as the API answers a strategy curve"""
    series = history(current)

    for points in series.values():
        if points:
            points[-1][1] = current

    return series


def asset(
    uuid: str,
    iso: str,
    label: str,
    contract: str,
    baseUnit: int,
    gasUnit: int,
    caip2: str,
    family: str,
    price: float,
    marketcap: float,
    rank: int,
    change: float,
) -> dict[str, Any]:
    return {
        "uuid": uuid,
        "state": "AVAILABLE",
        "iso": iso,
        "label": label,
        "contractAddress": contract,
        "baseUnit": baseUnit,
        "gasUnit": gasUnit,
        "logo": None,
        "data": "{}",
        "fees": {"low": None, "medium": None, "high": None, "computed": {"gas": str(gasUnit), "native": "0.000021"}},
        "ticker": ticker(price, marketcap, rank, change),
        "history": history(price),
        "network": {
            "uuid": f"net-{iso.lower()}",
            "state": "ENABLED",
            "caip2": caip2,
            "label": label,
            "gasBase": 1,
            "data": "{}",
            "type": {"uuid": f"type-{family}", "code": family, "label": family, "data": "{}"},
        },
    }


ASSETS: dict[str, dict[str, Any]] = {
    "btc": asset(
        "asset-btc",
        "BTC",
        "Bitcoin",
        "",
        8,
        250,
        "bip122:000000000019d6689c085ae165831e93",
        "UTXO",
        61230.4,
        1.2e12,
        1,
        -1.2,
    ),
    "eth": asset("asset-eth", "ETH", "Ethereum", "", 18, 21000, "eip155:1", "EVM", 2031.5, 2.44e11, 2, 0.8),
    "usdc": asset(
        "asset-usdc",
        "USDC",
        "USD Coin",
        "0xa0b86991c6218b36c1d19d4a2e9eb0ce3606eb48",
        6,
        65000,
        "eip155:1",
        "EVM",
        0.92,
        3.3e10,
        6,
        0.0,
    ),
    "sol": asset(
        "asset-sol",
        "SOL",
        "Solana",
        "",
        9,
        5000,
        "solana:5eykt4UsFv8P8NJdTREpY1vzqKqZKvdp",
        "SOLANA",
        128.4,
        5.6e10,
        5,
        2.1,
    ),
}


def identity(mode: str) -> dict[str, Any]:
    form: dict[str, Any] = (
        {"activity": "software", "submittedAt": 1699000000, "score": 8}
        if mode == "KYB"
        else {
            "european_residency": True,
            "ppe": False,
            "ppp": False,
            "source_income": "salary",
            "net_income": "30k-50k",
            "experience": "beginner",
            "submittedAt": 1699000000,
            "score": 12,
        }
    )
    steps = (
        ["info", "kbis", "status", "domiciliation", "rbe"]
        if mode == "KYB"
        else ["info", "selfie", "identity", "residency"]
    )
    return {
        "uuid": f"identity-{mode.lower()}",
        "state": "VALIDATED",
        "mode": mode,
        "form": form,
        "data": {
            "steps": {step: {"status": "VALIDATED", "submittedAt": 1699000000} for step in steps},
            "notifications": True,
            "verificationUrl": None,
            "hosted": False,
        },
        "validatedAt": 1699003600,
        "expiresAt": 1730539600,
        "renewalNotifiedAt": None,
    }


def customer_account() -> dict[str, Any]:
    return {
        "email": "jean@valjean.fr",
        "firstname": "Jean",
        "lastname": "Valjean",
        "fin": None,
        "birthdate": 315532800,
        "phoneNumber": 612345678,
        "phoneZone": "+33",
        "address": {"uuid": "address-1", "state": "VALIDATED", "address": "1 rue de Paris, 75001 Paris"},
        "referralCode": "JEAN42",
    }


def setup() -> dict[str, Any]:
    return {
        "theme": "light",
        "currency": "EUR",
        "locale": "FR",
        "choosenOrganization": "CUSTOMER",
        "needActivation": False,
        "notify": True,
        "onboarding": True,
    }


CUSTOMER: dict[str, Any] = {
    "uuid": "CUSTOMER_UUID",
    "state": "ENABLED",
    "isAvailable": True,
    "createdAt": 1699000000,
    "login": "jean@valjean.fr",
    "canLogin": True,
    "account": customer_account(),
    "client": {"roles": ["ROLE_USER"], "hasTfa": False, "hasPhishing": False, "isValid": True},
    "action": {"setup": setup()},
    "identity": identity("KYC"),
    "business": [],
    "collaborations": {
        "collaborator": [
            {
                "uuid": "collaboration-1",
                "state": "ENABLED",
                "roles": ["ROLE_USER"],
                "organization": "ACME",
                "organizationUuid": "YOUR_ORGANIZATION_SCOPE",
                "manager": "MANAGER_UUID",
            }
        ],
        "manager": [],
    },
    "alert": [],
}
SESSION: dict[str, Any] = {
    "accessToken": "A_SESSION_TOKEN",
    "sessionStartAt": NOW,
    "sessionEndAt": NOW + 3600,
    "rememberMe": False,
    "data": [],
}
"""The session a sign-in answers — an hour, as the API opens it without `remember`"""

ACCOUNT: dict[str, Any] = {
    "uuid": "CUSTOMER_UUID",
    "identity": identity("KYC"),
    "business": [],
    "account": {**customer_account(), "address": {"uuid": "address-1", "address": "1 rue de Paris, 75001 Paris"}},
    "notifications": {"login": True, "newsletter": False},
    "setup": setup(),
}
FEES: dict[str, Any] = {
    "deposit": {"percent": -1, "fiat": -1},
    "transaction": {"percent": -1, "fiat": -1},
    "staking": {"percent": -1, "fiat": -1},
    "custody": {"percent": -1, "fiat": -1},
    "exit": {"percent": -1, "fiat": -1},
}
HUB_BRIEF: dict[str, Any] = {"uuid": "hub-1", "state": "ENABLED", "name": "HUB", "options": {}}
HUB_DETAILS: dict[str, Any] = {
    "uuid": "hub-1",
    "updatedAt": NOW,
    "createdAt": NOW,
    "state": "ENABLED",
    "isAvailable": True,
    "name": "HUB",
    "options": {},
}
ORGANIZATION_OWNER: dict[str, Any] = {
    "uuid": "CUSTOMER_UUID",
    "login": "jean@valjean.fr",
    "firstname": "Jean",
    "lastname": "Valjean",
}
ORGANIZATION_CORE: dict[str, Any] = {
    "name": "ACME",
    "registrationNumber": "834477747",
    "vat": "FR23834477747",
    "options": {"canMandate": False, "openApi": True},
    "mode": "enterprise",
    "fees": FEES,
    "owner": ORGANIZATION_OWNER,
}
ORGANIZATION_FULL: dict[str, Any] = {
    "uuid": "YOUR_ORGANIZATION_SCOPE",
    "createdAt": NOW,
    "state": "ENABLED",
    "address": {"uuid": "address-2", "address": "470 Prom. des Anglais, 06200 Nice"},
    "hub": HUB_DETAILS,
    **ORGANIZATION_CORE,
}
ORGANIZATION_LISTED: dict[str, Any] = {
    "uuid": "YOUR_ORGANIZATION_SCOPE",
    "createdAt": NOW,
    "state": "ENABLED",
    "address": "470 Prom. des Anglais, 06200 Nice",
    "hub": HUB_BRIEF,
    **ORGANIZATION_CORE,
}
COLLABORATION_LINK: dict[str, Any] = {
    "uuid": "COLLABORATION_UUID",
    "state": "WAIT",
    "invitation": {"state": "SENT", "email": "jean@valjean.fr", "firstname": "Jean", "lastname": "Valjean"},
    "roles": ["ROLE_ADMIN"],
    "mandate": "NONE",
    "mandatedAt": None,
}
# the keys in the order the API answers them: `organizations` and `client` sit before `setup`
ME: dict[str, Any] = {
    "uuid": ACCOUNT["uuid"],
    "identity": ACCOUNT["identity"],
    "business": ACCOUNT["business"],
    "organizations": [
        {
            **{key: value for key, value in ORGANIZATION_FULL.items() if key != "createdAt"},
            "collaboration": COLLABORATION_LINK,
        }
    ],
    "account": ACCOUNT["account"],
    "notifications": ACCOUNT["notifications"],
    "client": {
        "roles": ["ROLE_USER"],
        "hasTfa": False,
        "hasPhishing": False,
        "isValid": True,
        "tfa": {"secret": "CX23AO5GUQ7QRUJ67MVV", "qrc": "otpauth://totp/BITGEN:account"},
    },
    "setup": ACCOUNT["setup"],
    "session": SESSION,
}
"""`GET /account`: the account of the signed-in person, with an invitation awaiting an answer"""

COLLABORATION_FULL: dict[str, Any] = {
    "uuid": "COLLABORATION_UUID",
    "createdAt": NOW,
    "state": "ENABLED",
    "collaborator": {"uuid": "CUSTOMER_UUID", "state": "ENABLED", "login": "jean@valjean.fr", "bot": False},
    "manager": {"uuid": "MANAGER_UUID", "state": "ENABLED", "login": "manager@acme.fr", "bot": False},
    "organization": {
        "uuid": "YOUR_ORGANIZATION_SCOPE",
        "createdAt": NOW,
        "state": "ENABLED",
        "hub": HUB_BRIEF,
        "name": "ACME",
        "mode": "enterprise",
        "owner": ORGANIZATION_OWNER,
    },
    "invitation": None,
    "roles": ["ROLE_EMPLOYEE"],
    "mandate": "NONE",
    "mandatedAt": None,
}
# `GET /config/{organization}`: the configuration of an organization, every key the API knows
CONFIGURATION: dict[str, Any] = {
    "uuid": "CONFIGURATION_UUID",
    "state": "CREATED",
    "data": {
        "global": {
            "domain": "app.acme.fr",
            "user_can_actions": True,
            "users_notifications": {
                "identity_validated": True,
                "identity_step_rejected": True,
                "identity_step_requested": True,
                "identity_renewed": True,
                "identity_expiring": True,
                "bank_credited": False,
                "custody_received": True,
                "trading_sell_credited": False,
            },
            "apps_access": {"bitgen_cgp": True},
        },
        "interface": {"logo": "data:image/png;base64,iVBORw0=", "color": "#1A1145", "textColor": "#FFFFFF"},
    },
}

HUB_DOC: dict[str, Any] = {"uuid": "HUB_UUID", "state": "ENABLED", "name": "ACME Group", "options": []}
MEMBER_DOC: dict[str, Any] = {
    "uuid": "MEMBERSHIP_UUID",
    "createdAt": 1_698_796_800,
    "state": "ENABLED",
    "member": {
        "uuid": "MANAGER_UUID",
        "state": "ENABLED",
        "login": "marie@acme.fr",
        "account": {
            "email": "marie@acme.fr",
            "firstname": "Marie",
            "lastname": "Dupont",
            "fin": None,
            "phoneNumber": 612345678,
            "phoneZone": "+33",
            "address": {"uuid": "ADDRESS_UUID", "state": "CREATED", "address": "8 rue de la Paix, 75002 Paris"},
        },
        "bot": False,
    },
    "hub": HUB_DOC,
    "roles": ["ROLE_HUB_OWNER"],
}
HUB_SUBSCRIPTION: dict[str, Any] = {
    "label": json.dumps({"fr": "Offre Growth", "en": "Growth offer"}),
    "description": json.dumps({"fr": "Pour une organisation en croissance", "en": "For a growing organization"}),
    "price": 350,
    "setupFee": 0,
    "cycle": "monthly",
    "features": [
        {
            "label": json.dumps({"fr": "Utilisateurs CRM", "en": "CRM users"}),
            "description": json.dumps({"fr": "Nombre d'utilisateurs du CRM", "en": "Number of CRM users"}),
            "data": 20,
            "isHidden": False,
        }
    ],
    "enrollment": {"state": "ENABLED", "startedAt": 1_698_796_800, "nextAt": 1_701_388_800},
}
HUB_ORGANIZATION_DOC: dict[str, Any] = {
    "uuid": "YOUR_ORGANIZATION_SCOPE",
    "createdAt": 1_698_796_800,
    "state": "ENABLED",
    "name": "ACME",
    "owner": {"uuid": "MANAGER_UUID", "login": "marie@acme.fr", "firstname": "Marie", "lastname": "Dupont"},
}

PERSON_DOC: dict[str, Any] = {
    "uuid": "CUSTOMER_UUID",
    "createdAt": NOW,
    "state": "ENABLED",
    "isAvailable": True,
    "login": "jean@valjean.fr",
    "account": customer_account(),
    "client": {"roles": ["ROLE_USER"], "hasTfa": False, "hasPhishing": False, "isValid": True},
    "action": {"setup": setup()},
    "identity": identity("KYC"),
    "canLogin": True,
    "bot": False,
    "collaborations": {
        "collaborator": [
            {
                "uuid": "COLLABORATION_UUID",
                "state": "WAIT",
                "roles": ["ROLE_EMPLOYEE"],
                "organization": "ACME",
                "organizationUuid": "YOUR_ORGANIZATION_SCOPE",
                "manager": "MANAGER_UUID",
            }
        ],
        "manager": [
            {
                "uuid": "COLLABORATION_UUID",
                "state": "WAIT",
                "mandate": "NONE",
                "mandatedUntil": None,
                "account": "jean@valjean.fr",
                "organizationUuid": "YOUR_ORGANIZATION_SCOPE",
                "roles": ["ROLE_EMPLOYEE"],
            }
        ],
    },
}
COLLABORATOR_DOC: dict[str, Any] = {key: value for key, value in PERSON_DOC.items() if key != "isAvailable"}

# `client.core.config()` and `client.extension`: what an organization installed, and the store
CORE_SETTINGS: dict[str, Any] = {
    "CUSTODY": {
        "enabled": True,
        "provider": "fireblocks",
        "config": [
            {"name": "apiKey", "data": {"type": "password", "value": "***"}},
            {
                "name": "webhook_receiver",
                "data": {"type": "webhook", "value": "https://api.bitgen.com/custody/webhooks/TOKEN"},
            },
        ],
    },
    "AML": {
        "enabled": True,
        "provider": "scorechain",
        "config": [
            {"name": "api_key", "data": {"type": "password", "value": "***"}},
            {"name": "threshold", "data": {"type": "int", "value": 50}},
        ],
    },
    "STAKING": {"enabled": True, "provider": None, "config": []},
}
ALERT: dict[str, Any] = {
    "uuid": "ALERT_UUID",
    "updatedAt": 1701010800,
    "createdAt": 1701007200,
    "state": "OPEN",
    "organization": {"uuid": "YOUR_ORGANIZATION_SCOPE", "state": "ENABLED", "hub": None, "name": "ACME"},
    "user": {
        "uuid": "CUSTOMER_UUID",
        "account": {"email": "jean@valjean.fr", "firstname": "Jean", "lastname": "Valjean", "fin": None},
        "bot": False,
    },
    "assignee": None,
    "severity": "WARNING",
    "type": "SUSPICIOUS_ACTIVITY",
    "description": "Two on-chain withdrawals to a new address within a minute",
    "confidence": 72,
    "recommendation": "Ask the customer about the destination of the funds",
    "factors": ["velocity", "new counterparty"],
    "sources": {"observation": {"source": "custody", "transaction": "WITHDRAWAL_TRANSACTION_UUID"}},
    "history": [],
    "incidentKey": "INCIDENT_KEY",
}
INVOICE: dict[str, Any] = {
    "uuid": "INVOICE_UUID",
    "updatedAt": 1698800000,
    "createdAt": 1698796800,
    "state": "PENDING",
    "data": {
        "title": "Customer invoice",
        "emailTemplate": "Billing/Invoice/Business/Renewal",
        "locale": "EN",
        "address": "12 rue de Rivoli, 75004 Paris, France",
        "items": [
            {
                "label": "Subscription: Growth",
                "amount": 420,
                "quantity": 1,
                "amountWithoutVat": 350,
                "serviceCost": 0,
                "vat": 70,
            }
        ],
        "invoice": {"date": "01/11/2023", "number": "BTGN-4F7K2M9QX1ZD", "payment": [{"mode": "sepa"}]},
        "customer": {"firstname": "Marie", "lastname": "Dupont", "email": "marie@acme.fr"},
        "organization": {"name": "ACME", "number": "123456789", "vat": "FR00123456789"},
    },
    "amount": 420,
}
DASHBOARD_ORGANIZATION: dict[str, Any] = {
    "at": 1701003600,
    "aum": {"total": 48210.37, "month": 4.12},
    "clients": {"active": 12, "new": 2},
    "performance": {"value": 3.42, "market": 5.1},
    "staking": {"revenues": 1.63, "apy": 3.1},
    "capital": {
        "d": [[1700996400, 48102.4], [1701000000, 48190.05], [1701003600, 48210.37]],
        "w": [[1700996400, 48102.4], [1701000000, 48190.05], [1701003600, 48210.37]],
        "m": [[1700996400, 48102.4], [1701000000, 48190.05], [1701003600, 48210.37]],
        "y": [[1700996400, 48102.4], [1701000000, 48190.05], [1701003600, 48210.37]],
        "all": [[1700996400, 48102.4], [1701000000, 48190.05], [1701003600, 48210.37]],
    },
    "assets": [
        {"label": "Ethereum", "value": 61.42},
        {"label": "Bitcoin", "value": 30.15},
        {"label": "Euro", "value": 8.43},
    ],
    "alerts": {"count": 0, "items": []},
    "transactions": [
        {"name": "Jean Valjean", "action": "buy", "asset": "ETH", "amount": 0.02437, "value": 50.0, "date": 1701003600},
        {"name": "Jean Valjean", "action": "stake", "asset": "ETH", "amount": 0.5, "value": None, "date": 1699318800},
    ],
}
DASHBOARD_CUSTOMER: dict[str, Any] = {
    "accounts": {"euro": 126.15, "crypto": 1120.18, "staking": 1017.38},
    "capital": {
        "d": [[1700996400, 2240.12], [1701000000, 2262.89], [1701003600, 2263.71]],
        "w": [[1700996400, 2240.12], [1701000000, 2262.89], [1701003600, 2263.71]],
        "m": [[1700996400, 2240.12], [1701000000, 2262.89], [1701003600, 2263.71]],
        "y": [[1700996400, 2240.12], [1701000000, 2262.89], [1701003600, 2263.71]],
        "all": [[1700996400, 2240.12], [1701000000, 2262.89], [1701003600, 2263.71]],
    },
    "assets": [
        {"label": "Ethereum", "value": 67.38},
        {"label": "Bitcoin", "value": 27.05},
        {"label": "Euro", "value": 5.57},
    ],
}
EXTENSION: dict[str, Any] = {
    "uuid": "EXTENSION_UUID",
    "state": "ENABLED",
    "name": "auto-trading",
    "category": "AI",
    "label": {"fr": "Trading automatique", "en": "Automated trading"},
    "description": {"fr": "Un robot qui investit", "en": "A bot that invests"},
    "config": {
        "version": "1.0.0",
        "url": "www.bitgen.com",
        "access": "/autotrading",
        "logo": "data:image/svg+xml;base64,PHN2Zy8+",
        "banner": "data:image/png;base64,iVBORw0=",
    },
    "price": {"setup": 0, "amount": 350, "cycle": "monthly", "by": "organization"},
}
INSTALLED: dict[str, Any] = {
    "uuid": "APPLICATION_UUID",
    "createdAt": NOW,
    "state": "ENABLED",
    "mode": "APP",
    "extension": {"uuid": "EXTENSION_UUID", "state": "ENABLED"},
    "bot": {"uuid": "BOT_UUID", "state": "ENABLED", "login": "bot_xTsIUym8872s@YOUR_ORGANIZATION_SCOPE", "bot": True},
    "nextPaymentAt": NOW + 2_592_000,
    "ending": None,
    "endingAt": None,
    "config": "{}",
    "token": None,
}

# `client.search`: the suggestions, the same searches in detail, and the lookups by exact value
SEARCH_LABELS: dict[str, tuple[str, str]] = {
    "customer": ("CUSTOMER_UUID", "jane.doe@example.com"),
    "collaborator": ("COLLABORATOR_UUID", "john.smith@acme.com"),
    "accounts": ("CUSTOMER_UUID", "jane.doe@example.com"),
    "hub": ("HUB_UUID", "ACME Group"),
    "organization": ("ORGANIZATION_UUID", "ACME"),
}
SEARCH_GRIDS: dict[str, list[dict[str, Any]]] = {
    "customer": [{key: value for key, value in CUSTOMER.items() if key != "alert"}],
    "collaborator": [
        {
            **COLLABORATION_FULL,
            "isAvailable": True,
            "collaborator": {key: value for key, value in PERSON_DOC.items() if key != "collaborations"},
            "manager": None,
            "organization": ORGANIZATION_FULL,
        }
    ],
    "accounts": [PERSON_DOC],
    "hub": [{"uuid": "HUB_UUID", "state": "ENABLED", "name": "ACME Group", "options": []}],
    "organization": [ORGANIZATION_FULL],
}
"""`GET /user` answers the same person without `isAvailable`"""

BANK_ACCOUNT: dict[str, Any] = {
    "uuid": "bank-1",
    "message": "BTGN-4242",
    "iban": None,
    "bank": None,
    "bic": None,
    "balance": 150.0,
    "history": history(150.0),
    "pending": {"in": 0, "out": 0},
}
OPERATIONS: list[dict[str, Any]] = [
    {"txId": "op-1", "amount": 150.0, "direction": "DEPOSIT", "date": 1701000000, "info": None},
    {"txId": "op-2", "amount": 25.0, "direction": "PURCHASE", "date": 1701003600, "info": "ETH"},
]


def lookup(key: str) -> dict[str, Any] | None:
    """An asset by iso (any case) or uuid"""
    key = key.lower()
    for iso, item in ASSETS.items():
        if key in (iso, item["uuid"]):
            return item
    return None


def asset_ref(item: dict[str, Any]) -> dict[str, Any]:
    return {"uuid": item["uuid"], "iso": item["iso"], "label": item["label"]}


def wallet(uuid: str, item: dict[str, Any], address: str, balance: str, tag: str | None = None) -> dict[str, Any]:
    return {
        "uuid": uuid,
        "state": "CREATED",
        "type": "USER",
        "address": address,
        "addressLegacy": None,
        "tag": tag,
        "balance": balance,
        "asset": asset_ref(item),
    }


WALLETS: dict[str, dict[str, Any]] = {
    "eth": wallet("wallet-eth", ASSETS["eth"], "0xabc0000000000000000000000000000000000001", "0.5"),
    "btc": wallet("wallet-btc", ASSETS["btc"], "bc1qxy2kgdygjrsqtzq2n0yrf2493p83kkfjhx0wlh", "0.01"),
}
PORTFOLIO: dict[str, Any] = {"uuid": "custody-1", "type": "USER", "history": history(1628.0)}


def order(
    uuid: str,
    side: str,
    state: str,
    amount: str,
    reference: str | None,
    received: float | None,
    price: float | None,
    fee: float | None,
    completedAt: int | None,
    item: dict[str, Any],
) -> dict[str, Any]:
    return {
        "uuid": uuid,
        "state": state,
        "side": side,
        "amount": amount,
        "reference": reference,
        "received": received,
        "executedPrice": price,
        "fee": fee,
        "completedAt": completedAt,
        "createdAt": 1701000000,
        "user": {"uuid": "CUSTOMER_UUID", "login": "jean@valjean.fr"},
        "organization": {"uuid": "YOUR_ORGANIZATION_SCOPE", "name": "ACME"},
        "asset": asset_ref(item),
    }


ORDERS: dict[str, dict[str, Any]] = {
    "ORDER_UUID": order(
        "ORDER_UUID", "BUY", "DONE", "25.00", "order-42", 0.0123, 2031.5, 0.25, 1701003600, ASSETS["eth"]
    ),
    "order-2": order("order-2", "SELL", "DONE", "0.01", None, 20.06, 2031.5, 0.25, 1701007200, ASSETS["eth"]),
}

OWNER: dict[str, Any] = {
    "uuid": "CUSTOMER_UUID",
    "state": "ENABLED",
    "login": "jean@valjean.fr",
    "account": {"firstname": "Jean", "lastname": "Valjean", "fin": None},
}
ORGANIZATION: dict[str, Any] = {"uuid": "YOUR_ORGANIZATION_SCOPE", "state": "ENABLED", "name": "ACME", "hub": None}


def transaction(
    uuid: str,
    state: str,
    source: str,
    direction: str,
    iso: str,
    amount: float,
    eurValue: float | None,
    reference: str | None,
    credited: bool,
) -> dict[str, Any]:
    return {
        "uuid": uuid,
        "state": state,
        "source": source,
        "direction": direction,
        "asset": iso,
        "amount": amount,
        "eurValue": eurValue,
        "reference": reference,
        "credited": credited,
        "silent": False,
        "data": {},
        "createdAt": 1701000000,
        "updatedAt": 1701003600,
        "owner": OWNER,
        "assignee": None,
        "organization": ORGANIZATION,
        "alert": None,
    }


TRANSACTIONS: dict[str, dict[str, Any]] = {
    "transaction-1": transaction("transaction-1", "PENDING", "BANK", "OUT", "EUR", 50.0, None, None, False),
    "transaction-2": transaction(
        "transaction-2", "PENDING", "CUSTODY", "OUT", "ETH", 0.5, 1015.75, "withdraw-42", False
    ),
    "transaction-3": transaction(
        "transaction-3", "COMPLETED", "BANK", "IN", "EUR", 150.0, None, "BANK-TRANSFER-REF-42", True
    ),
}


def core(
    uuid: str,
    name: str,
    label: str,
    core_type: str,
    item: dict[str, Any] | None,
    fields: list[tuple[str, str, str, object]],
    state: str = "ENABLED",
) -> dict[str, Any]:
    config = [
        {
            "name": field,
            "label": {"fr": fr, "en": en},
            "data": {"type": "bool" if isinstance(value, bool) else "string", "value": value},
        }
        for field, fr, en, value in fields
    ]
    return {
        "uuid": uuid,
        "state": state,
        "name": name,
        "label": label,
        "type": core_type,
        "asset": None if item is None else asset_ref(item),
        "config": config,
    }


def staking_fields(connector: str, apr: str, min_deposit: str) -> list[tuple[str, str, str, object]]:
    return [
        ("connector", "Connecteur", "Connector", connector),
        ("apr", "Taux annuel", "Annual rate", apr),
        ("min_deposit", "Dépôt minimum", "Minimum deposit", min_deposit),
        ("deposit_locked_period", "Blocage du dépôt", "Deposit lock-up", "D@3"),
        ("rewards_locked_period", "Blocage des revenus", "Rewards lock-up", "D@7"),
        ("unstake_locked_period", "Blocage de sortie", "Unstake lock-up", "D@21"),
        ("can_choose_withdrawal", "Retrait partiel", "Partial withdrawal", True),
        ("can_choose_rewards", "Revenus partiels", "Partial rewards", True),
        ("min_rewards_eur", "Revenus minimum (EUR)", "Minimum rewards (EUR)", "5"),
    ]


CORES: dict[str, dict[str, Any]] = {
    "CORE_UUID": core(
        "CORE_UUID", "figment_sol", "Figment SOL", "STAKING", ASSETS["sol"], staking_fields("figment", "6.5", "1")
    ),
    "core-bitgen-eth": core(
        "core-bitgen-eth", "bitgen_eth", "BITGEN ETH", "STAKING", ASSETS["eth"], staking_fields("bitgen", "3.2", "0.1")
    ),
    "core-bank": core("core-bank", "manual_bank", "Manual bank", "RAMP", None, [("iban", "IBAN", "IBAN", "FR76…")]),
    "core-exchange": core(
        "core-exchange", "exchange", "Exchange", "TRADING", None, [("api_key", "Clé API", "API key", "")]
    ),
    "core-custodian": core(
        "core-custodian", "custodian", "Custodian", "CUSTODY", None, [("vault", "Coffre", "Vault", "main")]
    ),
}
MOVEMENT: dict[str, Any] = {
    "uuid": "MOVEMENT_UUID",
    "state": "COMPLETED",
    "kind": "STAKE",
    "provider": "figment_sol",
    "amount": "2",
    "createdAt": 1701000000,
    "updatedAt": 1701003600,
    "staking": {
        "uuid": "POSITION_UUID",
        "state": "ENABLED",
        "amount": "2",
        "error": None,
        "data": {"rewards": "0.0123", "lastRewardAt": 1701090000},
        "createdAt": 1701000000,
        "updatedAt": 1701090000,
        "core": {"uuid": "CORE_UUID", "name": "figment_sol", "label": "Figment SOL"},
    },
    "owner": OWNER,
    "asset": asset_ref(ASSETS["sol"]),
    "organization": {"uuid": "YOUR_ORGANIZATION_SCOPE", "state": "ENABLED", "name": "ACME"},
}
STAKING_OPERATIONS: list[dict[str, Any]] = [
    {
        "txId": "stk-op-1",
        "movement": "MOVEMENT_UUID",
        "asset": "SOL",
        "kind": "STAKE",
        "amount": "2",
        "price": 128.4,
        "value": 256.8,
        "event": "validated",
        "provider": "figment_sol",
        "date": 1701003600,
    },
    {
        "txId": "stk-op-2",
        "movement": None,
        "asset": "SOL",
        "kind": "REWARD",
        "amount": "0.0123",
        "price": 130.0,
        "value": 1.6,
        "event": "reward",
        "provider": "figment_sol",
        "date": 1701090000,
    },
]
STAKING_PORTFOLIO: dict[str, Any] = {
    "uuid": "staking-1",
    "balances": {"capital": 256.8, "revenues": 1.6},
    "histories": {"capital": history(256.8), "revenues": history(1.6)},
}


def webhook_type(uuid: str, name: str, fr: str, en: str, state: str = "ENABLED") -> dict[str, Any]:
    return {
        "uuid": uuid,
        "state": state,
        "name": name,
        "label": json.dumps({"fr": fr, "en": en}, ensure_ascii=False),
        "data": "{}",
    }


WEBHOOK_TYPES: dict[str, dict[str, Any]] = {
    "WEBHOOK_UUID": webhook_type("WEBHOOK_UUID", "custody.sent", "Crypto envoyée", "Crypto sent"),
    "webhook-2": webhook_type("webhook-2", "bank.credited", "Compte crédité", "Account credited"),
    "webhook-3": webhook_type("webhook-3", "trading.buy", "Achat", "Purchase"),
    "webhook-4": webhook_type("webhook-4", "user.created", "Client créé", "Customer created"),
    "webhook-5": webhook_type(
        "webhook-5", "organization.created", "Organisation créée", "Organization created", "ARCHIVED"
    ),
}
SUBSCRIPTIONS: dict[str, Any] = {
    "secret": "whsec_9f2c6b1e4d8a7c3b5e0f1a2d4c6b8e9a",
    "endpoint": "https://example.com/bitgen",
    "items": [
        {
            "uuid": "SUBSCRIBER_UUID",
            "state": "ENABLED",
            "updatedAt": 1701000000,
            "webhook": WEBHOOK_TYPES["WEBHOOK_UUID"],
        },
        {"uuid": "subscriber-2", "state": "ARCHIVED", "updatedAt": 1700000000, "webhook": WEBHOOK_TYPES["webhook-5"]},
    ],
}
DELIVERIES: list[dict[str, Any]] = [
    {
        "date": 1701000000,
        "webhook": "custody.sent",
        "url": "https://example.com/bitgen",
        "status": "SENT",
        "http_code": 204,
        "duration_ms": 87,
        "attempts": 1,
        "payload": {
            "delivery_id": "delivery-1",
            "timestamp": 1701000000,
            "event": "custody.sent",
            "data": {"wallet": "wallet-eth", "amount": "0.5"},
        },
        "error": None,
    },
    {
        "date": 1701003600,
        "webhook": "custody.sent",
        "url": "https://example.com/bitgen",
        "status": "FAILED",
        "http_code": None,
        "duration_ms": None,
        "attempts": 1,
        "payload": {"delivery_id": "delivery-2", "timestamp": 1701003600, "event": "custody.sent", "data": {}},
        "error": "connection refused",
    },
]
APIKEYS: dict[str, dict[str, Any]] = {
    "3f6c2a9e-8b14-4d27-9e05-c1a7b4d3e812": {
        "uuid": "3f6c2a9e-8b14-4d27-9e05-c1a7b4d3e812",
        "state": "ENABLED",
        "name": "backend",
        "permissions": [
            "customer.read",
            "customer.write",
            "bank.read",
            "custody.read",
            "custody.write",
            "trading.read",
            "trading.write",
        ],
        "expireAt": 1735689600,
        "createdAt": 1699000000,
        "organization": {
            "uuid": "YOUR_ORGANIZATION_SCOPE",
            "state": "ENABLED",
            "name": "ACME",
            "hub": None,
            "owner": {"uuid": "owner-1", "login": "ceo@acme.fr", "firstname": "Anne", "lastname": "Martin"},
        },
    },
}
APIKEY_LOGS: list[dict[str, Any]] = [
    {
        "date": 1701000000,
        "path": "GET /custody/CUSTOMER_UUID",
        "payload": '{"user":"CUSTOMER_UUID"}',
        "status": 200,
        "error": None,
    },
    {
        "date": 1701000060,
        "path": "PUT /bank/CUSTOMER_UUID",
        "payload": '{"amount":"50.00","iban":"****"}',
        "status": 416,
        "error": '{"error":true,"message":"requested_amount_error","code":416}',
    },
]

BOT_MODULE: dict[str, Any] = {
    "uuid": "MODULE_UUID",
    "createdAt": 1701100000,
    "state": "ENABLED",
    "extension": {
        "uuid": "EXTENSION_UUID",
        "state": "ENABLED",
        "name": "auto-trading",
        "category": "AI",
        "label": {"fr": "IA trading bot", "en": "AI trading bot"},
    },
}

BOTS: dict[str, dict[str, Any]] = {
    "BOT_UUID": {
        "uuid": "BOT_UUID",
        "createdAt": 1701100000,
        "state": "ENABLED",
        "isAvailable": True,
        "login": "bot_xTsIUym8872s@YOUR_ORGANIZATION_SCOPE",
        "applications": [BOT_MODULE],
    },
}


STRATEGY_GUARDS: dict[str, Any] = {
    "stopLoss": True,
    "stopLossPercent": "10",
    "takeProfit": True,
    "takeProfitPercent": "25",
    "trailingStop": False,
    "trailingStopPercent": "8",
    "orderLimits": True,
    "maxOrderPercent": "25",
    "minOrderAmount": "10",
    "autoPause": True,
    "autoPauseLoss": "5",
    "autoPauseStreak": "3",
}

STRATEGY: dict[str, Any] = {
    "uuid": "STRATEGY_UUID",
    "updatedAt": 1701100000,
    "createdAt": 1701000000,
    "state": "RUNNING",
    "organization": ORGANIZATION,
    "bot": {
        "uuid": "BOT_UUID",
        "state": "ENABLED",
        "login": "bot_xTsIUym8872s@YOUR_ORGANIZATION_SCOPE",
        "account": {"firstname": "ACME", "lastname": None, "fin": None},
    },
    "name": "Large cap momentum",
    "assets": ["BTC", "ETH"],
    "capital": "250.00",
    "installment": None,
    "allocation": "AUTO",
    "allocations": [],
    "risk": "DYNAMIC",
    "frequency": "AUTO",
    "endDate": None,
    "closing": "SELL_ALL",
    "guards": STRATEGY_GUARDS,
    "notifyMode": "THRESHOLDS",
    "closedAt": None,
    "nextRunAt": 1701103600,
    "idleReason": None,
    "losingStreak": 0,
    "realisedGains": "4.20",
    "trades": 3,
    "engaged": "150.00",
}

STRATEGY_HISTORY: dict[str, Any] = {
    "history": curve(162.81),
    "performance": {"d": 1.16, "w": 4.2, "m": 8.54, "y": None, "all": 8.54},
    "benchmark": {"d": -0.4, "w": 2.1, "m": 5.0, "y": None, "all": None},
    "value": "162.81",
    "engaged": "150.00",
    "unrealised": "12.81",
    "realisedGains": "4.20",
    "trades": 3,
    "distribution": [
        {"asset": "ETH", "amount": "101.58", "percent": 62.39},
        {"asset": "BTC", "amount": "61.23", "percent": 37.61},
    ],
}

STRATEGY_JOURNAL: list[dict[str, Any]] = [
    {
        "date": 1701100000,
        "event": "sell",
        "reason": None,
        "asset": "BTC",
        "amount": "0.0004",
        "quantity": "0",
        "cash": "24.80",
        "order": "ORDER_UUID",
    },
    {
        "date": 1701099999,
        "event": "guard",
        "reason": "trailing_stop",
        "asset": "BTC",
        "amount": None,
        "quantity": None,
        "cash": None,
        "order": "ORDER_UUID",
    },
    {
        "date": 1701000000,
        "event": "buy",
        "reason": None,
        "asset": "ETH",
        "amount": "25.00",
        "quantity": "0.0123",
        "cash": "25.00",
        "order": "ORDER_UUID",
    },
]

AUTOTRADING_PORTFOLIO: dict[str, Any] = {
    "history": curve(162.81),
    "performance": {"d": 1.16, "w": 4.2, "m": 8.54, "y": None, "all": 8.54},
    "benchmark": {"d": -0.4, "w": 2.1, "m": 5.0, "y": None, "all": None},
    "strategies": 1,
    "value": "162.81",
    "engaged": "150.00",
    "unrealised": "12.81",
    "realisedGains": "4.20",
}


class DocsHandler(QuietHandler):
    def _route(self) -> None:  # noqa: PLR0912, PLR0915 - one branch per route of the documentation server, it grows with the resources
        parts = urlsplit(self.path)
        segments = [unquote(segment) for segment in parts.path.split("/") if segment]
        length = int(self.headers.get("Content-Length") or 0)
        if length:
            self.rfile.read(length)
        method = self.command

        if method == "GET" and segments == []:
            self._answer(200, {"ping": "HELO", "name": "bitgen-api", "version": "4.0.0"})
        elif method == "POST" and segments == ["customer"]:
            self._answer(201, {"uuid": "CUSTOMER_UUID"})
        elif method == "GET" and segments == ["customer"]:
            self._answer(200, {"count": 1, "items": [CUSTOMER]})
        elif method in {"POST", "PATCH"} and segments == ["account", "login"]:
            # A sign-in: the account of the user with the session the SDK then carries, and their organizations — the
            # one the examples work in, and an invitation awaiting an answer
            working = {
                **ME["organizations"][0],
                "collaboration": {**COLLABORATION_LINK, "state": "ENABLED", "invitation": None},
            }
            invited = {**ME["organizations"][0], "uuid": "ANOTHER_ORGANIZATION_SCOPE", "name": "Globex"}
            self._answer(202, {**ACCOUNT, "organizations": [working, invited], "session": SESSION})
        elif (method == "DELETE" and segments == ["account", "login", "logout"]) or (
            method in {"POST", "PATCH"} and segments == ["account", "security", "password"]
        ):
            self._answer(202, [])
        elif method == "POST" and segments == ["account", "register"]:
            self._answer(201, {"uuid": "CUSTOMER_UUID"})
        elif method == "PATCH" and segments == ["account", "register"]:
            # An activation opens a session, unless the account may not sign in
            self._answer(202, {**ME, "uuid": "CUSTOMER_UUID"})
        elif method == "GET" and segments == ["account"]:
            self._answer(200, ME)
        elif method in {"PUT", "DELETE"} and segments == ["account"]:
            self._answer(200, [])
        elif method == "GET" and segments == ["account", "collaborations"]:
            self._answer(200, {"count": 1, "items": [COLLABORATION_FULL]})
        elif (
            (
                method == "PUT"
                and len(segments) == 2
                and segments[1:] in (["address"], ["password"], ["tfa"], ["phishing"])
            )
            or (method == "PATCH" and len(segments) == 3 and segments[1] in {"freeze", "unfreeze"})
            or (method == "PUT" and len(segments) == 3 and segments[1] == "address")
        ) and segments[0] == "account":
            # the writes of an account, and the freeze, the unfreeze and the address of a customer
            self._answer(200, [])
        elif method == "GET" and len(segments) == 3 and segments[0] == "account" and segments[2] == "collaborations":
            self._answer(200, {"count": 1, "items": [COLLABORATION_FULL]})
        elif method in {"GET", "PATCH"} and len(segments) == 2 and segments[0] == "config":
            self._answer(200, CONFIGURATION if method == "GET" else [])
        elif method == "GET" and segments == ["user"]:
            self._answer(200, {"count": 1, "items": [COLLABORATOR_DOC]})
        elif method == "GET" and segments == ["accounts"]:
            self._answer(200, {"count": 1, "items": [PERSON_DOC]})
        elif segments[:1] == ["hub"] or segments[:2] == ["subscription", "hub"]:
            self._hub(method, segments)
        elif method == "GET" and segments == ["alert"]:
            self._answer(200, {"count": 1, "items": [{**ALERT, "risk_profile": None}]})
        elif method == "GET" and len(segments) == 3 and segments[0] == "alert" and segments[2] == "inspect":
            inspected = {
                "uuid": "CUSTOMER_UUID",
                "bot": False,
                "identity_state": "VALIDATED",
                "age": 32,
                "risk_profile": None,
            }
            context = {"events_count": 67, "related_alerts_count": 2, "last_event_at": "2023-11-26T13:00:00+00:00"}
            self._answer(200, {"alert": ALERT, "user": inspected, "context": context})
        elif method == "PATCH" and segments[:1] == ["alert"] and len(segments) in (2, 3):
            self._answer(200, [])
        elif method == "GET" and segments == ["invoice"]:
            self._answer(200, {"count": 1, "items": [INVOICE]})
        elif method == "GET" and len(segments) == 3 and segments[0] == "invoice" and segments[2] == "download":
            link = {"url": "https://example.com/invoices/INVOICE_UUID.pdf?signature=SIGNATURE"}
            self._answer(200, link) if segments[1] == "INVOICE_UUID" else self._error(404, "unknown_invoice")
        elif method == "GET" and segments == ["crypto", "overview"]:
            self._answer(200, DASHBOARD_ORGANIZATION)
        elif method == "GET" and len(segments) == 3 and segments[:2] == ["crypto", "overview"]:
            self._answer(200, DASHBOARD_CUSTOMER)
        elif segments[:1] == ["identity"] and segments[1:2] in (["survey"], ["documents"], ["renew"]):
            self._identity(method, segments)
        elif segments[:2] == ["applications", "extensions"]:
            self._extensions(method, segments)
        elif (
            len(segments) == 3
            and segments[0] == "applications"
            and segments[1] != "core"
            and segments[2]
            in {
                "core",
                "apps",
                "extension",
            }
        ):
            self._installed(method, segments[2])
        elif method == "GET" and len(segments) == 3 and segments[:2] == ["bff", "search"]:
            uuid, label = SEARCH_LABELS.get(segments[2], ("UUID", "label"))
            self._answer(200, [{"id": uuid, "label": label}])
        elif method == "GET" and len(segments) == 4 and segments[:2] == ["bff", "search"] and segments[3] == "grid":
            self._answer(200, SEARCH_GRIDS.get(segments[2], []))
        elif method == "GET" and len(segments) == 5 and segments[:2] == ["bff", "loadby"]:
            # an object, or an empty list when nothing is found
            hit = not segments[3].startswith("unknown")
            label = SEARCH_LABELS.get(segments[2], ("", segments[3]))[1]
            self._answer(200, {"id": f"{segments[2].upper()}_UUID", "label": label} if hit else [])
        elif method == "GET" and segments == ["organization"]:
            self._answer(200, {"count": 1, "items": [ORGANIZATION_LISTED]})
        elif (
            method == "POST"
            and len(segments) in {3, 4}
            and segments[0] == "organization"
            and segments[2] == "collaborations"
        ):
            self._answer(201, {"uuid": "COLLABORATION_UUID"})
        elif (
            method == "GET" and len(segments) == 3 and segments[0] == "organization" and segments[2] == "collaborations"
        ):
            self._answer(200, {"count": 1, "items": [COLLABORATION_FULL]})
        elif (
            method == "GET" and len(segments) == 4 and segments[0] == "organization" and segments[2] == "collaborations"
        ):
            self._answer(200, COLLABORATION_FULL)
        elif method in {"PUT", "DELETE"} and segments[0] == "organization" and segments[2:3] == ["collaborations"]:
            self._answer(200, [])
        elif method == "GET" and len(segments) == 2 and segments[0] == "organization":
            self._answer(200, {**ORGANIZATION_FULL, "uuid": segments[1]})
        elif method in {"PUT", "DELETE"} and len(segments) == 2 and segments[0] == "organization":
            self._answer(200, [])
        elif method == "PATCH" and len(segments) == 2 and segments[0] == "invitation":
            self._answer(202, [])
        elif method == "POST" and len(segments) == 3 and segments[0] == "invitation" and segments[2] == "resend":
            self._answer(201, [])
        elif (
            method == "PATCH"
            and len(segments) == 3
            and segments[0] == "customer"
            and segments[2] == "resend-activation"
        ):
            self._answer(200, {"uuid": "CUSTOMER_UUID"})
        elif len(segments) == 2 and segments[0] == "account":
            self._answer(200, []) if method == "PUT" else self._answer(200, ACCOUNT)
        elif method == "POST" and segments == ["bank"]:
            self._answer(201, {"uuid": "deposit-1"})
        elif method == "GET" and len(segments) == 2 and segments[0] == "bank":
            self._answer(200, BANK_ACCOUNT)
        elif method == "PUT" and len(segments) == 2 and segments[0] == "bank":
            self._answer(200, {"transaction": "transaction-1"})
        elif method == "GET" and len(segments) == 3 and segments[0] == "bank" and segments[2] == "operations":
            self._answer(200, {"count": len(OPERATIONS), "items": OPERATIONS})
        elif method == "GET" and len(segments) == 2 and segments[0] == "custody":
            self._answer(200, list(WALLETS.values()))
        elif method == "PUT" and len(segments) == 2 and segments[0] == "custody":
            self._answer(200, {"transaction": "transaction-2"})
        elif method == "GET" and len(segments) == 3 and segments[0] == "custody" and segments[2] == "portfolio":
            self._answer(200, PORTFOLIO)
        elif method == "PATCH" and (
            (len(segments) == 3 and segments[0] == "custody") or (len(segments) == 2 and segments[0] == "transaction")
        ):
            # the compliance acts on a wallet, or decides on a transaction
            self._answer(200, [])
        elif method == "GET" and len(segments) == 3 and segments[0] == "custody":
            found = lookup(segments[2])
            if found is None:
                self._error(404, "unknown_asset")
            else:
                iso = str(found["iso"]).lower()
                known = WALLETS.get(iso) or wallet(f"wallet-{iso}", found, f"address-{iso}", "0")
                self._answer(200, {**known, "history": history(1015.75)})
        elif method == "POST" and segments == ["trading"]:
            self._answer(201, {"tunnel": "ORDER_UUID", "state": "REGISTERED"})
        elif method == "GET" and segments == ["trading", "orders"]:
            self._answer(200, {"count": len(ORDERS), "items": list(ORDERS.values())})
        elif method == "GET" and len(segments) == 2 and segments[0] == "trading":
            found_order = ORDERS.get(segments[1])
            self._error(404, "unknown_order") if found_order is None else self._answer(200, found_order)
        elif method == "GET" and segments == ["transaction"]:
            self._answer(200, {"count": len(TRANSACTIONS), "items": list(TRANSACTIONS.values())})
        elif method == "GET" and len(segments) == 2 and segments[0] == "transaction":
            key = segments[1]
            found_tx = TRANSACTIONS.get(key)  # by uuid, or by reference
            for candidate in TRANSACTIONS.values():
                if candidate["reference"] == key:
                    found_tx = candidate
            self._error(404, "unknown_transaction") if found_tx is None else self._answer(200, found_tx)
        elif method == "GET" and segments == ["applications", "core"]:
            query = {name: value[-1] for name, value in parse_qs(parts.query).items()}
            wanted = lookup(query["asset"]) if "asset" in query else None
            if "asset" in query and wanted is None:
                self._error(404, "unknown_asset")
            else:
                items = [
                    item
                    for item in CORES.values()
                    if ("type" not in query or item["type"] == query["type"])
                    and ("state" not in query or item["state"] == query["state"])
                    and (wanted is None or (item["asset"] or {}).get("uuid") == wanted["uuid"])
                ]
                self._answer(200, {"count": len(items), "items": items})
        elif method == "GET" and len(segments) == 3 and segments[:2] == ["applications", "core"]:
            found_core = CORES.get(segments[2])
            self._error(404, "unknown_core") if found_core is None else self._answer(200, found_core)
        elif method == "POST" and segments == ["staking"]:
            self._answer(201, {"uuid": "MOVEMENT_UUID"})
        elif method == "GET" and segments == ["staking"]:
            self._answer(200, {"count": 1, "items": [MOVEMENT]})
        elif method == "GET" and segments == ["staking", "movements"]:
            self._answer(200, {"count": 0, "items": []})
        elif method == "GET" and len(segments) == 2 and segments[0] == "staking":
            self._answer(200, MOVEMENT) if segments[1] == "MOVEMENT_UUID" else self._error(
                404, "unknown_staking_movement"
            )
        elif (
            method == "PUT"
            and len(segments) == 3
            and segments[0] == "staking"
            and segments[2] in ("rewards", "unstake")
        ):
            self._answer(200, [])
        elif method == "GET" and len(segments) == 3 and segments[0] == "staking" and segments[2] == "operations":
            self._answer(200, {"count": len(STAKING_OPERATIONS), "items": STAKING_OPERATIONS})
        elif method == "GET" and len(segments) == 3 and segments[0] == "staking" and segments[2] == "portfolio":
            self._answer(200, STAKING_PORTFOLIO)
        elif (
            method == "POST"
            and len(segments) == 4
            and segments[:2] == ["webhook", "security"]
            and segments[3] == "activate"
        ):
            self._answer(201, [])
        elif method == "PATCH" and segments[:2] == ["webhook", "security"] and len(segments) in (3, 4):
            self._answer(200, [])  # the endpoint update, or `/regenerate`
        elif method == "GET" and segments == ["webhook"]:
            self._answer(200, {"count": len(WEBHOOK_TYPES), "items": list(WEBHOOK_TYPES.values())})
        elif method == "GET" and len(segments) == 2 and segments[0] == "webhook":
            found_type = WEBHOOK_TYPES.get(segments[1])
            self._error(404, "unknown_webhook") if found_type is None else self._answer(200, found_type)
        elif method == "POST" and segments == ["webhooks"]:
            self._answer(201, {"uuid": "SUBSCRIBER_UUID"})
        elif method == "GET" and len(segments) == 2 and segments[0] == "webhooks":
            self._answer(200, SUBSCRIPTIONS)
        elif method == "DELETE" and len(segments) == 2 and segments[0] == "webhooks":
            self._answer(200, [])
        elif method == "POST" and len(segments) == 2 and segments[0] == "webhooks":
            self._answer(201, [])
        elif method == "GET" and len(segments) == 3 and segments[0] == "webhooks" and segments[2] == "logs":
            self._answer(200, {"count": len(DELIVERIES), "items": DELIVERIES})
        elif method == "GET" and len(segments) == 3 and segments[0] == "organization" and segments[2] == "apikeys":
            self._answer(200, {"count": len(APIKEYS), "items": list(APIKEYS.values())})
        elif method == "POST" and len(segments) == 3 and segments[0] == "organization" and segments[2] == "apikeys":
            self._answer(201, {"apiKey": "NEW_API_KEY_SECRET", "name": "backend"})
        elif method == "DELETE" and len(segments) == 4 and segments[0] == "organization" and segments[2] == "apikeys":
            self._answer(200, []) if segments[3] in APIKEYS else self._error(404, "unknown_apikey")
        elif method == "GET" and len(segments) == 4 and segments[0] == "organization" and segments[2] == "apikeys":
            found_key = APIKEYS.get(segments[3])
            self._error(404, "unknown_apikey") if found_key is None else self._answer(200, found_key)
        elif (
            method == "GET"
            and len(segments) == 5
            and segments[0] == "organization"
            and segments[2] == "apikeys"
            and segments[4] == "logs"
        ):
            self._answer(200, {"count": len(APIKEY_LOGS), "items": APIKEY_LOGS})
        elif method == "POST" and segments == ["bot"]:
            self._answer(201, {"uuid": "BOT_UUID"})
        elif method == "GET" and segments == ["bot"]:
            self._answer(200, {"count": len(BOTS), "items": list(BOTS.values())})
        elif method == "GET" and len(segments) == 3 and segments[0] == "bot" and segments[2] == "assign":
            self._answer(200, {"count": 1, "items": [BOT_MODULE]})
        elif method in ("PATCH", "DELETE") and len(segments) == 4 and segments[0] == "bot" and segments[2] == "assign":
            self._answer(200, {"uuid": segments[1]})
        elif method == "GET" and len(segments) == 2 and segments[0] == "bot":
            found_bot = BOTS.get(segments[1])
            self._error(404, "unknown_bot") if found_bot is None else self._answer(200, found_bot)
        elif method == "DELETE" and len(segments) == 2 and segments[0] == "bot":
            self._answer(200, {"uuid": segments[1]})
        elif method == "POST" and segments == ["extension", "autotrading", "strategy"]:
            self._answer(201, {"uuid": STRATEGY["uuid"]})
        elif method == "GET" and segments == ["extension", "autotrading", "strategies"]:
            self._answer(200, {"count": 1, "items": [STRATEGY]})
        elif method == "GET" and segments == ["extension", "autotrading", "portfolio"]:
            self._answer(200, AUTOTRADING_PORTFOLIO)
        elif (
            method == "GET"
            and len(segments) == 5
            and segments[:3] == ["extension", "autotrading", "strategy"]
            and segments[4] in ("history", "journal")
        ):
            if segments[3] != STRATEGY["uuid"]:
                self._error(404, "unknown_strategy")
            elif segments[4] == "history":
                self._answer(200, STRATEGY_HISTORY)
            else:
                self._answer(200, {"count": len(STRATEGY_JOURNAL), "items": STRATEGY_JOURNAL})
        elif method == "GET" and len(segments) == 4 and segments[:3] == ["extension", "autotrading", "strategy"]:
            self._answer(200, STRATEGY) if segments[3] == STRATEGY["uuid"] else self._error(404, "unknown_strategy")
        elif (
            method in ("PUT", "PATCH")
            and len(segments) == 4
            and segments[:3] == ["extension", "autotrading", "strategy"]
        ):
            # the API answers an empty list on a write that has nothing to say
            self._answer(200, []) if segments[3] == STRATEGY["uuid"] else self._error(404, "unknown_strategy")
        elif method == "GET" and segments == ["asset"]:
            self._answer(200, {"count": len(ASSETS), "items": list(ASSETS.values())})
        elif method == "GET" and len(segments) == 2 and segments[0] == "asset":
            found = lookup(segments[1])
            self._error(404, "unknown_asset") if found is None else self._answer(200, found)
        elif method == "GET" and segments == ["ticker"]:
            self._answer(
                200,
                {"count": len(ASSETS), "items": [{"iso": a["iso"], "ticker": a["ticker"]} for a in ASSETS.values()]},
            )
        elif method == "GET" and len(segments) == 2 and segments[0] == "ticker":
            found = lookup(segments[1])
            if found is None:
                self._error(404, "unknown_asset")
            else:
                self._answer(200, {"iso": found["iso"], "ticker": found["ticker"], "history": found["history"]})
        else:
            body = b"Internal Server Error"
            self.send_response(500)
            self.send_header("Content-Type", "text/plain")
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)

    def _extensions(self, method: str, segments: list[str]) -> None:
        action = segments[3] if len(segments) == 4 else None
        if method == "GET" and len(segments) == 2:
            self._answer(200, {"count": 1, "items": [EXTENSION]})
        elif method == "GET" and len(segments) == 3:
            self._answer(200, {**EXTENSION, "uuid": segments[2]})
        elif method == "PATCH" and action == "activate":
            self._answer(200, {"state": "ENABLED"})
        elif method == "PATCH" and action == "suspend":
            self._answer(200, {"ending": "SUSPEND", "endingAt": NOW + 2_000_000})
        elif method == "PATCH" and action == "cancel":
            self._answer(200, [])
        else:
            self._answer(404, {"error": True, "message": "not_found", "code": 404})

    def _identity(self, method: str, segments: list[str]) -> None:
        route = (method, segments[1], len(segments))
        if route == ("POST", "survey", 3):
            self._answer(201, {"url": "https://example.com/verification/SESSION_ID"})
        elif route == ("POST", "documents", 3):
            self._answer(201, [])
        elif route == ("GET", "documents", 4):
            self._answer(200, {"data": ["JVBERi0xLjQK"]})
        elif route == ("PATCH", "documents", 4):
            self._answer(200, [])
        elif route == ("PATCH", "renew", 4):
            self._answer(200, {"status": "reset"})
        else:
            self._error(404, "not_found")

    def _installed(self, method: str, what: str) -> None:
        if method == "GET" and what == "core":
            self._answer(200, CORE_SETTINGS)
        elif method == "PUT" and what == "core":
            self._answer(200, [])
        elif method == "GET" and what == "apps":
            self._answer(200, {"count": 1, "items": [INSTALLED]})
        elif method == "POST" and what == "extension":
            self._answer(201, {"uuid": "APPLICATION_UUID"})
        else:
            self._answer(404, {"error": True, "message": "not_found", "code": 404})

    def _hub(self, method: str, segments: list[str]) -> None:
        """The hubs of the person: a hub, its members, its organizations, its subscription — the canonical ACME Group"""
        tail = segments[2] if len(segments) > 2 else None
        if segments[0] == "subscription":
            self._answer(200, HUB_SUBSCRIPTION)
        elif method == "GET" and len(segments) == 1:
            self._answer(200, {"count": 1, "items": [HUB_DOC]})
        elif method == "GET" and len(segments) == 2:
            self._answer(200, HUB_DOC)
        elif method == "GET" and tail == "memberships":
            self._answer(200, {"count": 1, "items": [MEMBER_DOC]} if len(segments) == 3 else MEMBER_DOC)
        elif method == "POST" and tail == "memberships":
            self._answer(201, {"uuid": "MEMBERSHIP_UUID"})
        elif method == "GET" and tail == "organizations":
            self._answer(200, {"count": 1, "items": [HUB_ORGANIZATION_DOC]})
        else:
            self._answer(200, [])

    def _answer(self, status: int, body: object) -> None:
        encoded = json.dumps(body).encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(encoded)))
        self.end_headers()
        self.wfile.write(encoded)

    def _error(self, status: int, code: str) -> None:
        self._answer(status, {"error": True, "message": code, "code": status})

    do_GET = _route
    do_POST = _route
    do_PUT = _route
    do_PATCH = _route
    do_DELETE = _route
