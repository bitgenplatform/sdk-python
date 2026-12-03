"""The `apikeys` resource against the fake transport: exact queries, mapping of the answers, errors, refusals."""

from __future__ import annotations

import json
from collections import UserList
from typing import Any

import pytest

from bitgen import BitgenError
from bitgen._http.auth import SessionCredentials
from bitgen._http.client import HttpClient
from bitgen.models import Apikey, ApikeyDuration, ApikeyState, CreatedApikey
from bitgen.resources.apikeys import ApikeysResource
from tests.fake_transport import FakeTransport

KEY = "7081a2b3-c4d5-4e6f-9081-a2b3c4d5e6f7"
UNKNOWN = "00000000-0000-4000-8000-000000000000"
SECRET = "a3f1" * 16
TOKEN = "session-access-token"

# A realistic `GET /organization/{organization}/apikeys/{apikey}` body (contract § 11)
APIKEY: dict[str, Any] = {
    "uuid": KEY,
    "state": "ENABLED",
    "name": "backend",
    "permissions": ["customer.read", "bank.read", "custody.write"],
    "expireAt": 1735689600,
    "createdAt": 1700000000,
    "organization": {
        "uuid": "org-uuid",
        "state": "ENABLED",
        "name": "ACME",
        "hub": {"uuid": "hub-1", "state": "ENABLED", "name": "HUB", "options": {"white_label": True}},
        "owner": {"uuid": "owner-1", "login": "ceo@acme.fr", "firstname": "Anne", "lastname": None},
    },
    "somethingNew": True,
}


@pytest.fixture
def transport() -> FakeTransport:
    return FakeTransport()


@pytest.fixture
def apikeys(transport: FakeTransport) -> ApikeysResource:
    return ApikeysResource(HttpClient(transport, "org-uuid", "k", "https://api.test", 1.0, "ua"))


def test_list_sends_the_exact_query_and_maps_keys(apikeys: ApikeysResource, transport: FakeTransport) -> None:
    transport.will_answer(200, json.dumps({"count": 1, "items": [APIKEY]}))
    page = apikeys.list(includeRevoked=True, offset=0, limit=50)
    assert (transport.last().method, transport.last().url) == (
        "GET",
        "https://api.test/organization/org-uuid/apikeys?includeRevoked=true&offset=0&limit=50",
    )
    assert page.count == 1
    assert page.items[0].uuid == KEY
    transport.will_answer(200, json.dumps({"count": 1, "items": [APIKEY]}))
    apikeys.list()
    assert transport.last().url == "https://api.test/organization/org-uuid/apikeys"
    transport.will_answer(200, json.dumps({"count": 1, "items": [APIKEY]}))
    apikeys.list(includeRevoked=False)
    assert transport.last().url == "https://api.test/organization/org-uuid/apikeys?includeRevoked=false"


def test_get_maps_the_key(apikeys: ApikeysResource, transport: FakeTransport) -> None:
    transport.will_answer(200, json.dumps(APIKEY))
    key = apikeys.get(KEY)
    assert transport.last().url == f"https://api.test/organization/org-uuid/apikeys/{KEY}"
    assert isinstance(key, Apikey)
    assert (key.uuid, key.state, key.name) == (KEY, ApikeyState.ENABLED, "backend")
    assert key.permissions == ["customer.read", "bank.read", "custody.write"]
    assert (key.expireAt, key.createdAt) == (1735689600, 1700000000)
    assert (key.organization.uuid, key.organization.state, key.organization.name) == ("org-uuid", "ENABLED", "ACME")
    assert key.organization.hub is not None
    assert (key.organization.hub.uuid, key.organization.hub.state, key.organization.hub.name) == (
        "hub-1",
        "ENABLED",
        "HUB",
    )
    assert key.organization.hub.options == {"white_label": True}
    assert key.organization.owner is not None
    assert (key.organization.owner.uuid, key.organization.owner.login) == ("owner-1", "ceo@acme.fr")
    assert key.organization.owner.firstname == "Anne"
    assert key.organization.owner.lastname is None
    # a revoked key of an organization without hub nor owner; the scope is encoded in the path
    other = ApikeysResource(HttpClient(transport, "org/1", "k", "https://api.test", 1.0, "ua"))
    revoked_body = {
        "uuid": "5d2e8c41-7b90-4f3a-a6c8-1e9b0d47f235",
        "state": "REVOKED",
        "name": "old",
        "permissions": [],
        "expireAt": 1700000000,
        "createdAt": 1690000000,
        "organization": {"uuid": "org/1", "state": "ENABLED", "name": "ACME", "hub": None, "owner": None},
    }
    transport.will_answer(200, json.dumps(revoked_body))
    revoked = other.get("5d2e8c41-7b90-4f3a-a6c8-1e9b0d47f235")
    assert transport.last().url == "https://api.test/organization/org%2F1/apikeys/5d2e8c41-7b90-4f3a-a6c8-1e9b0d47f235"
    assert revoked.state == ApikeyState.REVOKED
    assert revoked.permissions == []
    assert revoked.organization.hub is None
    assert revoked.organization.owner is None


