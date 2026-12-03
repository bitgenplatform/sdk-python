"""The `organization` resource against the fake transport: exact bodies, mapping of the two shapes and of the
configuration, errors."""

from __future__ import annotations

import json
import re
from dataclasses import asdict
from typing import Any

import pytest

from bitgen import BitgenError
from bitgen._http.auth import SessionCredentials
from bitgen._http.client import HttpClient
from bitgen.models import CustomerNotification, OrganizationConfig, OrganizationMode
from bitgen.resources.organization import OrganizationResource
from tests.fake_transport import FakeTransport

FEES: dict[str, Any] = {
    "deposit": {"percent": 0.5, "fiat": 0.1},
    "transaction": {"percent": 0.9, "fiat": 0.2},
    "staking": {"percent": 1.1, "fiat": 0.3},
    "custody": {"percent": 1.3, "fiat": 0.4},
    "exit": {"percent": 1.5, "fiat": 0.25},
}

# A realistic `GET /organization/{organization}` body (contract § 11 quinquies)
ORGANIZATION: dict[str, Any] = {
    "uuid": "org-uuid",
    "createdAt": 1777026074,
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
    "somethingNew": True,
}

# In the list the address is the text of the address, and the hub carries no date
LISTED: dict[str, Any] = {
    "uuid": "org-uuid",
    "createdAt": 1777026074,
    "state": "ENABLED",
    "address": "470 Prom. des Anglais, 06200 Nice",
    "hub": {"uuid": "hub-uuid", "state": "ENABLED", "name": "HUB", "options": {"white_label": True}},
    "name": "ACME",
    "registrationNumber": "834477747",
    "vat": "FR23834477747",
    "options": {"canMandate": False, "openApi": True},
    "mode": "enterprise",
    "fees": FEES,
    "owner": None,
}


@pytest.fixture
def transport() -> FakeTransport:
    return FakeTransport()


@pytest.fixture
def organization(transport: FakeTransport) -> OrganizationResource:
    return OrganizationResource(HttpClient(transport, "org-uuid", "k", "https://api.test", 1.0, "ua"))


@pytest.fixture
def session(transport: FakeTransport) -> OrganizationResource:
    credentials: Any = SessionCredentials(None, None, False, "session-access-token")
    return OrganizationResource(HttpClient(transport, "org-uuid", credentials, "https://api.test", 1.0, "ua"))


def _body(transport: FakeTransport) -> Any:
    sent = transport.last().body
    return json.loads(sent) if sent else None


def test_create_is_not_offered(organization: OrganizationResource) -> None:
    assert not hasattr(organization, "create")


def test_list_maps_the_items_and_sends_the_query(organization: OrganizationResource, transport: FakeTransport) -> None:
    transport.will_answer(200, json.dumps({"count": 1, "items": [LISTED]}))
    page = organization.list(offset=0, limit=50, includeClosed=True)

    assert transport.last().url == "https://api.test/organization?offset=0&limit=50&includeClosed=true"
    assert page.count == 1
    # the whole item, field for field: the address is text here, the hub carries no date, and `owner` may be null
    assert asdict(page.items[0]) == {
        "uuid": "org-uuid",
        "createdAt": 1777026074,
        "state": "ENABLED",
        "address": "470 Prom. des Anglais, 06200 Nice",
        "hub": {"uuid": "hub-uuid", "state": "ENABLED", "name": "HUB", "options": {"white_label": True}},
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
        "owner": None,
    }

    transport.will_answer(200, json.dumps({"count": 0, "items": []}))
    organization.list()
    assert transport.last().url == "https://api.test/organization"


