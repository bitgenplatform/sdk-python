"""`client.core.config` / `configure` and `client.extension` against the fake transport (§§ 9 bis, 11 nonies)."""

from __future__ import annotations

import json
import re
from dataclasses import asdict
from typing import Any

import pytest

from bitgen import BitgenError
from bitgen._http.auth import SessionCredentials
from bitgen._http.client import HttpClient
from bitgen.models import Application, ApplicationEnding, ApplicationState, Extension
from bitgen.resources.core import CoreResource
from bitgen.resources.extension import ExtensionResource
from tests.fake_transport import FakeTransport

TOKEN = "0f1e2d3c4b5a69788796a5b4c3d2e1f0"
EXTENSION = "4e6f2a1c-8b3d-4f5e-9a7b-1c2d3e4f5a6b"
APPLICATION = "9b8a7c6d-5e4f-4a3b-8c2d-1e0f9a8b7c6d"
PRIVATE_KEY = "a-private-key-of-the-custodian"
API_KEY = "an-api-key-of-the-custodian"
NEEDS_A_SESSION = "needs a session: give a login and a password, or a token, in the configuration"

# A realistic `GET /applications/{organization}/core` — the secrets come masked
SETTINGS: dict[str, Any] = {
    "CUSTODY": {
        "enabled": True,
        "provider": "fireblocks",
        "config": [
            {"name": "apiKey", "data": {"type": "password", "value": "***"}},
            {
                "name": "webhook_receiver",
                "data": {"type": "webhook", "value": "https://api.bitgen.com/custody/webhooks/t"},
            },
            {"name": "service_fiat_fee", "data": {"type": "int", "value": 1.5}},
        ],
    },
    "STAKING": {"enabled": False, "provider": None, "config": []},
}

# A realistic item of the catalogue — no value is the default of its type
EXTENSION_ITEM: dict[str, Any] = {
    "uuid": EXTENSION,
    "state": "DISABLED",
    "name": "auto-trading",
    "category": "AI",
    "label": {"fr": "Trading automatique", "en": "Automated trading"},
    "description": {"fr": "Un robot", "en": "A bot"},
    "config": {
        "version": "1.0.0",
        "url": "www.bitgen.com",
        "access": "/autotrading",
        "logo": "data:image/svg+xml;base64,PHN2Zy8+",
        "banner": "data:image/png;base64,iVBORw0=",
    },
    "price": {"setup": 799, "amount": 350.5, "cycle": "monthly", "by": "user"},
    "somethingNew": True,
}

# A realistic item of `GET /applications/{organization}/apps`, with what no model keeps
APPLICATION_ITEM: dict[str, Any] = {
    "uuid": APPLICATION,
    "createdAt": 1794233124,
    "state": "SUSPENDED",
    "mode": "APP",
    "extension": {"uuid": EXTENSION, "state": "ENABLED"},
    "bot": {
        "uuid": "bot-uuid",
        "state": "ENABLED",
        "login": "bot_x@org-uuid",
        "account": {"id": 12, "uuid": "account-uuid"},
        "bot": True,
    },
    "nextPaymentAt": 1796825402,
    "ending": "CANCEL",
    "endingAt": 1796825403,
    "config": '{"webhooks":true}',
    "token": None,
}


@pytest.fixture
def transport() -> FakeTransport:
    return FakeTransport()


def _http(transport: FakeTransport, *, signed_in: bool) -> HttpClient:
    credentials: Any = SessionCredentials(None, None, False, TOKEN) if signed_in else "a-long-api-key"
    return HttpClient(transport, "org-uuid", credentials, "https://api.test", 1.0, "ua")


@pytest.fixture
def keyed(transport: FakeTransport) -> ExtensionResource:
    return ExtensionResource(_http(transport, signed_in=False))


@pytest.fixture
def signed(transport: FakeTransport) -> ExtensionResource:
    return ExtensionResource(_http(transport, signed_in=True))


