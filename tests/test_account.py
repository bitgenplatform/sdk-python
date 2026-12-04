"""The `account` resource against the fake transport: one's own account, and the public calls around a session."""

from __future__ import annotations

import json
import re
from collections.abc import Callable
from dataclasses import asdict
from functools import partial
from typing import Any

import pytest

from bitgen import BitgenError
from bitgen._http.auth import SessionCredentials
from bitgen._http.client import HttpClient
from bitgen.models import CollaborationState, Locale, TfaMode
from bitgen.resources.account import AccountResource
from tests.fake_transport import FakeTransport

TOKEN = "2913a06af66070de5662167d532ed9c7"
PASSWORD = "secret-password"
NEW_PASSWORD = "another-password"

IDENTITY: dict[str, Any] = {
    "uuid": "identity-uuid",
    "state": "VALIDATED",
    "mode": "KYC",
    "form": {
        "european_residency": None,
        "ppe": None,
        "ppp": None,
        "source_income": None,
        "net_income": None,
        "experience": None,
        "submittedAt": None,
        "score": 0,
    },
    "data": {"steps": {}, "notifications": False, "verificationUrl": None},
    "validatedAt": None,
    "expiresAt": None,
    "renewalNotifiedAt": None,
}

FEES: dict[str, Any] = {
    "deposit": {"percent": 0.5, "fiat": 0.1},
    "transaction": {"percent": 0.9, "fiat": 0.2},
    "staking": {"percent": 1.1, "fiat": 0.3},
    "custody": {"percent": 1.3, "fiat": 0.4},
    "exit": {"percent": 1.5, "fiat": 0.25},
}

# A realistic `GET /account` body (contract § 11 quater)
ME: dict[str, Any] = {
    "uuid": "user-uuid",
    "identity": IDENTITY,
    "business": [],
    "organizations": [
        {
            "uuid": "org-uuid",
            "state": "ENABLED",
            "address": {"uuid": "address-uuid", "address": "470 Prom. des Anglais, 06200 Nice"},
            "hub": {
                "uuid": "hub-uuid",
                "updatedAt": 1777026027,
                "createdAt": 1777026027,
                "state": "ENABLED",
                "isAvailable": True,
                "name": "HUB",
                "options": {"white_label": True},
            },
            "name": "ACME",
            "registrationNumber": "834477747",
            "vat": "FR23834477747",
            "options": {"canMandate": False, "openApi": True},
            "mode": "enterprise",
            "fees": FEES,
            "owner": {"uuid": "owner-uuid", "login": "ceo@acme.fr", "firstname": "Anne", "lastname": "Hopper"},
            "collaboration": {
                "uuid": "collab-uuid",
                "state": "WAIT",
                "invitation": {
                    "state": "SENT",
                    "email": "user@example.com",
                    "firstname": "Jean",
                    "lastname": "Valjean",
                },
                "roles": ["ROLE_ADMIN"],
                "mandate": "NONE",
                "mandatedAt": 1777600000,
            },
        }
    ],
    "account": {
        "email": "user@example.com",
        "firstname": "Jean",
        "lastname": "Valjean",
        "fin": "FR-TAX-9087",
        "birthdate": 362793600,
        "phoneNumber": 612345678,
        "phoneZone": "+33",
        "address": {"uuid": "address-uuid", "address": "35 rue du Bac"},
        "referralCode": "AB12CD34EF56",
    },
    "notifications": {"login": False, "newsletter": True},
    "client": {
        "roles": ["ROLE_USER"],
        "hasTfa": False,
        "hasPhishing": False,
        "isValid": True,
        "tfa": {"secret": "CX23AO5GUQ7QRUJ67MVV", "qrc": "otpauth://totp/BITGEN:local"},
    },
    "setup": {
        "theme": "light",
        "currency": "EUR",
        "locale": "FR",
        "choosenOrganization": "BUSINESS",
        "needActivation": True,
        "notify": True,
        "onboarding": None,
    },
    "session": {
        "accessToken": TOKEN,
        "sessionStartAt": 1796154520,
        "sessionEndAt": 1796158120,
        "rememberMe": False,
        "data": [],
    },
    "somethingNew": True,
}

