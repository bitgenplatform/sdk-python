"""The `collaborator` resource against the fake transport: the people with their links, and one link at a time."""

from __future__ import annotations

import json
import re
from dataclasses import asdict
from typing import Any

import pytest

from bitgen import BitgenError
from bitgen._http.client import HttpClient
from bitgen.models import CollaborationRole, CollaborationState
from bitgen.resources.collaborator import CollaboratorResource
from tests.fake_transport import FakeTransport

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

# A realistic item of `GET /accounts` (contract § 11 sexies)
PERSON: dict[str, Any] = {
    "uuid": "user-uuid",
    "createdAt": 1777026180,
    "state": "ENABLED",
    "isAvailable": True,
    "login": "employee@acme.fr",
    "account": {
        "email": "employee@acme.fr",
        "firstname": "Ada",
        "lastname": "Lovelace",
        "fin": "FR-TAX-9087",
        "birthdate": 362793600,
        "phoneNumber": 612345678,
        "phoneZone": "+33",
        "address": {"uuid": "address-uuid", "state": "CREATED", "address": "7 rue Parent de Rosan, 75016 Paris"},
        "referralCode": "ZZ99YY88XX77",
    },
    "client": {"roles": ["ROLE_USER"], "hasTfa": True, "hasPhishing": True, "isValid": True},
    "action": {
        "setup": {
            "theme": "light",
            "currency": "EUR",
            "locale": "FR",
            "choosenOrganization": "BUSINESS",
            "needActivation": True,
            "notify": True,
            "onboarding": None,
        }
    },
    "identity": IDENTITY,
    "canLogin": True,
    "bot": False,
    "collaborations": {
        "collaborator": [
            {
                "uuid": "collab-uuid",
                "state": "WAIT",
                "roles": ["ROLE_EMPLOYEE"],
                "organization": "ACME",
                "organizationUuid": "org-uuid",
                "manager": "manager-uuid",
            }
        ],
        "manager": [
            {
                "uuid": "collab-uuid",
                "state": "WAIT",
                "mandate": "NONE",
                "mandatedUntil": "12/05/2027",
                "account": "invited@acme.fr",
                "organizationUuid": "org-uuid",
                "roles": ["ROLE_EMPLOYEE"],
            }
        ],
    },
    "somethingNew": True,
}

COLLABORATION: dict[str, Any] = {
    "uuid": "collab-uuid",
    "createdAt": 1777027045,
    "state": "ENABLED",
    "collaborator": {"uuid": "user-uuid", "state": "ENABLED", "login": "employee@acme.fr", "bot": False},
    "manager": {"uuid": "manager-uuid", "state": "ENABLED", "login": "boss@acme.fr", "bot": False},
    "organization": {
        "uuid": "org-uuid",
        "createdAt": 1777026074,
        "state": "ENABLED",
        "hub": {"uuid": "hub-uuid", "state": "ENABLED", "name": "HUB", "options": {"canMandate": True}},
        "name": "ACME",
        "mode": "enterprise",
        "owner": {"uuid": "owner-uuid", "login": "ceo@acme.fr", "firstname": "Anne", "lastname": "Hopper"},
    },
    "invitation": {
        "createdAt": 1777027000,
        "state": "SENT",
        "email": "invited@acme.fr",
        "firstname": "Ada",
        "lastname": "Byron",
        "data": '{"organizationName":"ACME"}',
    },
    "roles": ["ROLE_EMPLOYEE"],
    "mandate": "NONE",
    "mandatedAt": 1777600000,
}


