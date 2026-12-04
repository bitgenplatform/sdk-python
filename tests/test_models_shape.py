"""Every model the resources return, built from the realistic fixtures of the resource tests: frozen, equal by value,
and safe to cache, ship across processes or copy (`pickle`, `copy.deepcopy`) — what an integrator does with them."""

from __future__ import annotations

import copy
import dataclasses
import pickle
from collections.abc import Callable, Mapping
from typing import Any

import pytest

from bitgen.models import (
    Account,
    Alert,
    Apikey,
    Application,
    AuthSession,
    BankAccount,
    Bot,
    Collaboration,
    CollaborationMatch,
    Collaborator,
    Core,
    CoreSetting,
    CreatedApikey,
    Customer,
    CustomerDashboard,
    CustomerMatch,
    Extension,
    IdentityStep,
    Invoice,
    MatchedPerson,
    Me,
    Order,
    Organization,
    OrganizationDashboard,
    OrganizationListItem,
    Person,
    ScheduledEnding,
    SearchMatch,
    StakingMovement,
    Strategy,
    Transaction,
    UserOrganization,
    Wallet,
    WebhookSubscriptions,
)
from bitgen.models import Asset as AssetModel
from tests.test_account import COLLABORATION, ME
from tests.test_apikeys import APIKEY
from tests.test_applications import APPLICATION_ITEM, EXTENSION_ITEM, SETTINGS
from tests.test_asset import ETH
from tests.test_autotrading import STRATEGY
from tests.test_bank import ACCOUNT as BANK_ACCOUNT
from tests.test_bot import BOT
from tests.test_collaborator import PERSON
from tests.test_core import STAKING_CORE
from tests.test_custody import WALLET
from tests.test_customer import ACCOUNT, CUSTOMER
from tests.test_dashboard import CUSTOMER_BOARD, ORGANIZATION_BOARD
from tests.test_organization import LISTED, ORGANIZATION
from tests.test_search import RAW_ORGANIZATION, raw_person
from tests.test_staking import MOVEMENT
from tests.test_trading import ORDER
from tests.test_transaction import TRANSACTION
from tests.test_webhooks import SUBSCRIPTIONS

AUTH_SESSION: dict[str, Any] = {
    "user": "USER_UUID",
    "token": "A_SESSION_TOKEN",
    "startAt": 1_700_000_000,
    "endAt": 1_700_003_600,
    "rememberMe": False,
    "isTfaRequired": False,
    "organizations": [UserOrganization.from_dict(ME["organizations"][0])],
}


COLLABORATOR: dict[str, Any] = {key: value for key, value in PERSON.items() if key != "isAvailable"}
"""`GET /user` answers the same person without `isAvailable`"""


def auth_session(data: Mapping[str, Any]) -> AuthSession:
    """`AuthSession` is built by the client from the session it holds, not from an answer of a resource"""
    return AuthSession(**data)


INVOICE: dict[str, Any] = {
    "uuid": "invoice-1",
    "state": "PAID",
    "amount": 420,
    "data": {
        "title": "Invoice",
        "locale": "EN",
        "address": "1 rue",
        "items": [
            {"label": "Plan", "amount": 420, "quantity": 1, "amountWithoutVat": 350, "serviceCost": 0, "vat": 70}
        ],
        "invoice": {"date": "01/11/2023", "number": "N", "payment": [{"mode": "sepa"}]},
        "customer": {"firstname": "Ada", "lastname": "L", "email": "a@b.c"},
        "organization": {"name": "ACME", "number": "1", "vat": "FR1"},
    },
    "createdAt": 1,
    "updatedAt": 2,
}

