"""`client.dashboard` against the fake transport (§ 11 undecies): the dashboard of an organization and of a customer."""

from __future__ import annotations

import inspect
import json
import re
from dataclasses import asdict
from typing import Any

import pytest

from bitgen import BitgenError
from bitgen._http.auth import SessionCredentials
from bitgen._http.client import HttpClient
from bitgen.models import Customer, CustomerDashboard, DashboardAction, OrganizationDashboard
from bitgen.resources.dashboard import DashboardResource
from tests.fake_transport import FakeTransport

TOKEN = "0f1e2d3c4b5a69788796a5b4c3d2e1f0"
USER = "3c9e7a51-2b4d-4f6a-8e1c-5d7b9a0f2e48"
HISTORY: dict[str, Any] = {
    "d": [[1796150000, 3861.54]],
    "w": [[1796150001, 3861.55]],
    "m": [[1796150002, 3861.56]],
    "y": [[1796150003, 3861.57]],
    "all": [[1796150004, 3861.58]],
}
HISTORY_READ = {
    "d": [(1796150000, 3861.54)],
    "w": [(1796150001, 3861.55)],
    "m": [(1796150002, 3861.56)],
    "y": [(1796150003, 3861.57)],
    "all": [(1796150004, 3861.58)],
}
ALERT: dict[str, Any] = {
    "uuid": "alert-uuid",
    "updatedAt": 1796140001,
    "createdAt": 1796140000,
    "state": "OPEN",
    "organization": {"uuid": "org-uuid", "name": "ACME"},
    "user": {"uuid": "user-uuid"},
    "assignee": None,
    "severity": "WARNING",
    "type": "KYT",
    "description": "A deposit from a mixer",
    "confidence": 82,
    "recommendation": "Freeze the wallet",
    "factors": ["mixer"],
    "sources": {"observation": {"kind": "deposit"}},
    "history": [],
    "incidentKey": "incident-1",
}
# A realistic `GET /crypto/overview` — no value is the default of its type, and what no model keeps
ORGANIZATION_BOARD: dict[str, Any] = {
    "at": 1796150000,
    "aum": {"total": 3861.54, "month": 2.5},
    "clients": {"active": 9, "new": 1},
    "performance": {"value": -4.51, "market": 14.65},
    "staking": {"revenues": 374.42, "apy": 3.1},
    "capital": HISTORY,
    "assets": [{"label": "Ethereum", "value": 62.5}, {"label": "Euro", "value": 37.5}],
    "alerts": {"count": 2, "items": [ALERT]},
    "transactions": [
        {"name": "Jane Doe", "action": "deposit", "asset": "EUR", "amount": 500, "value": 500, "date": 1796140000},
        {"name": "", "action": "claim", "asset": "ETH", "amount": 0.002, "value": None, "date": 1796130000},
    ],
    "somethingNew": True,
}
CUSTOMER_BOARD: dict[str, Any] = {
    "accounts": {"euro": 120.5, "crypto": 980.12, "staking": 12.3},
    "capital": HISTORY,
    "assets": [{"label": "Euro", "value": 100}],
}


@pytest.fixture
def transport() -> FakeTransport:
    return FakeTransport()


def _dashboard(transport: FakeTransport, *, signed_in: bool) -> DashboardResource:
    credentials: Any = SessionCredentials(None, None, False, TOKEN) if signed_in else "a-long-api-key"
    return DashboardResource(HttpClient(transport, "org-uuid", credentials, "https://api.test", 1.0, "ua"))