COLLABORATION: dict[str, Any] = {
    "uuid": "collab-uuid",
    "createdAt": 1777027045,
    "state": "ENABLED",
    "collaborator": {"uuid": "user-uuid", "state": "ENABLED", "login": "user@example.com", "bot": False},
    "manager": None,
    "organization": {
        "uuid": "org-uuid",
        "createdAt": 1777026074,
        "state": "ENABLED",
        "hub": {"uuid": "hub-uuid", "state": "ENABLED", "name": "HUB", "options": {}},
        "name": "ACME",
        "mode": "enterprise",
        "owner": None,
    },
    "invitation": None,
    "roles": ["ROLE_OWNER"],
    "mandate": "NONE",
    "mandatedAt": None,
}


@pytest.fixture
def transport() -> FakeTransport:
    return FakeTransport()


@pytest.fixture
def account(transport: FakeTransport) -> AccountResource:
    """A resource on a client that carries a session opened with a token"""
    credentials = SessionCredentials(None, None, False, TOKEN)
    return AccountResource(HttpClient(transport, "org-uuid", credentials, "https://api.test", 1.0, "ua"))


@pytest.fixture
def unscoped(transport: FakeTransport) -> AccountResource:
    """A resource on a client that carries a session opened with a token, and no scope chosen yet"""
    credentials = SessionCredentials(None, None, False, TOKEN)
    return AccountResource(HttpClient(transport, None, credentials, "https://api.test", 1.0, "ua"))


@pytest.fixture
def keyed(transport: FakeTransport) -> AccountResource:
    """A resource on a client that carries an API key"""
    return AccountResource(HttpClient(transport, "org-uuid", "a-long-api-key", "https://api.test", 1.0, "ua"))


def _body(transport: FakeTransport) -> Any:
    sent = transport.last().body
    return json.loads(sent) if sent else None


def test_get_maps_the_whole_account_with_its_organizations_and_the_waiting_link(
    account: AccountResource, transport: FakeTransport
) -> None:
    transport.will_answer(200, json.dumps(ME))
    me = account.get()

    assert transport.last().method == "GET"
    assert transport.last().url == "https://api.test/account"
    assert transport.last().headers["Authorization"] == f"Bearer {TOKEN}"
    # the invitation awaiting an answer is in the account, with the uuid the invitation methods take
    assert me.organizations[0].collaboration.state == CollaborationState.WAIT
    # the whole account, field for field — written by hand: `identity` apart (the customer tests map it), the
    # `accessToken` of the body is **not** a field of the model (the client holds it), an organization of the
    # account carries no `createdAt`, and `somethingNew` of the body must not appear
    mapped = asdict(me)
    assert mapped.pop("identity")["uuid"] == "identity-uuid"
    assert mapped == {
        "uuid": "user-uuid",
        "business": [],
        "organizations": [
            {
                "uuid": "org-uuid",
                "state": "ENABLED",
                "address": {"uuid": "address-uuid", "address": "470 Prom. des Anglais, 06200 Nice", "state": None},
                "hub": {
                    "uuid": "hub-uuid",
                    "state": "ENABLED",
                    "name": "HUB",
                    "options": {"white_label": True},
                    "createdAt": 1777026027,
                    "updatedAt": 1777026027,
                    "isAvailable": True,
                },
                "name": "ACME",
                "registrationNumber": "834477747",
                "vat": "FR23834477747",
                "options": {"canMandate": False, "openApi": True},
                "mode": "enterprise",
                "fees": {
                    "deposit": {"percent": 0.5, "fiat": 0.1},
                    "transaction": {"percent": 0.9, "fiat": 0.2},
                    "staking": {"percent": 1.1, "fiat": 0.3},
                    "custody": {"percent": 1.3, "fiat": 0.4},
                    "exit": {"percent": 1.5, "fiat": 0.25},
                },
                "owner": {"uuid": "owner-uuid", "login": "ceo@acme.fr", "firstname": "Anne", "lastname": "Hopper"},
                "collaboration": {
                    "uuid": "collab-uuid",
                    "state": "WAIT",
                    "invitation": {
                        "state": "SENT",
                        "email": "user@example.com",
                        "firstname": "Jean",
                        "lastname": "Valjean",
                    },
                    "roles": ["ROLE_ADMIN"],
                    "mandate": "NONE",
                    "mandatedAt": 1777600000,
                },
            }
        ],
        "account": {
            "email": "user@example.com",
            "firstname": "Jean",
            "lastname": "Valjean",
            "fin": "FR-TAX-9087",
            "birthdate": 362793600,
            "phoneNumber": 612345678,
            "phoneZone": "+33",
            "address": {"uuid": "address-uuid", "address": "35 rue du Bac", "state": None},
            "referralCode": "AB12CD34EF56",
        },
        "notifications": {"login": False, "newsletter": True},
        "client": {
            "roles": ["ROLE_USER"],
            "hasTfa": False,
            "hasPhishing": False,
            "isValid": True,
            "tfa": {"secret": "CX23AO5GUQ7QRUJ67MVV", "qrc": "otpauth://totp/BITGEN:local"},
        },
        "setup": {
            "theme": "light",
            "currency": "EUR",
            "locale": "FR",
            "choosenOrganization": "BUSINESS",
            "needActivation": True,
            "notify": True,
            "onboarding": None,
        },
        "session": {"sessionStartAt": 1796154520, "sessionEndAt": 1796158120, "rememberMe": False, "data": []},
    }


