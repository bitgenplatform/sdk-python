"""The `invitation` resource against the fake transport: answering, resending, reactivating."""

from __future__ import annotations

import json
import re
from typing import Any

import pytest

from bitgen import BitgenError
from bitgen._http.auth import SessionCredentials
from bitgen._http.client import HttpClient
from bitgen.models import CollaborationLink, Created
from bitgen.resources.invitation import InvitationResource
from tests.fake_transport import FakeTransport

TOKEN = "2913a06af66070de5662167d532ed9c7"


@pytest.fixture
def transport() -> FakeTransport:
    return FakeTransport()


@pytest.fixture
def invitation(transport: FakeTransport) -> InvitationResource:
    credentials = SessionCredentials(None, None, False, TOKEN)
    return InvitationResource(HttpClient(transport, "org-uuid", credentials, "https://api.test", 1.0, "ua"))


@pytest.fixture
def keyed(transport: FakeTransport) -> InvitationResource:
    return InvitationResource(HttpClient(transport, "org-uuid", "a-long-api-key", "https://api.test", 1.0, "ua"))


def _body(transport: FakeTransport) -> Any:
    sent = transport.last().body
    return json.loads(sent) if sent else None


def test_accept_and_decline_send_the_action(invitation: InvitationResource, transport: FakeTransport) -> None:
    transport.will_answer(202, "[]")
    invitation.accept("collab-uuid")
    assert transport.last().method == "PATCH"
    assert transport.last().url == "https://api.test/invitation/collab-uuid"
    assert _body(transport) == {"action": "accept"}

    transport.will_answer(202, "[]")
    invitation.decline("collab-uuid")
    assert _body(transport) == {"action": "decline"}


def test_accept_takes_the_link_as_a_model(invitation: InvitationResource, transport: FakeTransport) -> None:
    link = CollaborationLink.from_dict(
        {
            "uuid": "collab-uuid",
            "state": "WAIT",
            "invitation": None,
            "roles": ["ROLE_ADMIN"],
            "mandate": "NONE",
            "mandatedAt": None,
        }
    )
    transport.will_answer(202, "[]")
    invitation.accept(link)
    assert transport.last().url == "https://api.test/invitation/collab-uuid"


def test_answering_an_invitation_needs_a_session(keyed: InvitationResource, transport: FakeTransport) -> None:
    for name in ("accept", "decline"):
        expected = f"client.invitation.{name}() needs a session: give a login and a password, or a token"
        with pytest.raises(ValueError, match=expected.replace("(", r"\(").replace(")", r"\)")):
            getattr(keyed, name)("collab-uuid")
    assert transport.requests == []


def test_resend_and_resend_activation_work_with_a_key(keyed: InvitationResource, transport: FakeTransport) -> None:
    transport.will_answer(201, "[]")
    keyed.resend("collab-uuid")
    assert transport.last().method == "POST"
    assert transport.last().url == "https://api.test/invitation/collab-uuid/resend"
    assert transport.last().headers["Api-key"] == "a-long-api-key"

    transport.will_answer(200, json.dumps({"uuid": "user-uuid"}))
    created = keyed.resendActivation("user-uuid")
    assert created.uuid == "user-uuid"
    assert transport.last().method == "PATCH"
    assert transport.last().url == "https://api.test/customer/user-uuid/resend-activation"

    # a model carrying the uuid is accepted, like everywhere a user is expected
    transport.will_answer(200, json.dumps({"uuid": "user-uuid"}))
    keyed.resendActivation(Created("user-uuid"))
    assert transport.last().url == "https://api.test/customer/user-uuid/resend-activation"


def test_empty_arguments_are_refused_before_any_request(
    invitation: InvitationResource, keyed: InvitationResource, transport: FakeTransport
) -> None:
    with pytest.raises(ValueError, match="collaboration must be a non-empty uuid"):
        invitation.accept("")
    with pytest.raises(ValueError, match="user must be a non-empty uuid or email"):
        keyed.resendActivation("")
    # `.` and `..` would be normalized away by the URL
    for bad in (".", ".."):
        with pytest.raises(ValueError, match=re.escape('must not be "." or ".."')):
            invitation.accept(bad)
        with pytest.raises(ValueError, match=re.escape('must not be "." or ".."')):
            keyed.resend(bad)
    assert transport.requests == []


def test_identifiers_are_encoded_as_path_segments(
    invitation: InvitationResource, keyed: InvitationResource, transport: FakeTransport
) -> None:
    """An identifier that would change the URL is encoded, never sent as is"""
    transport.will_answer(202, "[]")
    invitation.accept("collab/1")
    assert transport.last().url == "https://api.test/invitation/collab%2F1"

    transport.will_answer(201, "[]")
    keyed.resend("collab?x=1")
    assert transport.last().url == "https://api.test/invitation/collab%3Fx%3D1/resend"

    transport.will_answer(200, '{"uuid":"user-uuid"}')
    keyed.resendActivation("user/2")
    assert transport.last().url == "https://api.test/customer/user%2F2/resend-activation"


@pytest.mark.parametrize(
    ("status", "code"),
    [(412, "invitation_not_waiting"), (403, "forbidden_invitation_action"), (404, "unknown_invitation")],
)
def test_errors_surface_as_bitgen_error(
    invitation: InvitationResource, transport: FakeTransport, status: int, code: str
) -> None:
    transport.will_answer(status, json.dumps({"error": True, "message": code, "code": status}))
    with pytest.raises(BitgenError) as raised:
        invitation.accept("collab-uuid")
    assert raised.value.status == status
    assert raised.value.code == code