def test_logs_map_the_calls(apikeys: ApikeysResource, transport: FakeTransport) -> None:
    items = [
        {"date": 1700000000, "path": "GET /custody/c-1", "payload": '{"user":"c-1"}', "status": 200, "error": None},
        {
            "date": 1700000060,
            "path": "PUT /bank/c-1",
            "payload": '{"amount":"50.00","iban":"****"}',
            "status": 416,
            "error": '{"error":true,"message":"requested_amount_error","code":416}',
        },
    ]
    transport.will_answer(200, json.dumps({"count": 2, "items": items}))
    page = apikeys.logs(KEY, offset=0, limit=50)
    assert transport.last().url == f"https://api.test/organization/org-uuid/apikeys/{KEY}/logs?offset=0&limit=50"
    assert page.count == 2
    first = page.items[0]
    assert (first.date, first.path, first.payload, first.status, first.error) == (
        1700000000,
        "GET /custody/c-1",
        '{"user":"c-1"}',
        200,
        None,
    )
    assert page.items[1].status == 416
    assert page.items[1].error == '{"error":true,"message":"requested_amount_error","code":416}'
    transport.will_answer(200, json.dumps({"count": 0, "items": []}))
    apikeys.logs(KEY)
    assert transport.last().url == f"https://api.test/organization/org-uuid/apikeys/{KEY}/logs"


@pytest.mark.parametrize(
    ("status", "code", "call"),
    [
        (404, "unknown_apikey", lambda apikeys: apikeys.get(UNKNOWN)),
        (422, "invalid_include_revoked", lambda apikeys: apikeys.list(includeRevoked=True)),
        (403, "forbidden_permission", lambda apikeys: apikeys.logs(KEY)),
    ],
)
def test_api_errors_become_bitgen_errors(
    apikeys: ApikeysResource, transport: FakeTransport, status: int, code: str, call: Any
) -> None:
    transport.will_answer(status, json.dumps({"error": True, "message": code, "code": status}))
    with pytest.raises(BitgenError) as caught:
        call(apikeys)
    assert (caught.value.status, caught.value.code) == (status, code)


def test_invalid_arguments_are_refused_before_any_request(apikeys: ApikeysResource, transport: FakeTransport) -> None:
    with pytest.raises(ValueError):
        apikeys.get("")
    with pytest.raises(ValueError):
        apikeys.logs("..")
    with pytest.raises(TypeError, match=r"^includeRevoked must be a boolean$"):
        apikeys.list(includeRevoked=1)  # type: ignore[arg-type]
    with pytest.raises(TypeError, match=r"^limit must be an integer$"):
        apikeys.logs(KEY, limit=True)  # a bool is an int for the type checker, not for the SDK
    assert transport.requests == []


def test_the_key_model_is_accepted(apikeys: ApikeysResource, transport: FakeTransport) -> None:
    transport.will_answer(200, json.dumps(APIKEY))
    key = apikeys.get(KEY)
    transport.will_answer(200, json.dumps(APIKEY))
    apikeys.get(key)
    assert transport.last().url == f"https://api.test/organization/org-uuid/apikeys/{KEY}"
    transport.will_answer(200, json.dumps({"count": 0, "items": []}))
    apikeys.logs(key, limit=10)
    assert transport.last().url == f"https://api.test/organization/org-uuid/apikeys/{KEY}/logs?limit=10"
    sent = len(transport.requests)
    with pytest.raises(TypeError, match=r"^apikey must be a uuid string, or a Apikey model$"):
        apikeys.get(key.organization)  # type: ignore[arg-type]
    assert len(transport.requests) == sent


