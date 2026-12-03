"""The `search` resource against the fake transport: suggestions, detailed searches, lookups."""

from __future__ import annotations

import json
import re
from dataclasses import asdict
from typing import Any

import pytest

from bitgen import BitgenError
from bitgen._http.auth import SessionCredentials
from bitgen._http.client import HttpClient
from bitgen.models import KycIdentity, SearchMatch
from bitgen.resources.search import SearchResource
from tests.fake_transport import FakeTransport
from tests.test_collaborator import PERSON, PERSON_MAPPED
from tests.test_customer import CUSTOMER

TOKEN = "0f1e2d3c4b5a69788796a5b4c3d2e1f0"

SUGGESTIONS = {
    "customers": "/bff/search/customer",
    "collaborators": "/bff/search/collaborator",
    "accounts": "/bff/search/accounts",
    "hubs": "/bff/search/hub",
    "organizations": "/bff/search/organization",
}
DETAILED = {
    "customersDetailed": "/bff/search/customer/grid",
    "collaboratorsDetailed": "/bff/search/collaborator/grid",
    "accountsDetailed": "/bff/search/accounts/grid",
    "hubsDetailed": "/bff/search/hub/grid",
    "organizationsDetailed": "/bff/search/organization/grid",
}
# a session is needed everywhere except on the four the API answers with a key too
SESSION_ONLY = [
    "customers",
    "customersDetailed",
    "collaborators",
    "accounts",
    "accountsDetailed",
    "hubs",
    "hubsDetailed",
    "findCustomer",
    "findCollaborator",
    "findHub",
]
WITH_A_KEY = ["collaboratorsDetailed", "organizations", "organizationsDetailed", "findOrganization"]
# what the API answers beyond the fields a model keeps: internal ids, and what only the account holder uses
RAW_EXTRAS = [
    "'id'",
    "hash",
    "requestCode",
    "secret",
    "qrc",
    "sessionId",
    "throttling",
    "details",
    "referralId",
    "'code'",
]


@pytest.fixture
def transport() -> FakeTransport:
    return FakeTransport()


@pytest.fixture
def search(transport: FakeTransport) -> SearchResource:
    credentials = SessionCredentials(None, None, False, TOKEN)
    return SearchResource(HttpClient(transport, "org-uuid", credentials, "https://api.test", 1.0, "ua"))


@pytest.fixture
def keyed(transport: FakeTransport) -> SearchResource:
    return SearchResource(HttpClient(transport, "org-uuid", "a-long-api-key", "https://api.test", 1.0, "ua"))


def raw_person(uuid: str, login: str) -> dict[str, Any]:
    """A person as the detailed search of the links answers it: whole, with what no model keeps"""
    return {
        "id": 25,
        "uuid": uuid,
        "updatedAt": 1793407350,
        "createdAt": 1777026180,
        "state": "ENABLED",
        "isAvailable": True,
        "login": login,
        "account": {
            "id": 26,
            "uuid": "account-uuid",
            "state": "CREATED",
            "email": login,
            "firstname": "Ada",
            "lastname": "Lovelace",
            "fin": "FR-TAX-9087",
            "birthdate": 362793600,
            "phoneNumber": 612345678,
            "phoneZone": "+33",
            "address": {
                "id": 9,
                "uuid": "address-uuid",
                "state": "CREATED",
                "address": "7 rue Parent de Rosan, 75016 Paris",
                "details": "{}",
            },
            "referralCode": "ZZ99YY88XX77",
            "referralId": None,
            "referralInvitation": None,
        },
        "client": {
            "id": 26,
            "uuid": "client-uuid",
            "state": "ENABLED",
            "throttlingAttempt": 0,
            "throttlingAt": None,
            "roles": ["ROLE_USER"],
            "hasTfa": False,
            "hasPhishing": True,
            "isValid": True,
            "tfa": {"secret": "JBSWY3DPEHPK3PXP", "qrc": "otpauth://totp/account?secret=JBSWY3DPEHPK3PXP"},
        },
        "action": {
            "id": 26,
            "uuid": "action-uuid",
            "state": "CREATED",
            "spid": -1,
            "code": "-1",
            "hash": "0123456789abcdef0123456789abcdef",
            "requestCode": None,
            "requestAction": None,
            "requestedAt": None,
            "setup": {
                "theme": "dark",
                "currency": "EUR",
                "locale": "EN",
                "choosenOrganization": "BUSINESS",
                "needActivation": False,
                "notify": True,
                "onboarding": True,
            },
        },
        "identity": {
            "id": 27,
            "uuid": f"identity-{uuid}",
            "state": "VALIDATED",
            "mode": "KYC",
            "sessionId": "session-of-the-provider",
            "form": {"european_residency": True, "ppe": False, "ppp": False},
            "data": {"steps": {}, "notifications": True},
            "validatedAt": 1777100000,
            "expiresAt": 1808636000,
            "renewalNotifiedAt": None,
        },
        "canLogin": True,
        "bot": False,
    }