def test_get_keeps_nullables_and_ignores_unknown_keys(account: AccountResource, transport: FakeTransport) -> None:
    # an account whose security is on: no secret to show any more, and a session kept for a week
    body = {
        **ME,
        "organizations": [],
        "client": {**ME["client"], "hasTfa": True, "hasPhishing": True, "tfa": None},
        "session": {**ME["session"], "rememberMe": True},
    }
    transport.will_answer(200, json.dumps(body))
    me = account.get()

    assert me.organizations == []
    assert me.client.tfa is None
    assert (me.client.hasTfa, me.client.hasPhishing) == (True, True)
    assert me.session.rememberMe is True


def test_update_sends_the_settings_under_action_and_the_details_under_account(
    account: AccountResource, transport: FakeTransport
) -> None:
    transport.will_answer(200, "[]")
    account.update(
        theme="dark", locale=Locale.EN, notifications={"newsletter": False}, email="new@example.com", fin="FR123"
    )

    assert transport.last().method == "PUT"
    assert transport.last().url == "https://api.test/account"
    assert _body(transport) == {
        "action": {"theme": "dark", "locale": "EN"},
        "notifications": {"newsletter": False},
        "account": {"email": "new@example.com", "fin": "FR123"},
    }

    # nothing given, nothing sent
    transport.will_answer(200, "[]")
    account.update()
    assert _body(transport) == {}

    # a single field does not drag the others along
    transport.will_answer(200, "[]")
    account.update(locale=Locale.FR)
    assert _body(transport) == {"action": {"locale": "FR"}}


def test_update_refuses_a_locale_outside_the_list_before_any_request(
    account: AccountResource, transport: FakeTransport
) -> None:
    with pytest.raises(ValueError, match="locale must be FR or EN"):
        account.update(locale="de")
    assert transport.requests == []


def test_address_sends_the_three_forms_as_they_are(account: AccountResource, transport: FakeTransport) -> None:
    transport.will_answer(200, "[]")
    account.address(address="35 rue du Bac, 75007 Paris")
    assert transport.last().url == "https://api.test/account/address"
    assert _body(transport) == {"address": "35 rue du Bac, 75007 Paris"}

    transport.will_answer(200, "[]")
    account.address(address="2 rue Neuve", uuid="address-uuid", asDefault=True)
    assert _body(transport) == {"address": "2 rue Neuve", "uuid": "address-uuid", "asDefault": True}

    transport.will_answer(200, "[]")
    account.address(main="address-uuid")
    assert _body(transport) == {"main": "address-uuid"}