# `GET /accounts` mapped into `Person`, field for field — written by hand, never derived from the fixture:
# a mapping that drops a field, reads the wrong key or invents one fails against this. `identity` is apart
# (the customer tests map it), and `somethingNew` of the fixture must not appear.
PERSON_MAPPED: dict[str, Any] = {
    "uuid": "user-uuid",
    "createdAt": 1777026180,
    "state": "ENABLED",
    "isAvailable": True,
    "login": "employee@acme.fr",
    "account": {
        "email": "employee@acme.fr",
        "firstname": "Ada",
        "lastname": "Lovelace",
        "fin": "FR-TAX-9087",
        "birthdate": 362793600,
        "phoneNumber": 612345678,
        "phoneZone": "+33",
        "address": {"uuid": "address-uuid", "address": "7 rue Parent de Rosan, 75016 Paris", "state": "CREATED"},
        "referralCode": "ZZ99YY88XX77",
    },
    "client": {"roles": ["ROLE_USER"], "hasTfa": True, "hasPhishing": True, "isValid": True},
    "action": {
        "setup": {
            "theme": "light",
            "currency": "EUR",
            "locale": "FR",
            "choosenOrganization": "BUSINESS",
            "needActivation": True,
            "notify": True,
            "onboarding": None,
        }
    },
    "canLogin": True,
    "bot": False,
    "collaborations": {
        "collaborator": [
            {
                "uuid": "collab-uuid",
                "state": "WAIT",
                "roles": ["ROLE_EMPLOYEE"],
                "organization": "ACME",
                "organizationUuid": "org-uuid",
                "manager": "manager-uuid",
            }
        ],
        "manager": [
            {
                "uuid": "collab-uuid",
                "state": "WAIT",
                "mandate": "NONE",
                "mandatedUntil": "12/05/2027",
                "account": "invited@acme.fr",
                "organizationUuid": "org-uuid",
                "roles": ["ROLE_EMPLOYEE"],
            }
        ],
    },
}


@pytest.fixture
def transport() -> FakeTransport:
    return FakeTransport()


@pytest.fixture
def collaborator(transport: FakeTransport) -> CollaboratorResource:
    return CollaboratorResource(HttpClient(transport, "org-uuid", "k", "https://api.test", 1.0, "ua"))


def _body(transport: FakeTransport) -> Any:
    sent = transport.last().body
    return json.loads(sent) if sent else None


def test_list_answers_the_collaborators_with_their_links_waiting_ones_included(
    collaborator: CollaboratorResource, transport: FakeTransport
) -> None:
    person = {key: value for key, value in PERSON.items() if key != "isAvailable"}
    transport.will_answer(200, json.dumps({"count": 1, "items": [person]}))
    page = collaborator.list(offset=0, limit=50, includeClosed=True, strict=True, manager="manager-uuid")

    expected = "https://api.test/user?offset=0&limit=50&includeClosed=true&strict=true&manager=manager-uuid"
    assert transport.last().url == expected
    assert page.count == 1
    # the same person as `/accounts`, without `isAvailable` — and a link awaiting an answer on both ends
    mapped = asdict(page.items[0])
    assert mapped.pop("identity")["uuid"] == "identity-uuid"
    assert mapped == {key: value for key, value in PERSON_MAPPED.items() if key != "isAvailable"}
    assert page.items[0].collaborations.collaborator[0].state == CollaborationState.WAIT

    transport.will_answer(200, json.dumps({"count": 0, "items": []}))
    collaborator.list()
    assert transport.last().url == "https://api.test/user"


def test_accounts_answers_every_person_of_the_scope(
    collaborator: CollaboratorResource, transport: FakeTransport
) -> None:
    transport.will_answer(200, json.dumps({"count": 1, "items": [PERSON]}))
    page = collaborator.accounts(strict=False)

    assert transport.last().url == "https://api.test/accounts?strict=false"
    # the whole person, field for field — `identity` apart, which the customer tests map, and `somethingNew`,
    # which the model must not carry
    mapped = asdict(page.items[0])
    assert mapped.pop("identity")["uuid"] == "identity-uuid"
    assert mapped == PERSON_MAPPED


def test_a_robot_is_a_person_like_another_with_bot_set(
    collaborator: CollaboratorResource, transport: FakeTransport
) -> None:
    robot = {**PERSON, "login": "bot@acme.fr", "canLogin": False, "bot": True}
    transport.will_answer(200, json.dumps({"count": 1, "items": [robot]}))
    page = collaborator.accounts()
    assert (page.items[0].bot, page.items[0].canLogin) == (True, False)

    link = {**COLLABORATION, "collaborator": {**COLLABORATION["collaborator"], "bot": True}}
    transport.will_answer(200, json.dumps(link))
    read = collaborator.get("org-uuid", "collab-uuid")
    assert read.collaborator is not None
    assert read.collaborator.bot is True
    assert read.manager is not None
    assert read.manager.bot is False