@pytest.fixture
def session(transport: FakeTransport) -> ApikeysResource:
    credentials: Any = SessionCredentials(None, None, False, TOKEN)
    return ApikeysResource(HttpClient(transport, "org-uuid", credentials, "https://api.test", 1.0, "ua"))


def test_create_posts_name_permissions_and_duration_and_answers_the_secret_once(
    session: ApikeysResource, transport: FakeTransport
) -> None:
    transport.will_answer(201, json.dumps({"apiKey": SECRET, "name": "backend"}))
    created = session.create("backend", ["asset.read", "customer.write"], ApikeyDuration.THREE_MONTHS)
    assert (transport.last().method, transport.last().url) == ("POST", "https://api.test/organization/org-uuid/apikeys")
    assert transport.last().headers["Authorization"] == f"Bearer {TOKEN}"
    assert json.loads(transport.last().body or b"") == {
        "name": "backend",
        "permissions": ["asset.read", "customer.write"],
        "duration": "3month",
    }
    assert created == CreatedApikey(apiKey=SECRET, name="backend")
    assert (created.apiKey, created.name) == (SECRET, "backend")
    transport.will_answer(201, json.dumps({"apiKey": SECRET, "name": "n"}))
    session.create("n" * 254 + "😀", ("asset.read",), ApikeyDuration.ONE_YEAR)  # a tuple is sent as a list
    assert json.loads(transport.last().body or b"") == {
        "name": "n" * 254 + "😀",
        "permissions": ["asset.read"],
        "duration": "1year",
    }
    transport.will_answer(201, json.dumps({"apiKey": SECRET, "name": "x"}))
    session.create("x", ["asset.read"], ApikeyDuration.ONE_MONTH)
    assert json.loads(transport.last().body or b"")["duration"] == "1month"
    transport.will_answer(201, json.dumps({"apiKey": SECRET, "name": "x"}))
    session.create("x", UserList(["asset.read"]), ApikeyDuration.ONE_MONTH)  # any sequence is sent as a list
    assert json.loads(transport.last().body or b"")["permissions"] == ["asset.read"]


def test_the_repr_of_a_created_key_never_shows_its_secret() -> None:
    created = CreatedApikey.from_dict({"apiKey": SECRET, "name": "backend"})
    assert repr(created) == "CreatedApikey(apiKey='[redacted]', name='backend')"
    assert str(created) == repr(created)
    assert SECRET not in f"{created} {[created]}"


def test_create_needs_a_session(apikeys: ApikeysResource, transport: FakeTransport) -> None:
    message = (
        r"^client\.apikeys\.create\(\) needs a session: give a login and a password, or a token, in the configuration$"
    )
    with pytest.raises(ValueError, match=message):
        apikeys.create("backend", ["asset.read"], ApikeyDuration.ONE_MONTH)
    assert transport.requests == []


NAME = r"^name must be a non-empty string of at most 255 characters$"
PERMISSIONS = r"^permissions must be a non-empty list of non-empty strings$"