CASES: list[tuple[Callable[[Mapping[str, Any]], object], dict[str, Any]]] = [
    (AssetModel.from_dict, ETH),
    (auth_session, AUTH_SESSION),
    (Customer.from_dict, CUSTOMER),
    (Account.from_dict, ACCOUNT),
    (BankAccount.from_dict, BANK_ACCOUNT),
    (Wallet.from_dict, WALLET),
    (Order.from_dict, ORDER),
    (Transaction.from_dict, TRANSACTION),
    (Core.from_dict, STAKING_CORE),
    (StakingMovement.from_dict, MOVEMENT),
    (WebhookSubscriptions.from_dict, SUBSCRIPTIONS),
    (Apikey.from_dict, APIKEY),
    (CreatedApikey.from_dict, {"apiKey": "a3f1" * 16, "name": "backend"}),
    (Invoice.from_dict, INVOICE),
    (
        Alert.from_dict,
        {
            "uuid": "a",
            "state": "OPEN",
            "severity": "WARNING",
            "type": "AML",
            "description": "d",
            "confidence": 1,
            "recommendation": None,
            "factors": [],
            "sources": {},
            "history": [],
            "incidentKey": None,
            "createdAt": 1,
            "updatedAt": 2,
            "user": {},
            "assignee": None,
            "organization": {},
            "risk_profile": None,
        },
    ),
    (Bot.from_dict, BOT),
    (Strategy.from_dict, STRATEGY),
    (Me.from_dict, ME),
    (Collaboration.from_dict, COLLABORATION),
    (Organization.from_dict, ORGANIZATION),
    (OrganizationListItem.from_dict, LISTED),
    (Person.from_dict, PERSON),
    (Collaborator.from_dict, COLLABORATOR),
    (SearchMatch.from_dict, {"id": "user-uuid", "label": "jane@acme.com"}),
    (CoreSetting.from_dict, SETTINGS["CUSTODY"]),
    (Extension.from_dict, EXTENSION_ITEM),
    (Application.from_dict, APPLICATION_ITEM),
    (ScheduledEnding.from_dict, {"ending": "SUSPEND", "endingAt": 1796825402}),
    (OrganizationDashboard.from_dict, ORGANIZATION_BOARD),
    (CustomerDashboard.from_dict, CUSTOMER_BOARD),
    (
        IdentityStep.from_dict,
        {
            "status": "IN_PROGRESS",
            "submittedAt": 1796154520,
            "selected": "passport",
            "history": [{"action": "request", "reason": "blurred", "at": 1796154521, "by": "officer-uuid"}],
        },
    ),
    (CustomerMatch.from_dict, {key: value for key, value in CUSTOMER.items() if key != "alert"}),
    (MatchedPerson.from_dict, raw_person("user-uuid", "employee@acme.fr")),
    (
        CollaborationMatch.from_dict,
        {
            "uuid": "collab-uuid",
            "createdAt": 1777027045,
            "state": "ENABLED",
            "isAvailable": True,
            "collaborator": raw_person("user-uuid", "employee@acme.fr"),
            "manager": None,
            "organization": RAW_ORGANIZATION,
            "invitation": None,
            "roles": ["ROLE_EMPLOYEE"],
            "mandate": "NONE",
            "mandatedAt": None,
        },
    ),
]


@pytest.mark.parametrize(("build", "data"), CASES, ids=[build.__qualname__.split(".")[0] for build, _ in CASES])
def test_models_are_frozen_compare_by_value_and_survive_pickle_and_deepcopy(
    build: Callable[[Mapping[str, Any]], object], data: dict[str, Any]
) -> None:
    model = build(data)
    assert dataclasses.is_dataclass(model)
    assert model == build(data)
    assert pickle.loads(pickle.dumps(model)) == model
    assert copy.deepcopy(model) == model
    first = dataclasses.fields(model)[0].name
    with pytest.raises(dataclasses.FrozenInstanceError):
        setattr(model, first, "x")
    # the nested models are frozen dataclasses as well: the whole tree is immutable
    for field in dataclasses.fields(model):
        nested = getattr(model, field.name)
        for item in nested if isinstance(nested, list) else [nested]:
            if dataclasses.is_dataclass(item) and not isinstance(item, type):
                with pytest.raises(dataclasses.FrozenInstanceError):
                    setattr(item, dataclasses.fields(item)[0].name, "x")