def test_collaborations_and_get_map_the_link(collaborator: CollaboratorResource, transport: FakeTransport) -> None:
    transport.will_answer(200, json.dumps({"count": 1, "items": [COLLABORATION]}))
    page = collaborator.collaborations("org-uuid", offset=10, limit=20)
    assert transport.last().url == "https://api.test/organization/org-uuid/collaborations?offset=10&limit=20"
    assert page.items[0].uuid == "collab-uuid"

    transport.will_answer(200, json.dumps(COLLABORATION))
    link = collaborator.get("org-uuid", "collab-uuid")
    assert transport.last().url == "https://api.test/organization/org-uuid/collaborations/collab-uuid"
    # the whole link, field for field: a mapping that drops one, or reads the wrong key, fails here
    assert asdict(link) == {
        "uuid": "collab-uuid",
        "createdAt": 1777027045,
        "state": "ENABLED",
        "collaborator": {"uuid": "user-uuid", "state": "ENABLED", "login": "employee@acme.fr", "bot": False},
        "manager": {"uuid": "manager-uuid", "state": "ENABLED", "login": "boss@acme.fr", "bot": False},
        "organization": {
            "uuid": "org-uuid",
            "createdAt": 1777026074,
            "state": "ENABLED",
            "hub": {"uuid": "hub-uuid", "state": "ENABLED", "name": "HUB", "options": {"canMandate": True}},
            "name": "ACME",
            "mode": "enterprise",
            "owner": {"uuid": "owner-uuid", "login": "ceo@acme.fr", "firstname": "Anne", "lastname": "Hopper"},
        },
        "invitation": {
            "createdAt": 1777027000,
            "state": "SENT",
            "email": "invited@acme.fr",
            "firstname": "Ada",
            "lastname": "Byron",
            "data": '{"organizationName":"ACME"}',
        },
        "roles": ["ROLE_EMPLOYEE"],
        "mandate": "NONE",
        "mandatedAt": 1777600000,
    }

    # the link may be given as the model
    transport.will_answer(200, json.dumps(COLLABORATION))
    collaborator.get("org-uuid", link)
    assert transport.last().url == "https://api.test/organization/org-uuid/collaborations/collab-uuid"


def test_add_and_assign(collaborator: CollaboratorResource, transport: FakeTransport) -> None:
    transport.will_answer(201, json.dumps({"uuid": "collab-uuid"}))
    created = collaborator.add("org-uuid", "user-uuid", [CollaborationRole.EMPLOYEE])
    assert created.uuid == "collab-uuid"
    assert transport.last().method == "POST"
    assert transport.last().url == "https://api.test/organization/org-uuid/collaborations"
    assert _body(transport) == {"collaborator": "user-uuid", "roles": ["ROLE_EMPLOYEE"]}

    transport.will_answer(201, json.dumps({"uuid": "collab-uuid"}))
    collaborator.assign("org-uuid", "user-uuid", role=CollaborationRole.COMPLIANCE, manager="manager-uuid")
    assert transport.last().url == "https://api.test/organization/org-uuid/collaborations/assign"
    assert _body(transport) == {
        "collaborator": "user-uuid",
        "role": "ROLE_COMPLIANCE",
        "manager": "manager-uuid",
    }