def test_the_organization_dashboard_is_mapped_whole(transport: FakeTransport) -> None:
    transport.will_answer(200, json.dumps(ORGANIZATION_BOARD))
    board = _dashboard(transport, signed_in=False).organization()

    assert transport.last().method == "GET"
    assert transport.last().url == "https://api.test/crypto/overview"
    assert transport.last().headers["Api-key"] == "a-long-api-key"
    assert isinstance(board, OrganizationDashboard)
    # field for field, written by hand — `somethingNew` of the body must not appear
    assert asdict(board) == {
        "at": 1796150000,
        "aum": {"total": 3861.54, "month": 2.5},
        "clients": {"active": 9, "new": 1},
        "performance": {"value": -4.51, "market": 14.65},
        "staking": {"revenues": 374.42, "apy": 3.1},
        "capital": HISTORY_READ,
        "assets": [{"label": "Ethereum", "value": 62.5}, {"label": "Euro", "value": 37.5}],
        "alerts": {
            "count": 2,
            "items": [
                {
                    "uuid": "alert-uuid",
                    "state": "OPEN",
                    "severity": "WARNING",
                    "type": "KYT",
                    "description": "A deposit from a mixer",
                    "confidence": 82.0,
                    "recommendation": "Freeze the wallet",
                    "factors": ["mixer"],
                    "sources": {"observation": {"kind": "deposit"}},
                    "history": [],
                    "incidentKey": "incident-1",
                    "createdAt": 1796140000,
                    "updatedAt": 1796140001,
                    "user": {"uuid": "user-uuid"},
                    "assignee": None,
                    "organization": {"uuid": "org-uuid", "name": "ACME"},
                }
            ],
        },
        "transactions": [
            {
                "name": "Jane Doe",
                "action": DashboardAction.DEPOSIT,
                "asset": "EUR",
                "amount": 500.0,
                "value": 500.0,
                "date": 1796140000,
            },
            {
                "name": "",
                "action": DashboardAction.CLAIM,
                "asset": "ETH",
                "amount": 0.002,
                "value": None,
                "date": 1796130000,
            },
        ],
    }
    assert isinstance(board.transactions[0].amount, float)


def test_the_organization_dashboard_of_a_person_below_an_employee_is_their_own(transport: FakeTransport) -> None:
    transport.will_answer(200, json.dumps(CUSTOMER_BOARD))
    board = _dashboard(transport, signed_in=True).organization()
    assert transport.last().headers["Authorization"] == f"Bearer {TOKEN}"
    assert isinstance(board, CustomerDashboard)
    assert board.accounts.staking == 12.3


def test_the_customer_dashboard_is_mapped_whole(transport: FakeTransport) -> None:
    transport.will_answer(200, json.dumps(CUSTOMER_BOARD))
    board = _dashboard(transport, signed_in=False).customer(USER)
    assert transport.last().method == "GET"
    assert transport.last().url == f"https://api.test/crypto/overview/{USER}"
    assert asdict(board) == {
        "accounts": {"euro": 120.5, "crypto": 980.12, "staking": 12.3},
        "capital": HISTORY_READ,
        "assets": [{"label": "Euro", "value": 100.0}],
    }
    assert isinstance(board.assets[0].value, float)

    transport.will_answer(200, json.dumps(CUSTOMER_BOARD))
    _dashboard(transport, signed_in=True).customer(Customer.from_dict({"uuid": USER}))
    assert transport.last().url == f"https://api.test/crypto/overview/{USER}"


def test_an_empty_dashboard_has_no_share(transport: FakeTransport) -> None:
    empty = {"accounts": {"euro": 0, "crypto": 0, "staking": 0}, "capital": HISTORY, "assets": []}
    transport.will_answer(200, json.dumps(empty))
    board = _dashboard(transport, signed_in=False).customer(USER)
    assert board.assets == []
    assert board.accounts.euro == 0.0


def test_an_unknown_customer_surfaces_as_the_api_says_it(transport: FakeTransport) -> None:
    transport.will_answer(404, json.dumps({"error": True, "message": "unknown_overview", "code": 404}))
    with pytest.raises(BitgenError) as error:
        _dashboard(transport, signed_in=False).customer(USER)
    assert (error.value.status, error.value.code) == (404, "unknown_overview")


def test_the_person_is_a_path_segment_and_an_empty_one_is_refused(transport: FakeTransport) -> None:
    dashboard = _dashboard(transport, signed_in=False)
    transport.will_answer(200, json.dumps(CUSTOMER_BOARD))
    dashboard.customer("a/b")
    assert transport.last().url == "https://api.test/crypto/overview/a%2Fb"
    sent = len(transport.requests)
    for bad in ("", " ", ".", ".."):
        with pytest.raises(ValueError):
            dashboard.customer(bad)
    message = "user must be a non-empty uuid, or a model with a non-empty uuid"
    with pytest.raises(ValueError, match=f"^{re.escape(message)}$"):
        dashboard.customer(Customer.from_dict({"uuid": ""}))
    with pytest.raises(TypeError):
        dashboard.customer(12)  # type: ignore[arg-type]
    assert len(transport.requests) == sent


def test_every_method_takes_a_key() -> None:
    methods = [
        name for name, _ in inspect.getmembers(DashboardResource, inspect.isfunction) if not name.startswith("_")
    ]
    assert sorted(methods) == ["customer", "organization"]
