"""The `alert` resource against the fake transport: the filtered list, the inspection and the actions of the
compliance with a session only, errors and refusals."""

from __future__ import annotations

import json
from dataclasses import asdict
from typing import Any

import pytest

from bitgen import BitgenError
from bitgen._http.auth import SessionCredentials
from bitgen._http.client import HttpClient
from bitgen.models import Alert, AlertSeverity, AlertState, AlertType, Created
from bitgen.resources.alert import AlertResource
from tests.fake_transport import FakeTransport

UUID = "6c1e8a2b-4d3f-4e5a-9b7c-0d1e2f3a4b5c"
USER = "3c9e7a51-2b4d-4f6a-8e1c-5d7b9a0f2e48"
TOKEN = "session-access-token"

# A realistic `GET /alert` item (contract § 11 terdecies), keys in the order the API sends them
ALERT: dict[str, Any] = {
    "uuid": UUID,
    "updatedAt": 1795569900,
    "createdAt": 1795569874,
    "state": "OPEN",
    "organization": {"uuid": "org-uuid", "state": "ENABLED", "hub": None, "name": "ACME"},
    "user": {"uuid": USER, "account": {"email": "jane@example.com", "firstname": "Jane"}, "bot": False},
    "assignee": None,
    "severity": "WARNING",
    "type": "SUSPICIOUS_ACTIVITY",
    "description": "Two withdrawals in a minute",
    "confidence": 72,
    "recommendation": "Ask the customer",
    "factors": ["velocity"],
    "sources": {"observation": {"source": "custody"}},
    "history": [{"action": "escalate", "by": "officer-1", "at": 1795569880}],
    "incidentKey": "incident-1",
    "risk_profile": {"level": "medium"},
    "somethingNew": True,
}
INSPECTED_USER: dict[str, Any] = {
    "uuid": USER,
    "bot": False,
    "identity_state": "VALIDATED",
    "age": 120,
    "risk_profile": None,
}
CONTEXT: dict[str, Any] = {"events_count": 67, "related_alerts_count": 18, "last_event_at": "2026-11-25T01:24:25+00:00"}


@pytest.fixture
def transport() -> FakeTransport:
    return FakeTransport()


@pytest.fixture
def alerts(transport: FakeTransport) -> AlertResource:
    return AlertResource(HttpClient(transport, "org-uuid", "k", "https://api.test", 1.0, "ua"))


@pytest.fixture
def session(transport: FakeTransport) -> AlertResource:
    credentials: Any = SessionCredentials(None, None, False, TOKEN)
    return AlertResource(HttpClient(transport, "org-uuid", credentials, "https://api.test", 1.0, "ua"))


def body(transport: FakeTransport) -> Any:
    return json.loads(transport.last().body or b"")


def test_list_sends_the_filters_and_maps_the_alerts_whole(
    alerts: AlertResource, session: AlertResource, transport: FakeTransport
) -> None:
    transport.will_answer(200, json.dumps({"count": 31, "items": [ALERT]}))
    page = alerts.list(
        status=AlertState.OPEN,
        severity=AlertSeverity.WARNING,
        type=AlertType.SUSPICIOUS_ACTIVITY,
        user=USER,
        offset=0,
        limit=50,
    )
    assert (transport.last().method, transport.last().url) == (
        "GET",
        f"https://api.test/alert?status=OPEN&severity=WARNING&type=SUSPICIOUS_ACTIVITY&user={USER}&offset=0&limit=50",
    )
    assert page.count == 31
    assert isinstance(page.items[0], Alert)
    assert asdict(page.items[0]) == {
        "uuid": UUID,
        "state": "OPEN",
        "severity": "WARNING",
        "type": "SUSPICIOUS_ACTIVITY",
        "description": "Two withdrawals in a minute",
        "confidence": 72.0,
        "recommendation": "Ask the customer",
        "factors": ["velocity"],
        "sources": {"observation": {"source": "custody"}},
        "history": [{"action": "escalate", "by": "officer-1", "at": 1795569880}],
        "incidentKey": "incident-1",
        "createdAt": 1795569874,
        "updatedAt": 1795569900,
        "user": {"uuid": USER, "account": {"email": "jane@example.com", "firstname": "Jane"}, "bot": False},
        "assignee": None,
        "organization": {"uuid": "org-uuid", "state": "ENABLED", "hub": None, "name": "ACME"},
        "risk_profile": {"level": "medium"},
    }
    transport.will_answer(200, json.dumps({"count": 0, "items": []}))
    session.list(user=Created(uuid=USER))
    assert transport.last().url == f"https://api.test/alert?user={USER}"
    assert transport.last().headers["Authorization"] == f"Bearer {TOKEN}"
    transport.will_answer(200, json.dumps({"count": 0, "items": []}))
    alerts.list()
    assert transport.last().url == "https://api.test/alert"