def _body(transport: FakeTransport) -> Any:
    sent = transport.last().body
    return json.loads(sent) if sent else None


def test_config_reads_the_settings_of_the_scope_by_type(transport: FakeTransport) -> None:
    transport.will_answer(200, json.dumps(SETTINGS))
    settings = CoreResource(_http(transport, signed_in=False)).config()

    assert transport.last().method == "GET"
    assert transport.last().url == "https://api.test/applications/org-uuid/core"
    assert list(settings) == ["CUSTODY", "STAKING"]
    assert asdict(settings["CUSTODY"]) == {
        "enabled": True,
        "provider": "fireblocks",
        "config": [
            {"name": "apiKey", "data": {"type": "password", "value": "***"}},
            {
                "name": "webhook_receiver",
                "data": {"type": "webhook", "value": "https://api.bitgen.com/custody/webhooks/t"},
            },
            {"name": "service_fiat_fee", "data": {"type": "int", "value": 1.5}},
        ],
    }
    assert asdict(settings["STAKING"]) == {"enabled": False, "provider": None, "config": []}


def test_config_of_an_organization_that_never_configured_anything_is_empty(transport: FakeTransport) -> None:
    transport.will_answer(200, "[]")
    assert CoreResource(_http(transport, signed_in=False)).config("other-org") == {}
    assert transport.last().url == "https://api.test/applications/other-org/core"


def test_configure_sends_the_settings_as_given_and_an_object_when_empty(transport: FakeTransport) -> None:
    core = CoreResource(_http(transport, signed_in=True))
    transport.will_answer(200, "[]")
    core.configure(SETTINGS)
    assert transport.last().method == "PUT"
    assert transport.last().url == "https://api.test/applications/org-uuid/core"
    assert _body(transport) == SETTINGS

    # nothing to change: an empty JSON object, never a list
    transport.will_answer(200, "[]")
    core.configure({}, "other-org")
    assert transport.last().body == b"{}"
    assert transport.last().url == "https://api.test/applications/other-org/core"


def test_configure_keeps_the_secrets_sent_out_of_the_error(transport: FakeTransport) -> None:
    settings = {
        "CUSTODY": {
            "enabled": True,
            "provider": "fireblocks",
            "config": [
                {"name": "apiKey", "data": {"type": "password", "value": API_KEY}},
                {"name": "privateKey", "data": {"type": "password", "value": PRIVATE_KEY}},
            ],
        }
    }
    body = {"error": True, "message": f"bad config {API_KEY} {PRIVATE_KEY}", "code": 400}
    transport.will_answer(400, json.dumps(body))
    with pytest.raises(BitgenError) as caught:
        CoreResource(_http(transport, signed_in=True)).configure(settings)
    assert caught.value.code == "bad config [redacted] [redacted]"
    assert _body(transport) == settings
    transport.will_answer(400, json.dumps(body))
    fields = (
        {"name": "apiKey", "data": {"type": "password", "value": API_KEY}},
        {"name": "privateKey", "data": {"type": "password", "value": PRIVATE_KEY}},
    )  # a tuple is sent as a list: its secrets are kept out as well
    with pytest.raises(BitgenError) as caught:
        CoreResource(_http(transport, signed_in=True)).configure(
            {"CUSTODY": {"enabled": True, "provider": "fireblocks", "config": fields}}
        )
    assert caught.value.code == "bad config [redacted] [redacted]"
    transport.will_answer(400, json.dumps(body))
    by_name = {"apiKey": fields[0], "privateKey": fields[1]}  # the fields by name: the API reads that too
    with pytest.raises(BitgenError) as caught:
        CoreResource(_http(transport, signed_in=True)).configure(
            {"CUSTODY": {"enabled": True, "provider": "fireblocks", "config": by_name}}
        )
    assert caught.value.code == "bad config [redacted] [redacted]"