def test_get_takes_the_scope_by_default_and_maps_the_organization(
    organization: OrganizationResource, transport: FakeTransport
) -> None:
    transport.will_answer(200, json.dumps(ORGANIZATION))
    read = organization.get()

    assert transport.last().url == "https://api.test/organization/org-uuid"
    assert read.mode == OrganizationMode.ENTERPRISE
    # the whole organization, field for field — `somethingNew` of the body must not appear
    assert asdict(read) == {
        "uuid": "org-uuid",
        "createdAt": 1777026074,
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
    }

    # by uuid, and by model
    transport.will_answer(200, json.dumps(ORGANIZATION))
    organization.get("other-uuid")
    assert transport.last().url == "https://api.test/organization/other-uuid"
    transport.will_answer(200, json.dumps(ORGANIZATION))
    organization.get(read)
    assert transport.last().url == "https://api.test/organization/org-uuid"


def test_the_options_of_an_organization_are_read_one_by_one(
    organization: OrganizationResource, transport: FakeTransport
) -> None:
    transport.will_answer(200, json.dumps({**ORGANIZATION, "options": {"canMandate": True, "openApi": False}}))
    read = organization.get()

    assert read.options.canMandate is True
    assert read.options.openApi is False


def test_get_keeps_the_nullables(organization: OrganizationResource, transport: FakeTransport) -> None:
    transport.will_answer(200, json.dumps({**ORGANIZATION, "address": None, "hub": None, "owner": None}))
    read = organization.get()

    assert read.address is None
    assert read.hub is None
    assert read.owner is None


def test_update_and_close(organization: OrganizationResource, transport: FakeTransport) -> None:
    transport.will_answer(200, "[]")
    organization.update("org-uuid", name="ACME SAS", owner="other-uuid", options={"canMandate": True})
    assert transport.last().method == "PUT"
    assert transport.last().url == "https://api.test/organization/org-uuid"
    assert _body(transport) == {"name": "ACME SAS", "options": {"canMandate": True}, "owner": "other-uuid"}

    transport.will_answer(200, "[]")
    organization.close("org-uuid")
    assert transport.last().method == "DELETE"
    assert transport.last().url == "https://api.test/organization/org-uuid"


def test_a_bad_reference_is_refused_before_any_request(
    organization: OrganizationResource, transport: FakeTransport
) -> None:
    with pytest.raises(ValueError, match="organization must be a non-empty uuid"):
        organization.get("")
    with pytest.raises(TypeError, match="organization must be a uuid string"):
        organization.get(42)  # type: ignore[arg-type]
    assert transport.requests == []


def test_the_organization_is_encoded_as_a_path_segment(
    organization: OrganizationResource, transport: FakeTransport
) -> None:
    """An identifier that would change the URL is encoded, never sent as is"""
    transport.will_answer(200, json.dumps(ORGANIZATION))
    organization.get("org/1")
    assert transport.last().url == "https://api.test/organization/org%2F1"

    transport.will_answer(200, "[]")
    organization.update("org?x=1", name="ACME")
    assert transport.last().url == "https://api.test/organization/org%3Fx%3D1"

    transport.will_answer(200, "[]")
    organization.close("org 2")
    assert transport.last().url == "https://api.test/organization/org%202"

    # `.` and `..` would be normalized away by the URL
    sent = len(transport.requests)
    for bad in (".", ".."):
        with pytest.raises(ValueError, match=re.escape('organization must not be "." or ".."')):
            organization.get(bad)
    assert len(transport.requests) == sent


@pytest.mark.parametrize(
    ("status", "code"),
    [
        (403, "forbidden_permission"),
        (404, "unknown_organization"),
        (424, "organization_has_collaborations"),
        (426, "users_quota_exceeded"),
    ],
)
def test_errors_surface_as_bitgen_error(
    organization: OrganizationResource, transport: FakeTransport, status: int, code: str
) -> None:
    transport.will_answer(status, json.dumps({"error": True, "message": code, "code": status}))
    with pytest.raises(BitgenError) as raised:
        organization.get("org-uuid")
    assert raised.value.status == status
    assert raised.value.code == code