def test_the_constants_are_the_values_of_the_api() -> None:
    assert AlertState.VALUES == ("OPEN", "RESOLVED", "DISMISSED", "DECLARATED", "CONFIRMED")
    assert AlertSeverity.VALUES == ("SUCCESS", "WARNING", "CRITICAL")
    assert AlertType.VALUES == ("KYT", "KYC_EXPIRE", "SUSPICIOUS_ACTIVITY", "AML", "SANCTIONS")


def test_inspect_maps_the_alert_the_customer_and_the_context(
    alerts: AlertResource, session: AlertResource, transport: FakeTransport
) -> None:
    alert = {key: value for key, value in ALERT.items() if key != "risk_profile"}
    transport.will_answer(200, json.dumps({"alert": alert, "user": INSPECTED_USER, "context": CONTEXT}))
    inspection = session.inspect(UUID)
    assert (transport.last().method, transport.last().url) == ("GET", f"https://api.test/alert/{UUID}/inspect")
    assert (inspection.alert.uuid, inspection.alert.description) == (UUID, "Two withdrawals in a minute")
    assert inspection.user == INSPECTED_USER
    assert asdict(inspection.context) == CONTEXT
    transport.will_answer(200, json.dumps({"count": 1, "items": [ALERT]}))
    listed = alerts.list().items[0]
    transport.will_answer(
        200,
        json.dumps({"alert": alert, "user": INSPECTED_USER, "context": {**CONTEXT, "last_event_at": None}}),
    )
    assert session.inspect(listed).context.last_event_at is None
    assert transport.last().url == f"https://api.test/alert/{UUID}/inspect"


@pytest.mark.parametrize("action", ["proceed", "ignore", "escalate", "request", "report"])
def test_the_five_actions_patch_the_alert_with_the_action_and_the_reason_when_given(
    session: AlertResource, transport: FakeTransport, action: str
) -> None:
    call = getattr(session, action)
    transport.will_answer(200, "[]")
    assert call(UUID) is None
    assert (transport.last().method, transport.last().url) == ("PATCH", f"https://api.test/alert/{UUID}")
    assert body(transport) == {"action": action}
    assert transport.last().headers["Authorization"] == f"Bearer {TOKEN}"
    transport.will_answer(200, "[]")
    call(UUID, "Checked with the customer")
    assert body(transport) == {"action": action, "reason": "Checked with the customer"}
    transport.will_answer(200, "[]")
    call(UUID, "")
    assert body(transport) == {"action": action, "reason": ""}


def test_confirm_declaration_patches_the_reference(session: AlertResource, transport: FakeTransport) -> None:
    transport.will_answer(200, "[]")
    session.confirmDeclaration(UUID, "TRACFIN-2026-0042")
    assert (transport.last().method, transport.last().url) == ("PATCH", f"https://api.test/alert/{UUID}/declaration")
    assert body(transport) == {"tracfinRef": "TRACFIN-2026-0042"}
    transport.will_answer(200, "[]")
    session.confirmDeclaration(UUID, "r" * 99 + "😀")
    assert body(transport) == {"tracfinRef": "r" * 99 + "😀"}
    transport.will_answer(200, "[]")
    session.confirmDeclaration("a/b", "REF")
    assert transport.last().url == "https://api.test/alert/a%2Fb/declaration"