def test_configure_needs_a_session_and_a_mapping(transport: FakeTransport) -> None:
    with pytest.raises(ValueError, match=f"^{re.escape(f'client.core.configure() {NEEDS_A_SESSION}')}$"):
        CoreResource(_http(transport, signed_in=False)).configure(SETTINGS)
    for bad in (None, ["CUSTODY"], "CUSTODY"):
        with pytest.raises(TypeError, match=r"^settings must be a mapping, by connector type$"):
            CoreResource(_http(transport, signed_in=True)).configure(bad)  # type: ignore[arg-type]
    assert transport.requests == []


def test_the_catalogue_maps_each_extension_whole(keyed: ExtensionResource, transport: FakeTransport) -> None:
    transport.will_answer(200, json.dumps({"count": 1, "items": [EXTENSION_ITEM]}))
    page = keyed.list()

    assert transport.last().url == "https://api.test/applications/extensions"
    assert page.count == 1
    # field for field, written by hand — `somethingNew` of the body must not appear
    assert asdict(page.items[0]) == {
        "uuid": EXTENSION,
        "state": "DISABLED",
        "name": "auto-trading",
        "category": "AI",
        "label": {"fr": "Trading automatique", "en": "Automated trading"},
        "description": {"fr": "Un robot", "en": "A bot"},
        "config": {
            "version": "1.0.0",
            "url": "www.bitgen.com",
            "access": "/autotrading",
            "logo": "data:image/svg+xml;base64,PHN2Zy8+",
            "banner": "data:image/png;base64,iVBORw0=",
        },
        "price": {"setup": 799.0, "amount": 350.5, "cycle": "monthly", "by": "user"},
    }
    assert isinstance(page.items[0].price.setup, float)

    transport.will_answer(200, json.dumps(EXTENSION_ITEM))
    extension = keyed.get(EXTENSION)
    assert transport.last().url == f"https://api.test/applications/extensions/{EXTENSION}"
    transport.will_answer(200, json.dumps(EXTENSION_ITEM))
    keyed.get(extension)
    assert transport.last().url == f"https://api.test/applications/extensions/{EXTENSION}"


def test_installed_maps_the_applications_and_keeps_nothing_internal(
    keyed: ExtensionResource, transport: FakeTransport
) -> None:
    transport.will_answer(200, json.dumps({"count": 1, "items": [APPLICATION_ITEM]}))
    page = keyed.installed()

    assert transport.last().url == "https://api.test/applications/org-uuid/apps"
    assert asdict(page.items[0]) == {
        "uuid": APPLICATION,
        "createdAt": 1794233124,
        "state": ApplicationState.SUSPENDED,
        "extension": {"uuid": EXTENSION, "state": "ENABLED"},
        "bot": {"uuid": "bot-uuid", "state": "ENABLED", "login": "bot_x@org-uuid"},
        "nextPaymentAt": 1796825402,
        "ending": ApplicationEnding.CANCEL,
        "endingAt": 1796825403,
    }


def test_installed_keeps_the_nullables(keyed: ExtensionResource, transport: FakeTransport) -> None:
    item = {**APPLICATION_ITEM, "bot": None, "nextPaymentAt": None, "ending": None, "endingAt": None}
    transport.will_answer(200, json.dumps({"count": 1, "items": [item]}))
    application = keyed.installed("other-org").items[0]

    assert transport.last().url == "https://api.test/applications/other-org/apps"
    assert application.bot is None
    assert application.nextPaymentAt is None
    assert application.ending is None
    assert application.endingAt is None