@pytest.mark.parametrize(
    ("error", "message", "name", "permissions", "duration"),
    [
        (ValueError, NAME, "", ["asset.read"], "1month"),
        (ValueError, NAME, "   ", ["asset.read"], "1month"),
        (ValueError, NAME, "n" * 256, ["asset.read"], "1month"),
        (ValueError, NAME, "n" * 255 + "😀", ["asset.read"], "1month"),
        (TypeError, NAME, 5, ["asset.read"], "1month"),
        (TypeError, NAME, None, ["asset.read"], "1month"),
        (TypeError, NAME, ["backend"], ["asset.read"], "1month"),
        (ValueError, PERMISSIONS, "backend", [], "1month"),
        (ValueError, PERMISSIONS, "backend", ["asset.read", ""], "1month"),
        (ValueError, PERMISSIONS, "backend", ["  "], "1month"),
        (TypeError, PERMISSIONS, "backend", [["asset.read"]], "1month"),
        (TypeError, PERMISSIONS, "backend", [5], "1month"),
        (TypeError, PERMISSIONS, "backend", "asset.read", "1month"),
        (TypeError, PERMISSIONS, "backend", None, "1month"),
        (TypeError, PERMISSIONS, "backend", {"asset.read"}, "1month"),
        (TypeError, PERMISSIONS, "backend", {0: "asset.read"}, "1month"),
        (ValueError, r"^duration must be 1month, 3month or 1year$", "backend", ["asset.read"], "2month"),
        (ValueError, r"^duration must be 1month, 3month or 1year$", "backend", ["asset.read"], "ONE_MONTH"),
        (ValueError, r"^duration must be 1month, 3month or 1year$", "backend", ["asset.read"], ""),
        (TypeError, r"^duration must be a string, one of 1month, 3month or 1year$", "backend", ["asset.read"], 1),
    ],
)
def test_create_refuses_bad_arguments_before_any_request(
    session: ApikeysResource,
    transport: FakeTransport,
    error: type[Exception],
    message: str,
    name: Any,
    permissions: Any,
    duration: Any,
) -> None:
    with pytest.raises(error, match=message):
        session.create(name, permissions, duration)
    assert transport.requests == []


@pytest.mark.parametrize(
    ("status", "code"),
    [
        (400, "wildcard_permission_forbidden"),
        (400, "unknown_permission_nope.read"),
        (403, "cannot_delegate_permission"),
        (412, "api_disabled"),
    ],
)
def test_create_errors_become_bitgen_errors(
    session: ApikeysResource, transport: FakeTransport, status: int, code: str
) -> None:
    transport.will_answer(status, json.dumps({"error": True, "message": code, "code": status}))
    with pytest.raises(BitgenError) as caught:
        session.create("backend", ["asset.read"], ApikeyDuration.ONE_MONTH)
    assert (caught.value.status, caught.value.code) == (status, code)


def test_revoke_deletes_the_key_with_a_key_or_a_session(
    apikeys: ApikeysResource, session: ApikeysResource, transport: FakeTransport
) -> None:
    transport.will_answer(200, "[]")
    apikeys.revoke(KEY)
    assert (transport.last().method, transport.last().url) == (
        "DELETE",
        f"https://api.test/organization/org-uuid/apikeys/{KEY}",
    )
    assert transport.last().headers["Api-key"] == "k"
    assert transport.last().body is None
    transport.will_answer(200, json.dumps(APIKEY))
    key = apikeys.get(KEY)
    transport.will_answer(200, "[]")
    session.revoke(key)
    assert (transport.last().method, transport.last().url) == (
        "DELETE",
        f"https://api.test/organization/org-uuid/apikeys/{KEY}",
    )
    assert transport.last().headers["Authorization"] == f"Bearer {TOKEN}"
    transport.will_answer(404, json.dumps({"error": True, "message": "unknown_apikey", "code": 404}))
    with pytest.raises(BitgenError) as caught:
        apikeys.revoke(UNKNOWN)
    assert (caught.value.status, caught.value.code) == (404, "unknown_apikey")


@pytest.mark.parametrize(
    "apikey",
    [
        SECRET,
        "nope",
        f"{KEY} ",
        f"x{KEY}",
        f"{KEY}\n",
        KEY.replace("-", ""),
        "$2y$10$abcdefghijklm",
        "..",
        f"{KEY[:-1]}é",
    ],
)
def test_a_key_is_named_by_its_uuid_only_never_by_its_secret(
    apikeys: ApikeysResource, transport: FakeTransport, apikey: str
) -> None:
    for call in (apikeys.get, apikeys.logs, apikeys.revoke):
        with pytest.raises(ValueError, match=r"^apikey must be the uuid of the key, never its secret$") as caught:
            call(apikey)
        assert SECRET not in str(caught.value)
    with pytest.raises(ValueError, match=r"^apikey must be a non-empty uuid, or a model with a non-empty uuid$"):
        apikeys.revoke(" ")
    assert transport.requests == []


def test_a_uuid_in_capitals_is_a_uuid(apikeys: ApikeysResource, transport: FakeTransport) -> None:
    transport.will_answer(200, json.dumps(APIKEY))
    apikeys.get(KEY.upper())
    assert transport.last().url == f"https://api.test/organization/org-uuid/apikeys/{KEY.upper()}"
