"""The `hub` resource against the fake transport: every call with a session, a key refused before any request, the
members with their address reduced, the subscription decoded, errors and refusals."""

from __future__ import annotations

import json
from dataclasses import asdict
from typing import Any

import pytest

from bitgen import BitgenError
from bitgen._http.auth import SessionCredentials
from bitgen._http.client import HttpClient
from bitgen.models import AccountAddress, HubMember, HubOrganization, HubRole, HubState, OrganizationHubBrief
from bitgen.resources.hub import HubResource
from tests.fake_transport import FakeTransport

HUB = "7c2d9e41-5a3b-4f6c-8d1e-2b3a4c5d6e7f"
MEMBERSHIP = "1a2b3c4d-5e6f-4a7b-8c9d-0e1f2a3b4c5d"
ORGANIZATION = "9e8d7c6b-5a4f-4e3d-2c1b-0a9f8e7d6c5b"
USER = "3c9e7a51-2b4d-4f6a-8e1c-5d7b9a0f2e48"

# A hub as `GET /hub/{hub}` answers it (contract § 11 quattuordecies)
HUB_BRIEF: dict[str, Any] = {"uuid": HUB, "state": "ENABLED", "name": "ACME Group", "options": []}
# A member as the API answers it, the address with its internal fields
MEMBER: dict[str, Any] = {
    "uuid": MEMBERSHIP,
    "createdAt": 1777041410,
    "state": "ENABLED",
    "member": {
        "uuid": USER,
        "state": "ENABLED",
        "login": "marie@acme.fr",
        "account": {
            "email": "marie@acme.fr",
            "firstname": "Marie",
            "lastname": "Dupont",
            "fin": None,
            "phoneNumber": 612345678,
            "phoneZone": "+33",
            "address": {
                "id": 27,
                "uuid": "address-uuid",
                "state": "CREATED",
                "isAvailable": True,
                "address": "1 rue de Paris, 75001 Paris",
                "details": "{}",
            },
        },
        "bot": False,
    },
    "hub": HUB_BRIEF,
    "roles": ["ROLE_HUB_OWNER"],
}
HUB_ORGANIZATION: dict[str, Any] = {
    "uuid": ORGANIZATION,
    "createdAt": 1777026074,
    "state": "ENABLED",
    "name": "ACME",
    "owner": {"uuid": USER, "login": "marie@acme.fr", "firstname": "Marie", "lastname": "Dupont"},
}
SUBSCRIPTION: dict[str, Any] = {
    "label": '{"fr":"Offre growth","en":"Growth offer"}',
    "description": '{"fr":"En croissance","en":"Growing"}',
    "price": 7500,
    "setupFee": 10000,
    "cycle": "monthly",
    "features": [
        {
            "label": '{"fr":"Utilisateurs CRM","en":"CRM users"}',
            "description": '{"fr":"Nombre","en":"Number"}',
            "data": 20,
            "isHidden": False,
        },
        {
            "label": "Plain text",
            "description": {"fr": "Déjà décodé", "en": "Already decoded"},
            "data": "30+",
            "isHidden": True,
        },
        {"label": "[]", "description": "{}", "data": True, "isHidden": False},
        {
            "label": '{"fr":"Portefeuilles","en":null,"de":5}',
            "description": ["a", "b"],
            "data": '{"type":"int","value":0}',
            "isHidden": False,
        },
        {"label": "Note", "description": "Note", "data": '{"note":"no value"}', "isHidden": False},
    ],
    "enrollment": {"state": "ENABLED", "startedAt": 1776981600, "nextAt": 1787522400},
}
SESSION_MESSAGE = (
    r"^client\.hub\.{}\(\) needs a session: give a login and a password, or a token, in the configuration$"
)


@pytest.fixture
def transport() -> FakeTransport:
    return FakeTransport()


@pytest.fixture
def keyed(transport: FakeTransport) -> HubResource:
    return HubResource(HttpClient(transport, "org-uuid", "k", "https://api.test", 1.0, "ua"))