def mapped_person(uuid: str, login: str) -> dict[str, Any]:
    """The same person mapped into a `MatchedPerson`, field for field — written by hand; `identity` is apart, the
    customer tests map it"""
    return {
        "uuid": uuid,
        "createdAt": 1777026180,
        "state": "ENABLED",
        "isAvailable": True,
        "login": login,
        "account": {
            "email": login,
            "firstname": "Ada",
            "lastname": "Lovelace",
            "fin": "FR-TAX-9087",
            "birthdate": 362793600,
            "phoneNumber": 612345678,
            "phoneZone": "+33",
            "address": {"uuid": "address-uuid", "address": "7 rue Parent de Rosan, 75016 Paris", "state": "CREATED"},
            "referralCode": "ZZ99YY88XX77",
        },
        "client": {"roles": ["ROLE_USER"], "hasTfa": False, "hasPhishing": True, "isValid": True},
        "action": {
            "setup": {
                "theme": "dark",
                "currency": "EUR",
                "locale": "EN",
                "choosenOrganization": "BUSINESS",
                "needActivation": False,
                "notify": True,
                "onboarding": True,
            }
        },
        "canLogin": True,
        "bot": False,
    }


RAW_ORGANIZATION: dict[str, Any] = {
    "id": 12,
    "uuid": "org-uuid",
    "updatedAt": 1777026075,
    "createdAt": 1777026074,
    "state": "ENABLED",
    "isAvailable": True,
    "address": {
        "id": 26,
        "uuid": "org-address-uuid",
        "updatedAt": 1777026074,
        "createdAt": 1777026074,
        "state": "VALIDATED",
        "isAvailable": True,
        "address": "470 Prom. des Anglais, 06200 Nice",
        "details": '{"city":"Nice"}',
    },
    "hub": {
        "id": 14,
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
    "options": {"canMandate": True, "openApi": True},
    "mode": "premium",
    "fees": {
        "deposit": {"percent": 0.5, "fiat": 0.1},
        "transaction": {"percent": 0.9, "fiat": 0.2},
        "staking": {"percent": 1.1, "fiat": 0.3},
        "custody": {"percent": 1.3, "fiat": 0.4},
        "exit": {"percent": 1.5, "fiat": 0.25},
    },
    "owner": {"uuid": "owner-uuid", "login": "ceo@acme.fr", "firstname": "Anne", "lastname": "Hopper"},
}

MAPPED_ORGANIZATION: dict[str, Any] = {
    "uuid": "org-uuid",
    "createdAt": 1777026074,
    "state": "ENABLED",
    "address": {"uuid": "org-address-uuid", "address": "470 Prom. des Anglais, 06200 Nice", "state": "VALIDATED"},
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
    "options": {"canMandate": True, "openApi": True},
    "mode": "premium",
    "fees": {
        "deposit": {"percent": 0.5, "fiat": 0.1},
        "transaction": {"percent": 0.9, "fiat": 0.2},
        "staking": {"percent": 1.1, "fiat": 0.3},
        "custody": {"percent": 1.3, "fiat": 0.4},
        "exit": {"percent": 1.5, "fiat": 0.25},
    },
    "owner": {"uuid": "owner-uuid", "login": "ceo@acme.fr", "firstname": "Anne", "lastname": "Hopper"},
}


def _assert_no_raw_extra(model: object) -> None:
    text = repr(asdict(model))  # type: ignore[call-overload]
    for extra in RAW_EXTRAS:
        assert extra not in text, f"{extra} is kept by no model"


def test_the_suggestions_send_the_text_and_map_each_match(search: SearchResource, transport: FakeTransport) -> None:
    for name, url in SUGGESTIONS.items():
        transport.will_answer(200, json.dumps([{"id": "user-uuid", "label": "jane@acme.com", "somethingNew": 1}]))
        matches = getattr(search, name)("jane")

        assert transport.last().method == "GET", name
        assert transport.last().url == f"https://api.test{url}?search=jane", name
        assert matches == [SearchMatch(id="user-uuid", label="jane@acme.com")], name
        assert asdict(matches[0]) == {"id": "user-uuid", "label": "jane@acme.com"}


def test_the_detailed_searches_call_the_grid(search: SearchResource, transport: FakeTransport) -> None:
    for name, url in DETAILED.items():
        transport.will_answer(200, "[]")
        assert getattr(search, name)("acme") == [], name
        assert transport.last().url == f"https://api.test{url}?search=acme", name


def test_the_text_is_encoded_a_plus_of_an_email_would_reach_the_api_as_a_space(
    search: SearchResource, transport: FakeTransport
) -> None:
    transport.will_answer(200, "[]")
    search.accounts("jane+test@acme.com")
    assert transport.last().url == "https://api.test/bff/search/accounts?search=jane%2Btest%40acme.com"

    transport.will_answer(200, "[]")
    search.organizations("Acme & Co")
    assert transport.last().url == "https://api.test/bff/search/organization?search=Acme%20%26%20Co"


def test_a_short_or_empty_text_is_sent_as_is_the_api_decides(search: SearchResource, transport: FakeTransport) -> None:
    transport.will_answer(200, "[]")
    search.customers("")
    assert transport.last().url == "https://api.test/bff/search/customer?search="

    transport.will_answer(200, "[]")
    search.customers("j")
    assert transport.last().url == "https://api.test/bff/search/customer?search=j"


def test_a_text_that_is_not_a_string_is_refused_before_any_request(
    search: SearchResource, transport: FakeTransport
) -> None:
    for name in [*SUGGESTIONS, *DETAILED]:
        for bad in (None, 12, ["jane"]):
            with pytest.raises(TypeError, match=r"^query must be a string$"):
                getattr(search, name)(bad)
    assert transport.requests == []


def test_customers_detailed_maps_a_customer_without_its_alerts(
    search: SearchResource, transport: FakeTransport
) -> None:
    body = {key: value for key, value in CUSTOMER.items() if key != "alert"}
    transport.will_answer(200, json.dumps([body]))
    customers = search.customersDetailed("jean")

    assert len(customers) == 1
    assert isinstance(customers[0].identity, KycIdentity)
    mapped = asdict(customers[0])
    assert mapped.pop("identity")["uuid"] == "id-1"
    assert len(mapped.pop("business")) == 1
    # field for field, written by hand — no `alert`, and `somethingNew` of the body must not appear
    assert mapped == {
        "uuid": "c-1",
        "state": "ENABLED",
        "isAvailable": True,
        "createdAt": 1699000000,
        "login": "jean@valjean.fr",
        "canLogin": True,
        "account": {
            "email": "jean@valjean.fr",
            "firstname": "Jean",
            "lastname": "Valjean",
            "fin": None,
            "birthdate": 315532800,
            "phoneNumber": 612345678,
            "phoneZone": "+33",
            "address": {"uuid": "ad-1", "address": "1 rue de Paris", "state": "VALIDATED"},
            "referralCode": "JEAN42",
        },
        "client": {"roles": ["ROLE_USER"], "hasTfa": False, "hasPhishing": False, "isValid": True},
        "action": {
            "setup": {
                "theme": "light",
                "currency": "EUR",
                "locale": "FR",
                "choosenOrganization": "CUSTOMER",
                "needActivation": False,
                "notify": True,
                "onboarding": True,
            }
        },
        "collaborations": {
            "collaborator": [
                {
                    "uuid": "col-1",
                    "state": "ENABLED",
                    "roles": ["ROLE_USER"],
                    "organization": "ACME",
                    "organizationUuid": "org-uuid",
                    "manager": "man-1",
                }
            ],
            "manager": [],
        },
    }


def test_accounts_detailed_maps_the_people_as_the_accounts_list(
    search: SearchResource, transport: FakeTransport
) -> None:
    transport.will_answer(200, json.dumps([PERSON]))
    mapped = asdict(search.accountsDetailed("employee")[0])
    assert mapped.pop("identity")["uuid"] == "identity-uuid"
    assert mapped == PERSON_MAPPED


def test_collaborators_detailed_keeps_the_people_and_the_organization_whole_and_nothing_else(
    keyed: SearchResource, transport: FakeTransport
) -> None:
    body = {
        "uuid": "collab-uuid",
        "createdAt": 1777027045,
        "state": "ENABLED",
        "isAvailable": True,
        "collaborator": raw_person("user-uuid", "employee@acme.fr"),
        "manager": raw_person("manager-uuid", "boss@acme.fr"),
        "organization": RAW_ORGANIZATION,
        "invitation": {
            "id": 4,
            "uuid": "invitation-uuid",
            "updatedAt": 1777027001,
            "isAvailable": True,
            "code": "A1B2C3D4E5F6",
            "createdAt": 1777027000,
            "state": "SENT",
            "email": "invited@acme.fr",
            "firstname": "Ada",
            "lastname": "Byron",
            "data": '{"organizationName":"ACME"}',
        },
        "roles": ["ROLE_EMPLOYEE", "ROLE_COMPLIANCE"],
        "mandate": "MANDATED",
        "mandatedAt": 1777600000,
        "somethingNew": True,
    }
    transport.will_answer(200, json.dumps([body]))
    links = keyed.collaboratorsDetailed("acme")

    assert transport.last().url == "https://api.test/bff/search/collaborator/grid?search=acme"
    assert len(links) == 1
    _assert_no_raw_extra(links[0])
    mapped = asdict(links[0])
    for end, uuid in (("collaborator", "user-uuid"), ("manager", "manager-uuid")):
        assert mapped[end].pop("identity")["uuid"] == f"identity-{uuid}"
    assert mapped == {
        "uuid": "collab-uuid",
        "createdAt": 1777027045,
        "state": "ENABLED",
        "isAvailable": True,
        "collaborator": mapped_person("user-uuid", "employee@acme.fr"),
        "manager": mapped_person("manager-uuid", "boss@acme.fr"),
        "organization": MAPPED_ORGANIZATION,
        "invitation": {
            "createdAt": 1777027000,
            "state": "SENT",
            "email": "invited@acme.fr",
            "firstname": "Ada",
            "lastname": "Byron",
            "data": '{"organizationName":"ACME"}',
        },
        "roles": ["ROLE_EMPLOYEE", "ROLE_COMPLIANCE"],
        "mandate": "MANDATED",
        "mandatedAt": 1777600000,
    }


def test_collaborators_detailed_keeps_the_null_ends(keyed: SearchResource, transport: FakeTransport) -> None:
    body = {
        "uuid": "collab-uuid",
        "createdAt": 1777027045,
        "state": "ENABLED",
        "isAvailable": False,
        "collaborator": None,
        "manager": None,
        "organization": RAW_ORGANIZATION,
        "invitation": None,
        "roles": [],
        "mandate": "NONE",
        "mandatedAt": None,
    }
    transport.will_answer(200, json.dumps([body]))
    link = keyed.collaboratorsDetailed("acme")[0]

    assert link.collaborator is None
    assert link.manager is None
    assert link.invitation is None
    assert link.mandatedAt is None
    assert link.isAvailable is False


def test_a_robot_on_one_end_of_a_link_is_told_apart(keyed: SearchResource, transport: FakeTransport) -> None:
    body = {
        "uuid": "collab-uuid",
        "createdAt": 1777027045,
        "state": "ENABLED",
        "isAvailable": True,
        "collaborator": {**raw_person("robot-uuid", "robot@acme.fr"), "bot": True},
        "manager": None,
        "organization": RAW_ORGANIZATION,
        "invitation": None,
        "roles": ["ROLE_EMPLOYEE"],
        "mandate": "NONE",
        "mandatedAt": None,
    }
    transport.will_answer(200, json.dumps([body]))
    link = keyed.collaboratorsDetailed("robot")[0]

    assert link.collaborator is not None
    assert link.collaborator.bot is True


def test_organizations_detailed_maps_the_organization_as_it_is_read_alone(
    keyed: SearchResource, transport: FakeTransport
) -> None:
    transport.will_answer(200, json.dumps([RAW_ORGANIZATION]))
    organizations = keyed.organizationsDetailed("834477747")

    assert len(organizations) == 1
    _assert_no_raw_extra(organizations[0])
    assert asdict(organizations[0]) == MAPPED_ORGANIZATION


def test_hubs_detailed_maps_the_hub_and_an_empty_options_list(search: SearchResource, transport: FakeTransport) -> None:
    transport.will_answer(
        200,
        json.dumps(
            [
                {"uuid": "hub-uuid", "state": "ENABLED", "name": "ACME Group", "options": []},
                {"uuid": "other-hub", "state": "DISABLED", "name": "Other", "options": {"white_label": True}},
            ]
        ),
    )
    hubs = search.hubsDetailed("group")

    assert asdict(hubs[0]) == {"uuid": "hub-uuid", "state": "ENABLED", "name": "ACME Group", "options": {}}
    other = {"uuid": "other-hub", "state": "DISABLED", "name": "Other", "options": {"white_label": True}}
    assert asdict(hubs[1]) == other


def test_find_looks_up_by_uuid_when_nothing_is_said(
    search: SearchResource, keyed: SearchResource, transport: FakeTransport
) -> None:
    transport.will_answer(200, json.dumps({"id": "user-uuid", "label": "jane@acme.com"}))
    assert search.findCustomer("user-uuid") == SearchMatch(id="user-uuid", label="jane@acme.com")
    assert transport.last().url == "https://api.test/bff/loadby/customer/user-uuid/uuid"

    transport.will_answer(200, json.dumps({"id": "user-uuid", "label": "jane+acme@acme.com"}))
    search.findCollaborator("jane+acme@acme.com", "login")
    assert transport.last().url == "https://api.test/bff/loadby/collaborator/jane%2Bacme%40acme.com/login"

    transport.will_answer(200, json.dumps({"id": "hub-uuid", "label": "ACME Group"}))
    search.findHub("ACME Group", "name")
    assert transport.last().url == "https://api.test/bff/loadby/hub/ACME%20Group/name"

    transport.will_answer(200, json.dumps({"id": "org-uuid", "label": "ACME"}))
    keyed.findOrganization("FR23834477747", "vat")
    assert transport.last().url == "https://api.test/bff/loadby/organization/FR23834477747/vat"


def test_find_answers_none_when_the_api_answers_an_empty_list(keyed: SearchResource, transport: FakeTransport) -> None:
    transport.will_answer(200, "[]")
    assert keyed.findOrganization("nobody") is None


def test_find_encodes_the_value_and_lets_the_api_judge_the_index(
    keyed: SearchResource, transport: FakeTransport
) -> None:
    transport.will_answer(404, json.dumps({"error": True, "message": "not_found", "code": 404}))
    with pytest.raises(BitgenError) as caught:
        keyed.findOrganization("A/B", "name")
    assert caught.value.code == "not_found"
    assert transport.last().url == "https://api.test/bff/loadby/organization/A%2FB/name"

    transport.will_answer(400, json.dumps({"error": True, "message": "invalid_index", "code": 400}))
    with pytest.raises(BitgenError) as caught:
        keyed.findOrganization("ACME", "nickname")
    assert caught.value.code == "invalid_index"
    assert transport.last().url == "https://api.test/bff/loadby/organization/ACME/nickname"


def test_find_refuses_an_empty_or_dot_segment_before_any_request(
    keyed: SearchResource, transport: FakeTransport
) -> None:
    dots = 'must not be "." or ".."'
    for bad, message in (("", "must be a non-empty string"), (".", dots), ("..", dots)):
        with pytest.raises(ValueError, match=f"^value {re.escape(message)}$"):
            keyed.findOrganization(bad)
        with pytest.raises(ValueError, match=f"^by {re.escape(message)}$"):
            keyed.findOrganization("ACME", bad)
    with pytest.raises(TypeError, match=r"^value must be a string$"):
        keyed.findOrganization(12)  # type: ignore[arg-type]
    assert transport.requests == []


def test_the_searches_only_a_session_may_make_refuse_a_key_before_any_request(
    keyed: SearchResource, transport: FakeTransport
) -> None:
    for name in SESSION_ONLY:
        needs = "needs a session: give a login and a password, or a token, in the configuration"
        message = f"client.search.{name}() {needs}"
        with pytest.raises(ValueError, match=f"^{re.escape(message)}$"):
            getattr(keyed, name)("jane")
    assert transport.requests == []


def test_the_organization_searches_and_the_detailed_links_take_a_key(
    keyed: SearchResource, transport: FakeTransport
) -> None:
    for name in WITH_A_KEY:
        found = name == "findOrganization"
        transport.will_answer(200, json.dumps({"id": "org-uuid", "label": "ACME"}) if found else "[]")
        getattr(keyed, name)("org-uuid" if found else "acme")
        assert transport.last().headers.get("Api-key") == "a-long-api-key", name


def test_every_method_is_in_one_of_the_two_lists() -> None:
    methods = [name for name in vars(SearchResource) if not name.startswith("_")]
    assert sorted(methods) == sorted([*SESSION_ONLY, *WITH_A_KEY])