def test_password_sends_both_and_keeps_them_out_of_the_error(
    account: AccountResource, transport: FakeTransport
) -> None:
    transport.will_answer(400, json.dumps({"error": True, "message": f"bad body {NEW_PASSWORD}", "code": 400}))
    with pytest.raises(BitgenError) as raised:
        account.password(PASSWORD, NEW_PASSWORD)

    assert raised.value.status == 400
    assert raised.value.code == "bad body [redacted]"
    assert transport.last().method == "PUT"
    assert transport.last().url == "https://api.test/account/password"
    assert _body(transport) == {"oldPassword": PASSWORD, "password": NEW_PASSWORD}


def test_tfa_and_phishing(account: AccountResource, transport: FakeTransport) -> None:
    transport.will_answer(200, "[]")
    account.tfa(TfaMode.ENABLED, "123456", "CX23AO5GUQ7QRUJ67MVV")
    assert transport.last().url == "https://api.test/account/tfa"
    assert _body(transport) == {"mode": "ENABLED", "code": "123456", "secret": "CX23AO5GUQ7QRUJ67MVV"}

    transport.will_answer(200, "[]")
    account.tfa(TfaMode.DISABLED, "654321")
    assert _body(transport) == {"mode": "DISABLED", "code": "654321"}

    transport.will_answer(200, "[]")
    account.phishing("blue horse")
    assert transport.last().url == "https://api.test/account/phishing"
    assert _body(transport) == {"phishing": "blue horse"}

    with pytest.raises(ValueError, match="mode must be ENABLED or DISABLED"):
        account.tfa("on", "123456")


def test_collaborations_and_close(account: AccountResource, transport: FakeTransport) -> None:
    transport.will_answer(200, json.dumps({"count": 1, "items": [COLLABORATION]}))
    page = account.collaborations()
    assert transport.last().url == "https://api.test/account/collaborations"
    assert page.count == 1
    assert page.items[0].uuid == "collab-uuid"
    assert page.items[0].roles == ["ROLE_OWNER"]
    assert page.items[0].collaborator is not None
    assert page.items[0].collaborator.login == "user@example.com"
    assert page.items[0].manager is None
    assert page.items[0].organization.name == "ACME"

    transport.will_answer(200, json.dumps({"count": 0, "items": []}))
    account.collaborations(includeRevoked=True)
    assert transport.last().url == "https://api.test/account/collaborations?includeRevoked=true"

    transport.will_answer(200, "[]")
    account.close(rebalanceTo="other-uuid")
    assert transport.last().method == "DELETE"
    assert transport.last().url == "https://api.test/account"
    assert _body(transport) == {"rebalanceTo": "other-uuid"}


def test_the_public_calls_send_no_credentials(keyed: AccountResource, transport: FakeTransport) -> None:
    transport.will_answer(202, "[]")
    keyed.requestPasswordReset("user@example.com")
    assert transport.last().method == "POST"
    assert transport.last().url == "https://api.test/account/security/password"
    assert "Api-key" not in transport.last().headers
    assert "Authorization" not in transport.last().headers
    assert _body(transport) == {"login": "user@example.com"}

    transport.will_answer(202, "[]")
    keyed.resetPassword("reset-code", NEW_PASSWORD)
    assert transport.last().method == "PATCH"
    assert "Api-key" not in transport.last().headers

    transport.will_answer(201, json.dumps({"uuid": "user-uuid"}))
    created = keyed.register("user@example.com", NEW_PASSWORD, locale=Locale.FR)
    assert created.uuid == "user-uuid"
    assert transport.last().url == "https://api.test/account/register"
    assert "Api-key" not in transport.last().headers
    assert _body(transport) == {"login": "user@example.com", "password": NEW_PASSWORD, "locale": "FR"}

    # three calls, three requests: none of them opened a session
    assert len(transport.requests) == 3