@pytest.fixture
def hubs(transport: FakeTransport) -> HubResource:
    credentials: Any = SessionCredentials(None, None, False, "session-access-token")
    return HubResource(HttpClient(transport, "org-uuid", credentials, "https://api.test", 1.0, "ua"))


def body(transport: FakeTransport) -> Any:
    return json.loads(transport.last().body or b"")


def test_the_constants_are_the_values_of_the_api() -> None:
    assert HubRole.VALUES == ("ROLE_HUB_ADMIN", "ROLE_HUB_OWNER")
    assert HubState.VALUES == ("ENABLED", "CLOSED")


def test_list_and_get_read_the_hubs(hubs: HubResource, transport: FakeTransport) -> None:
    transport.will_answer(200, json.dumps({"count": 1, "items": [HUB_BRIEF]}))
    page = hubs.list(offset=0, limit=50, includeClosed=True)
    assert transport.last().method == "GET"
    assert transport.last().url == "https://api.test/hub?offset=0&limit=50&includeClosed=true"
    assert transport.last().headers["Authorization"] == "Bearer session-access-token"
    assert page.count == 1
    assert asdict(page.items[0]) == {"uuid": HUB, "state": "ENABLED", "name": "ACME Group", "options": {}}
    transport.will_answer(200, json.dumps(HUB_BRIEF))
    hub = hubs.get(HUB)
    assert transport.last().url == f"https://api.test/hub/{HUB}"
    transport.will_answer(200, json.dumps(HUB_BRIEF))
    hubs.get(hub)
    assert transport.last().url == f"https://api.test/hub/{HUB}"


def test_update_sends_the_name_only(hubs: HubResource, transport: FakeTransport) -> None:
    transport.will_answer(200, "[]")
    hubs.update(HUB, "ACME Holding")
    assert transport.last().method == "PUT"
    assert transport.last().url == f"https://api.test/hub/{HUB}"
    assert body(transport) == {"name": "ACME Holding"}
    transport.will_answer(200, "[]")
    hubs.update(OrganizationHubBrief.from_dict(HUB_BRIEF), "n" * 254 + "😀")
    assert body(transport) == {"name": "n" * 254 + "😀"}


def test_the_members_are_read_whole_the_address_reduced(hubs: HubResource, transport: FakeTransport) -> None:
    transport.will_answer(200, json.dumps({"count": 1, "items": [MEMBER]}))
    page = hubs.members(HUB, limit=50)
    assert transport.last().url == f"https://api.test/hub/{HUB}/memberships?limit=50"
    assert asdict(page.items[0]) == {
        "uuid": MEMBERSHIP,
        "createdAt": 1777041410,
        "state": "ENABLED",
        "member": {
            "uuid": USER,
            "state": "ENABLED",
            "login": "marie@acme.fr",
            "account": {
                "email": "marie@acme.fr",
                "firstname": "Marie",
                "lastname": "Dupont",
                "fin": None,
                "phoneNumber": 612345678,
                "phoneZone": "+33",
                "address": {"uuid": "address-uuid", "address": "1 rue de Paris, 75001 Paris", "state": "CREATED"},
            },
            "bot": False,
        },
        "hub": {"uuid": HUB, "state": "ENABLED", "name": "ACME Group", "options": {}},
        "roles": ["ROLE_HUB_OWNER"],
    }
    assert isinstance(page.items[0].member.account.address, AccountAddress)
    transport.will_answer(200, json.dumps(MEMBER))
    member = hubs.member(HUB, MEMBERSHIP)
    assert transport.last().url == f"https://api.test/hub/{HUB}/memberships/{MEMBERSHIP}"
    transport.will_answer(200, json.dumps({"uuid": "x", "member": {"account": {"address": None}}}))
    assert hubs.member(HUB, member).member.account.address is None