def test_update_remove_and_remove_role(collaborator: CollaboratorResource, transport: FakeTransport) -> None:
    transport.will_answer(200, "[]")
    collaborator.update("org-uuid", "collab-uuid", roles=[CollaborationRole.ADMIN], manager="none")
    assert transport.last().method == "PUT"
    assert _body(transport) == {"roles": ["ROLE_ADMIN"], "manager": "none"}

    transport.will_answer(200, "[]")
    collaborator.remove("org-uuid", "collab-uuid", rebalanceTo="other-uuid")
    assert transport.last().method == "DELETE"
    assert _body(transport) == {"rebalanceTo": "other-uuid"}

    transport.will_answer(200, "[]")
    collaborator.remove("org-uuid", "collab-uuid")
    assert _body(transport) == {}

    transport.will_answer(200, "[]")
    collaborator.removeRole("org-uuid", "collab-uuid", CollaborationRole.EMPLOYEE)
    expected = "https://api.test/organization/org-uuid/collaborations/collab-uuid/roles/ROLE_EMPLOYEE"
    assert transport.last().url == expected


def test_arguments_are_checked_before_any_request(collaborator: CollaboratorResource, transport: FakeTransport) -> None:
    with pytest.raises(ValueError, match="role must be ROLE_USER"):
        collaborator.add("org-uuid", "user-uuid", ["ROLE_ROOT"])
    with pytest.raises(ValueError, match="role must be ROLE_USER"):
        collaborator.removeRole("org-uuid", "collab-uuid", "ROLE_ROOT")
    with pytest.raises(ValueError, match="organization must be a non-empty uuid"):
        collaborator.get("", "collab-uuid")
    with pytest.raises(ValueError, match="collaboration must be a non-empty uuid"):
        collaborator.get("org-uuid", "")
    with pytest.raises(TypeError, match="collaboration must be a uuid string"):
        collaborator.get("org-uuid", 42)  # type: ignore[arg-type]
    with pytest.raises(TypeError, match="roles must be a sequence of strings"):
        collaborator.add("org-uuid", "user-uuid", "ROLE_ADMIN")
    with pytest.raises(TypeError, match="collaborator must be a string"):
        collaborator.add("org-uuid", 42, [CollaborationRole.EMPLOYEE])  # type: ignore[arg-type]
    with pytest.raises(TypeError, match="collaborator must be a string"):
        collaborator.assign("org-uuid", 42, role=CollaborationRole.EMPLOYEE)  # type: ignore[arg-type]
    with pytest.raises(ValueError, match="role must be ROLE_USER"):
        collaborator.assign("org-uuid", "user-uuid", role="ROLE_ROOT")
    assert transport.requests == []


def test_identifiers_are_encoded_as_path_segments(collaborator: CollaboratorResource, transport: FakeTransport) -> None:
    """An identifier that would change the URL is encoded, never sent as is"""
    transport.will_answer(200, json.dumps(COLLABORATION))
    collaborator.get("org/1", "collab?x=1")
    assert transport.last().url == "https://api.test/organization/org%2F1/collaborations/collab%3Fx%3D1"

    transport.will_answer(200, "[]")
    collaborator.removeRole("org/1", "collab/2", CollaborationRole.EMPLOYEE)
    expected = "https://api.test/organization/org%2F1/collaborations/collab%2F2/roles/ROLE_EMPLOYEE"
    assert transport.last().url == expected

    # `.` and `..` would be normalized away by the URL: refused before any request
    sent = len(transport.requests)
    for bad in (".", ".."):
        with pytest.raises(ValueError, match=re.escape('must not be "." or ".."')):
            collaborator.get(bad, "collab-uuid")
        with pytest.raises(ValueError, match=re.escape('must not be "." or ".."')):
            collaborator.get("org-uuid", bad)
    assert len(transport.requests) == sent


@pytest.mark.parametrize(
    ("status", "code"),
    [
        (403, "insufficient_role"),
        (403, "editor_not_superior_to_collaborator"),
        (409, "cannot_remove_last_owner"),
        (412, "unable_to_delete_has_managed_collaborations"),
        (423, "collaboration_lock_unavailable"),
        (426, "users_quota_exceeded"),
        (431, "collaboration_path_too_long"),
    ],
)
def test_errors_surface_as_bitgen_error(
    collaborator: CollaboratorResource, transport: FakeTransport, status: int, code: str
) -> None:
    transport.will_answer(status, json.dumps({"error": True, "message": code, "code": status}))
    with pytest.raises(BitgenError) as raised:
        collaborator.list()
    assert raised.value.status == status
    assert raised.value.code == code