def test_activate_answers_the_session_the_api_opened_or_none(keyed: AccountResource, transport: FakeTransport) -> None:
    opened = {
        "uuid": "user-uuid",
        "organizations": ME["organizations"],
        "session": {
            "accessToken": TOKEN,
            "sessionStartAt": 1796154520,
            "sessionEndAt": 1796158120,
            "rememberMe": False,
        },
    }
    transport.will_answer(202, json.dumps(opened))
    session = keyed.activate(uuid="user-uuid", hash="a-hash", password=NEW_PASSWORD)

    assert transport.last().method == "PATCH"
    assert transport.last().url == "https://api.test/account/register"
    assert "Api-key" not in transport.last().headers
    assert session is not None
    assert session.user == "user-uuid"
    assert session.token == TOKEN
    assert session.endAt == 1796158120
    assert session.isTfaRequired is False
    # the activation opens a session as a sign-in does: the organizations to choose from come with it
    assert [organization.uuid for organization in session.organizations or []] == ["org-uuid"]

    # an account that may not sign in is only confirmed: no session to carry
    transport.will_answer(202, json.dumps({"uuid": "user-uuid"}))
    assert keyed.activate(code="a-code") is None


def test_an_api_key_is_refused_before_any_request_on_everything_that_needs_a_session(
    keyed: AccountResource, transport: FakeTransport
) -> None:
    calls: dict[str, Callable[[], object]] = {
        "get": keyed.get,
        "update": partial(keyed.update, theme="dark"),
        "address": partial(keyed.address, main="x"),
        "password": partial(keyed.password, "a", "b"),
        "tfa": partial(keyed.tfa, TfaMode.DISABLED, "1"),
        "phishing": partial(keyed.phishing, "x"),
        "collaborations": keyed.collaborations,
        "close": keyed.close,
    }
    for name, call in calls.items():
        expected = f"client.account.{name}() needs a session: give a login and a password, or a token"
        with pytest.raises(ValueError, match=re.escape(expected)):
            call()
    assert transport.requests == []


@pytest.mark.parametrize(
    ("status", "code"),
    [(404, "unknown_user"), (403, "forbidden_permission"), (409, "email_already_used")],
)
def test_errors_surface_as_bitgen_error(
    account: AccountResource, transport: FakeTransport, status: int, code: str
) -> None:
    transport.will_answer(status, json.dumps({"error": True, "message": code, "code": status}))
    with pytest.raises(BitgenError) as raised:
        account.get()
    assert raised.value.status == status
    assert raised.value.code == code


def test_without_a_scope_get_reads_the_organizations_and_the_public_calls_go_through(
    unscoped: AccountResource, account: AccountResource, transport: FakeTransport
) -> None:
    transport.will_answer(200, json.dumps(ME))
    transport.will_answer(202, "[]")
    transport.will_answer(202, "[]")
    transport.will_answer(201, json.dumps({"uuid": "user-uuid"}))
    transport.will_answer(202, json.dumps({"uuid": "user-uuid", "session": ME["session"]}))

    assert unscoped.get().organizations[0].uuid == "org-uuid"
    unscoped.requestPasswordReset("user@example.com")
    unscoped.resetPassword("reset-code", NEW_PASSWORD)
    unscoped.register("user@example.com", NEW_PASSWORD)
    activated = unscoped.activate(uuid="user-uuid", hash="a-hash", password=NEW_PASSWORD)
    assert activated is not None and activated.token == TOKEN

    assert [f"{request.method} {request.url}" for request in transport.requests] == [
        "GET https://api.test/account",
        "POST https://api.test/account/security/password",
        "PATCH https://api.test/account/security/password",
        "POST https://api.test/account/register",
        "PATCH https://api.test/account/register",
    ]
    assert all("BITGEN-Scope" not in request.headers for request in transport.requests)

    # what needs an organization is refused before any request
    with pytest.raises(ValueError, match=r"^This call needs a scope"):
        unscoped.collaborations()
    assert len(transport.requests) == 5

    # with a scope it goes too, and carries it
    transport.will_answer(200, json.dumps(ME))
    account.get()
    assert transport.last().headers["BITGEN-Scope"] == "org-uuid"


def test_get_reads_null_organizations_as_an_empty_list(unscoped: AccountResource, transport: FakeTransport) -> None:
    transport.will_answer(200, json.dumps({**ME, "organizations": None}))
    assert unscoped.get().organizations == []