def test_the_members_are_written_with_their_roles_sent_once(hubs: HubResource, transport: FakeTransport) -> None:
    transport.will_answer(201, json.dumps({"uuid": MEMBERSHIP}))
    assert hubs.addMember(HUB, "marie@acme.fr", [HubRole.ADMIN]).uuid == MEMBERSHIP
    assert transport.last().method == "POST"
    assert transport.last().url == f"https://api.test/hub/{HUB}/memberships"
    assert body(transport) == {"member": "marie@acme.fr", "roles": ["ROLE_HUB_ADMIN"]}
    transport.will_answer(201, json.dumps({"uuid": MEMBERSHIP}))
    hubs.addMember(HUB, USER, (HubRole.ADMIN, HubRole.OWNER, HubRole.ADMIN))
    assert body(transport) == {"member": USER, "roles": ["ROLE_HUB_ADMIN", "ROLE_HUB_OWNER"]}
    transport.will_answer(200, "[]")
    hubs.updateMember(HUB, HubMember.from_dict(MEMBER), [HubRole.OWNER])
    assert transport.last().method == "PUT"
    assert transport.last().url == f"https://api.test/hub/{HUB}/memberships/{MEMBERSHIP}"
    assert body(transport) == {"roles": ["ROLE_HUB_OWNER"]}
    transport.will_answer(200, "[]")
    hubs.removeMember(HUB, MEMBERSHIP)
    assert transport.last().method == "DELETE"
    assert transport.last().url == f"https://api.test/hub/{HUB}/memberships/{MEMBERSHIP}"


def test_the_organizations_are_listed_and_detached(hubs: HubResource, transport: FakeTransport) -> None:
    transport.will_answer(200, json.dumps({"count": 1, "items": [HUB_ORGANIZATION]}))
    page = hubs.organizations(HUB, includeClosed=False)
    assert transport.last().url == f"https://api.test/hub/{HUB}/organizations?includeClosed=false"
    assert isinstance(page.items[0], HubOrganization)
    assert asdict(page.items[0]) == HUB_ORGANIZATION
    transport.will_answer(200, "[]")
    hubs.detach(HUB, ORGANIZATION)
    assert transport.last().method == "DELETE"
    assert transport.last().url == f"https://api.test/hub/{HUB}/organizations/{ORGANIZATION}"
    transport.will_answer(200, "[]")
    hubs.detach(HUB, page.items[0])
    assert transport.last().url == f"https://api.test/hub/{HUB}/organizations/{ORGANIZATION}"
    assert not hasattr(hubs, "attach")


def test_the_subscription_is_decoded(hubs: HubResource, transport: FakeTransport) -> None:
    transport.will_answer(200, json.dumps(SUBSCRIPTION))
    subscription = hubs.subscription(HUB)
    assert transport.last().url == f"https://api.test/subscription/hub/{HUB}"
    assert asdict(subscription) == {
        "label": {"fr": "Offre growth", "en": "Growth offer"},
        "description": {"fr": "En croissance", "en": "Growing"},
        "price": 7500.0,
        "setupFee": 10000.0,
        "cycle": "monthly",
        "features": [
            {
                "label": {"fr": "Utilisateurs CRM", "en": "CRM users"},
                "description": {"fr": "Nombre", "en": "Number"},
                "data": 20,
                "isHidden": False,
            },
            {
                "label": {"fr": "Plain text", "en": "Plain text"},
                "description": {"fr": "Déjà décodé", "en": "Already decoded"},
                "data": "30+",
                "isHidden": True,
            },
            {"label": {}, "description": {}, "data": True, "isHidden": False},
            {"label": {"fr": "Portefeuilles"}, "description": {}, "data": 0, "isHidden": False},
            {
                "label": {"fr": "Note", "en": "Note"},
                "description": {"fr": "Note", "en": "Note"},
                "data": '{"note":"no value"}',
                "isHidden": False,
            },
        ],
        "enrollment": {"state": "ENABLED", "startedAt": 1776981600, "nextAt": 1787522400},
    }