# A realistic `GET /config/{organization}` (contract § 11 quinquies)
CONFIG: dict[str, Any] = {
    "uuid": "config-uuid",
    "state": "CREATED",
    "data": {
        "global": {
            "domain": "app.example.com",
            "user_can_actions": True,
            "users_notifications": {
                "identity_validated": True,
                "identity_step_rejected": True,
                "identity_step_requested": True,
                "identity_renewed": True,
                "identity_expiring": True,
                "bank_credited": False,
                "custody_received": None,
                "trading_sell_credited": "yes",
            },
            "apps_access": {"bitgen_cgp": True},
        },
        "interface": {"logo": "data:image/png;base64,iVBORw0=", "color": "#1A1145", "textColor": "#FFFFFF"},
        "theme": "kept",
    },
}


def test_config_reads_the_scope_by_default_and_maps_the_known_keys(
    session: OrganizationResource, transport: FakeTransport
) -> None:
    transport.will_answer(200, json.dumps(CONFIG))
    config = session.config()
    assert transport.last().method == "GET"
    assert transport.last().url == "https://api.test/config/org-uuid"
    assert transport.last().headers["Authorization"] == "Bearer session-access-token"
    assert isinstance(config, OrganizationConfig)
    assert asdict(config) == {
        "uuid": "config-uuid",
        "state": "CREATED",
        "global_": {
            "domain": "app.example.com",
            "user_can_actions": True,
            "users_notifications": {
                "identity_validated": True,
                "identity_step_rejected": True,
                "identity_step_requested": True,
                "identity_renewed": True,
                "identity_expiring": True,
                "bank_credited": False,
                "custody_received": False,
                "trading_sell_credited": True,
            },
            "apps_access": {"bitgen_cgp": True},
        },
        "interface": {"logo": "data:image/png;base64,iVBORw0=", "color": "#1A1145", "textColor": "#FFFFFF"},
        "data": CONFIG["data"],
    }
    transport.will_answer(200, json.dumps(CONFIG))
    session.config("other-org")
    assert transport.last().url == "https://api.test/config/other-org"


def test_a_configuration_never_written_reads_as_everything_off(
    session: OrganizationResource, transport: FakeTransport
) -> None:
    fresh = {"global": {"domain": None}, "interface": {"logo": None, "color": None, "textColor": None}}
    transport.will_answer(200, json.dumps({"uuid": "config-uuid", "state": "CREATED", "data": fresh}))
    config = session.config()
    assert config.global_.domain is None
    assert config.global_.user_can_actions is False
    assert config.global_.users_notifications == {}
    assert config.global_.apps_access == {}
    assert config.interface.logo is None


SWITCHES_ON: tuple[object, ...] = (True, 1, 1.0, "1", "true", "TRUE", " yes ", "\x0bon")
SWITCHES_OFF: tuple[object, ...] = (
    False,
    0,
    2,
    "0",
    "false",
    "no",
    "off",
    "",
    "maybe",
    None,
    [],
    {},
    "\x0cyes",
    "\u00a0yes",
    "\x00yes",
)
SWITCHES = [(value, True) for value in SWITCHES_ON] + [(value, False) for value in SWITCHES_OFF]


@pytest.mark.parametrize(("value", "on"), SWITCHES)
def test_a_switch_reads_as_the_api_reads_it(
    session: OrganizationResource, transport: FakeTransport, value: object, on: bool
) -> None:
    switches = {"user_can_actions": value, "users_notifications": {CustomerNotification.BANK_CREDITED: value}}
    transport.will_answer(200, json.dumps({"uuid": "u", "state": "CREATED", "data": {"global": switches}}))
    config = session.config().global_
    assert (config.user_can_actions, config.users_notifications[CustomerNotification.BANK_CREDITED]) == (on, on), value