@pytest.mark.parametrize(
    ("name", "call"),
    [
        ("inspect", lambda alerts: alerts.inspect(UUID)),
        ("proceed", lambda alerts: alerts.proceed(UUID)),
        ("ignore", lambda alerts: alerts.ignore(UUID)),
        ("escalate", lambda alerts: alerts.escalate(UUID)),
        ("request", lambda alerts: alerts.request(UUID)),
        ("report", lambda alerts: alerts.report(UUID)),
        ("confirmDeclaration", lambda alerts: alerts.confirmDeclaration(UUID, "REF")),
    ],
)
def test_a_key_is_refused_before_any_request_where_a_session_is_needed(
    alerts: AlertResource, transport: FakeTransport, name: str, call: Any
) -> None:
    message = (
        rf"^client\.alert\.{name}\(\) needs a session: give a login and a password, or a token, in the configuration$"
    )
    with pytest.raises(ValueError, match=message):
        call(alerts)
    assert transport.requests == []


REF = r"^tracfinRef must be a non-empty string of at most 100 characters$"


@pytest.mark.parametrize(
    ("error", "message", "call"),
    [
        (
            ValueError,
            r"^status must be OPEN, RESOLVED, DISMISSED, DECLARATED or CONFIRMED$",
            lambda a, s: a.list(status="open"),
        ),
        (ValueError, r"^severity must be SUCCESS, WARNING or CRITICAL$", lambda a, s: a.list(severity="warning")),
        (
            ValueError,
            r"^type must be KYT, KYC_EXPIRE, SUSPICIOUS_ACTIVITY, AML or SANCTIONS$",
            lambda a, s: a.list(type="nope"),
        ),
        (TypeError, r"^limit must be an integer$", lambda a, s: a.list(limit=True)),
        (ValueError, REF, lambda a, s: s.confirmDeclaration(UUID, "")),
        (ValueError, REF, lambda a, s: s.confirmDeclaration(UUID, "  ")),
        (ValueError, REF, lambda a, s: s.confirmDeclaration(UUID, "r" * 101)),
        (TypeError, REF, lambda a, s: s.confirmDeclaration(UUID, 5)),
        (TypeError, r"^reason must be a string$", lambda a, s: s.report(UUID, 5)),
        (
            ValueError,
            r"^alert must be a non-empty uuid, or a model with a non-empty uuid$",
            lambda a, s: s.proceed(" "),
        ),
        (ValueError, r'^alert must not be "\." or "\.\."$', lambda a, s: s.inspect("..")),
        (TypeError, r"^alert must be a uuid string, or a Alert / TransactionAlert model$", lambda a, s: s.ignore(42)),
    ],
)
def test_bad_arguments_are_refused_before_any_request(
    alerts: AlertResource,
    session: AlertResource,
    transport: FakeTransport,
    error: type[Exception],
    message: str,
    call: Any,
) -> None:
    with pytest.raises(error, match=message):
        call(alerts, session)
    assert transport.requests == []


@pytest.mark.parametrize(
    ("status", "code", "call"),
    [
        (403, "not_compliance", lambda a, s: s.inspect(UUID)),
        (404, "unknown_alert", lambda a, s: s.proceed(UUID)),
        (422, "invalid_transition", lambda a, s: s.ignore(UUID)),
        (409, "alert_already_declared", lambda a, s: s.report(UUID)),
        (409, "alert_already_escalated", lambda a, s: s.escalate(UUID)),
        (422, "alert_no_compliance_admin_available", lambda a, s: s.request(UUID)),
        (404, "unknown_declaration", lambda a, s: s.confirmDeclaration(UUID, "REF")),
        (400, "invalid_alert_state", lambda a, s: a.list()),
    ],
)
def test_api_errors_become_bitgen_errors(
    alerts: AlertResource, session: AlertResource, transport: FakeTransport, status: int, code: str, call: Any
) -> None:
    transport.will_answer(status, json.dumps({"error": True, "message": code, "code": status}))
    with pytest.raises(BitgenError) as caught:
        call(alerts, session)
    assert (caught.value.status, caught.value.code) == (status, code)