def test_request_sends_the_extension_and_answers_the_application(
    signed: ExtensionResource, transport: FakeTransport
) -> None:
    transport.will_answer(201, json.dumps({"uuid": APPLICATION}))
    assert signed.request(EXTENSION).uuid == APPLICATION
    assert transport.last().method == "POST"
    assert transport.last().url == "https://api.test/applications/org-uuid/extension"
    assert _body(transport) == {"extension": EXTENSION}

    transport.will_answer(201, json.dumps({"uuid": APPLICATION}))
    signed.request(Extension.from_dict(EXTENSION_ITEM), "other-org")
    assert transport.last().url == "https://api.test/applications/other-org/extension"
    assert _body(transport) == {"extension": EXTENSION}

    # an empty extension is refused before any request, as everywhere an identifier is expected
    sent = len(transport.requests)
    with pytest.raises(ValueError, match=r"^extension must be a non-empty uuid, or a model with a non-empty uuid$"):
        signed.request("  ")
    assert len(transport.requests) == sent


def test_activate_answers_the_state_or_none_when_a_scheduled_end_was_withdrawn(
    signed: ExtensionResource, transport: FakeTransport
) -> None:
    transport.will_answer(200, json.dumps({"state": "PENDING"}))
    assert signed.activate(APPLICATION) == ApplicationState.PENDING
    assert transport.last().method == "PATCH"
    assert transport.last().url == f"https://api.test/applications/extensions/{APPLICATION}/activate"

    transport.will_answer(200, "[]")
    assert signed.activate(Application.from_dict(APPLICATION_ITEM)) is None
    assert transport.last().url == f"https://api.test/applications/extensions/{APPLICATION}/activate"


def test_suspend_and_cancel_answer_the_end_scheduled_or_none(
    signed: ExtensionResource, transport: FakeTransport
) -> None:
    transport.will_answer(200, json.dumps({"ending": "SUSPEND", "endingAt": 1796825402}))
    ending = signed.suspend(APPLICATION)
    assert ending is not None
    assert asdict(ending) == {"ending": "SUSPEND", "endingAt": 1796825402}
    assert transport.last().url == f"https://api.test/applications/extensions/{APPLICATION}/suspend"

    transport.will_answer(200, "[]")
    assert signed.cancel(APPLICATION) is None
    assert transport.last().method == "PATCH"
    assert transport.last().url == f"https://api.test/applications/extensions/{APPLICATION}/cancel"

    transport.will_answer(200, json.dumps({"ending": "CANCEL", "endingAt": 1796825403}))
    cancelled = signed.cancel(APPLICATION)
    assert cancelled is not None
    assert asdict(cancelled) == {"ending": "CANCEL", "endingAt": 1796825403}


def test_the_writes_need_a_session(keyed: ExtensionResource, transport: FakeTransport) -> None:
    for name, arg in (
        ("request", EXTENSION),
        ("activate", APPLICATION),
        ("suspend", APPLICATION),
        ("cancel", APPLICATION),
    ):
        with pytest.raises(ValueError, match=f"^{re.escape(f'client.extension.{name}() {NEEDS_A_SESSION}')}$"):
            getattr(keyed, name)(arg)
    assert transport.requests == []


def test_identifiers_are_encoded_as_path_segments(
    keyed: ExtensionResource, signed: ExtensionResource, transport: FakeTransport
) -> None:
    transport.will_answer(200, "[]")
    CoreResource(_http(transport, signed_in=False)).config("org/1")
    assert transport.last().url == "https://api.test/applications/org%2F1/core"
    transport.will_answer(200, json.dumps(EXTENSION_ITEM))
    keyed.get("ext?1")
    assert transport.last().url == "https://api.test/applications/extensions/ext%3F1"
    transport.will_answer(200, "[]")
    signed.cancel("app/1")
    assert transport.last().url == "https://api.test/applications/extensions/app%2F1/cancel"

    sent = len(transport.requests)
    for bad in ("", ".", ".."):
        with pytest.raises(ValueError):
            keyed.get(bad)
        with pytest.raises(ValueError):
            keyed.installed(bad)
        with pytest.raises(ValueError):
            signed.activate(bad)
    assert len(transport.requests) == sent