@pytest.mark.parametrize(
    ("name", "call"),
    [
        ("list", lambda hubs: hubs.list()),
        ("get", lambda hubs: hubs.get(HUB)),
        ("update", lambda hubs: hubs.update(HUB, "x")),
        ("members", lambda hubs: hubs.members(HUB)),
        ("member", lambda hubs: hubs.member(HUB, MEMBERSHIP)),
        ("addMember", lambda hubs: hubs.addMember(HUB, USER, [HubRole.ADMIN])),
        ("updateMember", lambda hubs: hubs.updateMember(HUB, MEMBERSHIP, [HubRole.ADMIN])),
        ("removeMember", lambda hubs: hubs.removeMember(HUB, MEMBERSHIP)),
        ("organizations", lambda hubs: hubs.organizations(HUB)),
        ("detach", lambda hubs: hubs.detach(HUB, ORGANIZATION)),
        ("subscription", lambda hubs: hubs.subscription(HUB)),
    ],
)
def test_every_call_needs_a_session(keyed: HubResource, transport: FakeTransport, name: str, call: Any) -> None:
    with pytest.raises(ValueError, match=SESSION_MESSAGE.format(name)):
        call(keyed)
    assert transport.requests == []


@pytest.mark.parametrize(
    ("error", "message", "call"),
    [
        (ValueError, "name must be", lambda hubs: hubs.update(HUB, "")),
        (ValueError, "name must be", lambda hubs: hubs.update(HUB, "   ")),
        (ValueError, "name must be", lambda hubs: hubs.update(HUB, "n" * 256)),
        (ValueError, "name must be", lambda hubs: hubs.update(HUB, "n" * 255 + "😀")),
        (TypeError, "name must be", lambda hubs: hubs.update(HUB, 5)),
        (ValueError, "roles must be", lambda hubs: hubs.addMember(HUB, USER, [])),
        (ValueError, "roles must be", lambda hubs: hubs.addMember(HUB, USER, ["ROLE_ADMIN"])),
        (ValueError, "roles must be", lambda hubs: hubs.updateMember(HUB, MEMBERSHIP, [HubRole.ADMIN, "ROLE_OWNER"])),
        (TypeError, "roles must be", lambda hubs: hubs.addMember(HUB, USER, "ROLE_HUB_ADMIN")),
        (TypeError, "roles must be", lambda hubs: hubs.updateMember(HUB, MEMBERSHIP, None)),
        (ValueError, "user must be", lambda hubs: hubs.addMember(HUB, "", [HubRole.ADMIN])),
        (ValueError, "hub must be", lambda hubs: hubs.get("")),
        (ValueError, "hub must not be", lambda hubs: hubs.subscription("..")),
        (TypeError, "hub must be", lambda hubs: hubs.get(object())),
        (ValueError, "membership must be", lambda hubs: hubs.member(HUB, "")),
        (ValueError, "organization must be", lambda hubs: hubs.detach(HUB, " ")),
    ],
)
def test_bad_arguments_are_refused_before_any_request(
    hubs: HubResource, transport: FakeTransport, error: type[Exception], message: str, call: Any
) -> None:
    with pytest.raises(error, match=message):
        call(hubs)
    assert transport.requests == []


@pytest.mark.parametrize(
    ("status", "code", "call"),
    [
        (403, "forbidden_role", lambda hubs: hubs.get(HUB)),
        (404, "unknown_hub", lambda hubs: hubs.list()),
        (410, "hub_closed", lambda hubs: hubs.update(HUB, "x")),
        (403, "hub_owner_requires_super", lambda hubs: hubs.addMember(HUB, USER, [HubRole.OWNER])),
        (409, "membership_exists", lambda hubs: hubs.addMember(HUB, USER, [HubRole.ADMIN])),
        (426, "users_quota_exceeded", lambda hubs: hubs.addMember(HUB, USER, [HubRole.ADMIN])),
        (409, "cannot_remove_last_hub_owner", lambda hubs: hubs.removeMember(HUB, MEMBERSHIP)),
        (404, "unknown_membership", lambda hubs: hubs.member(HUB, MEMBERSHIP)),
        (404, "organization_not_in_hub", lambda hubs: hubs.detach(HUB, ORGANIZATION)),
        (404, "unknown_enrollment", lambda hubs: hubs.subscription(HUB)),
    ],
)
def test_api_errors_become_bitgen_errors(
    hubs: HubResource, transport: FakeTransport, status: int, code: str, call: Any
) -> None:
    transport.will_answer(status, json.dumps({"error": True, "message": code, "code": status}))
    with pytest.raises(BitgenError) as caught:
        call(hubs)
    assert (caught.value.status, caught.value.code) == (status, code)