def test_configure_patches_the_settings_as_given(session: OrganizationResource, transport: FakeTransport) -> None:
    settings: dict[str, Any] = {
        "global": {
            "user_can_actions": False,
            "users_notifications": {
                CustomerNotification.BANK_CREDITED: True,
                CustomerNotification.CUSTODY_RECEIVED: None,
            },
        },
        "interface": {"color": "#000000", "logo": None},
    }
    transport.will_answer(200, "[]")
    session.configure(settings)
    assert transport.last().method == "PATCH"
    assert transport.last().url == "https://api.test/config/org-uuid"
    assert _body(transport) == settings
    transport.will_answer(200, "[]")
    session.configure(
        {"global": {"domain": "app.example.com", "apps_access": {"bitgen_cgp": False}}, "theme": "kept"}, "other-org"
    )
    assert transport.last().url == "https://api.test/config/other-org"
    assert _body(transport) == {
        "global": {"domain": "app.example.com", "apps_access": {"bitgen_cgp": False}},
        "theme": "kept",
    }
    # the API answers an empty object as `[]`: a configuration read is sent back as it is
    transport.will_answer(200, "[]")
    session.configure({"global": {"apps_access": [], "users_notifications": []}, "interface": []})
    assert _body(transport) == {"global": {"apps_access": [], "users_notifications": []}, "interface": []}
    transport.will_answer(200, "[]")
    session.configure([])  # type: ignore[arg-type]
    assert _body(transport) == []


@pytest.mark.parametrize("name", ["config", "configure"])
def test_the_configuration_needs_a_session(
    organization: OrganizationResource, transport: FakeTransport, name: str
) -> None:
    message = rf"^client\.organization\.{name}\(\) needs a session: give a login and a password, or a token, in the "
    message += "configuration$"
    with pytest.raises(ValueError, match=message):
        organization.config() if name == "config" else organization.configure({})
    assert transport.requests == []


@pytest.mark.parametrize(
    ("settings", "message"),
    [
        (["global"], "settings must be a mapping: {'global': …, 'interface': …}"),
        ({"global": "x"}, "settings.global must be a mapping"),
        ({"global": None}, "settings.global must be a mapping"),
        ({"interface": ["logo"]}, "settings.interface must be a mapping"),
        ({"global": {"domain": 5}}, "settings.global.domain must be a string or None"),
        ({"interface": {"logo": {}}}, "settings.interface.logo must be a string or None"),
        ({"interface": {"color": 0}}, "settings.interface.color must be a string or None"),
        ({"interface": {"textColor": False}}, "settings.interface.textColor must be a string or None"),
        ({"global": {"user_can_actions": "yes"}}, "settings.global.user_can_actions must be True, False or None"),
        ({"global": {"apps_access": True}}, "settings.global.apps_access must be a mapping"),
        ({"global": {"users_notifications": True}}, "settings.global.users_notifications must be a mapping, by email"),
        (
            {"global": {"users_notifications": [True]}},
            "settings.global.users_notifications must be a mapping, by email",
        ),
        (
            {"global": {"users_notifications": {"bank_credited": 1}}},
            "settings.global.users_notifications.bank_credited must be True, False or None",
        ),
    ],
)
def test_settings_that_would_overwrite_a_branch_are_refused_before_any_request(
    session: OrganizationResource, transport: FakeTransport, settings: Any, message: str
) -> None:
    with pytest.raises(TypeError) as raised:
        session.configure(settings)
    assert str(raised.value) == message
    assert transport.requests == []


@pytest.mark.parametrize(
    ("status", "code"),
    [
        (403, "config_not_addressable_by_api"),
        (403, "forbidden_permission"),
        (403, "identity_not_verified"),
        (404, "unknown_organization"),
        (410, "organization_closed"),
    ],
)
def test_the_configuration_errors_become_bitgen_errors(
    session: OrganizationResource, transport: FakeTransport, status: int, code: str
) -> None:
    for call in (session.config, lambda: session.configure({"interface": {"color": "#000000"}})):
        transport.will_answer(status, json.dumps({"error": True, "message": code, "code": status}))
        with pytest.raises(BitgenError) as raised:
            call()
        assert (raised.value.status, raised.value.code) == (status, code)
