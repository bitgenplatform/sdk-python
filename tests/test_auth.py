"""The session of a user against the fake transport: the lazy sign-in, the token carried as a bearer, the renewal on
an expired or refused session, the second factor, the sign-out and the scope."""

from __future__ import annotations

import json
import re
import threading
import time
from typing import Any

import pytest

from bitgen import VERSION, BitgenClient, BitgenError, UnexpectedAnswerError
from bitgen._http.auth import LOGIN_PATH, SessionCredentials
from bitgen._http.client import HttpClient
from bitgen._http.transport import Response, TransportError
from bitgen.resources.apikeys import ApikeysResource
from bitgen.resources.auth import AuthResource
from bitgen.resources.webhooks import WebhooksResource
from tests.fake_transport import FakeTransport, Request
from tests.test_account import ME

TOKEN = "session-token-1"
NEXT_TOKEN = "session-token-2"
TFA_TOKEN = "tfa-token"
NO_SCOPE = (
    "This call needs a scope: call client.useScope() with one of the organizations of the session, "
    "or give scope to the constructor"
)
"""What a call that needs an organization raises, before any request, while a session client has none"""
ABSENT = object()
"""A sign-in answer without the key at all"""


def account(
    token: str, length: int = 3600, rememberMe: bool = False, organizations: object = ME["organizations"]
) -> str:
    """An account as the API answers it to a sign-in: the user, the organizations they work in, and the session to
    carry. `length` is how long the API gives it, in seconds — what the SDK counts from, rather than the epoch of its
    end."""
    now = int(time.time())
    session = {"accessToken": token, "sessionStartAt": now, "sessionEndAt": now + length, "rememberMe": rememberMe}
    answer: dict[str, Any] = {"uuid": "user-uuid", "organizations": organizations, "session": session}
    if organizations is ABSENT:
        del answer["organizations"]
    return json.dumps(answer)


def error(status: int, code: str) -> str:
    return json.dumps({"error": True, "message": code, "code": status})


@pytest.fixture
def transport() -> FakeTransport:
    return FakeTransport()


def signing_in(transport: FakeTransport, remember: bool = False, scope: str | None = "org-uuid") -> HttpClient:
    """A client signing in with a login and a password"""
    credentials = SessionCredentials("user@example.com", "secret-password", remember, None)
    return HttpClient(transport, scope, credentials, "https://api.test", 30.0, f"bitgen-sdk-python/{VERSION}")


def paths(transport: FakeTransport) -> list[str]:
    return [f"{request.method} {request.url}" for request in transport.requests]


def body_of(raw: bytes | None) -> Any:
    assert raw is not None
    return json.loads(raw)


# ─── Configuration ────────────────────────────────────────────────────────────


@pytest.mark.parametrize(
    ("config", "message"),
    [
        pytest.param({}, "exactly one of apiKey, login with password, and token is needed", id="no credentials"),
        pytest.param(
            {"apiKey": "k", "login": "u@e.c", "password": "p"},
            "exactly one of apiKey, login with password, and token is needed",
            id="key and login",
        ),
        pytest.param(
            {"apiKey": "k", "token": "t"},
            "exactly one of apiKey, login with password, and token is needed",
            id="key and token",
        ),
        pytest.param(
            {"token": "t", "login": "u@e.c", "password": "p"},
            "exactly one of apiKey, login with password, and token is needed",
            id="token and login",
        ),
        pytest.param({"login": "u@e.c"}, "password must be a non-empty string", id="login without password"),
        pytest.param({"password": "p"}, "login must be a non-empty string", id="password without login"),
        pytest.param({"login": "  ", "password": "p"}, "login must be a non-empty string", id="blank login"),
        pytest.param({"token": ""}, "token must be a non-empty string", id="empty token"),
        pytest.param({"token": "tok\n"}, "token contains invalid characters", id="non-ascii token"),
    ],
)
def test_invalid_credentials_are_refused_before_any_request(config: dict[str, Any], message: str) -> None:
    with pytest.raises(ValueError, match=f"^{re.escape(message)}"):
        BitgenClient(scope="org-uuid", **config)


def test_the_three_ways_to_authenticate_build() -> None:
    assert isinstance(BitgenClient(scope="org-uuid", apiKey="k"), BitgenClient)
    assert isinstance(BitgenClient(scope="org-uuid", login="user@example.com", password="secret"), BitgenClient)
    # a password travels in a body, not in a header: accents go through
    assert isinstance(
        BitgenClient(scope="org-uuid", login="user@example.com", password="clé-àé", remember=True), BitgenClient
    )
    assert isinstance(BitgenClient(scope="org-uuid", token="a-session-token"), BitgenClient)


def test_auth_needs_a_session(transport: FakeTransport) -> None:
    http = HttpClient(transport, "org-uuid", "k", "https://api.test", 30.0, "ua")
    auth = AuthResource(http)
    message = "client.auth needs a login and a password, or a token, in the configuration"
    for call in (auth.session, auth.login, auth.logout):
        with pytest.raises(ValueError, match=f"^{re.escape(message)}$"):
            call()
    with pytest.raises(ValueError, match=f"^{re.escape(message)}$"):
        auth.tfa("123456")


def test_an_empty_code_is_refused_before_any_request(transport: FakeTransport) -> None:
    auth = AuthResource(signing_in(transport))
    with pytest.raises(ValueError, match=r"^code must be a non-empty string$"):
        auth.tfa("  ")
    with pytest.raises(TypeError, match=r"^code must be a non-empty string$"):
        auth.tfa(None)  # type: ignore[arg-type]
    assert transport.requests == []


# ─── Lazy sign-in ─────────────────────────────────────────────────────────────


def test_the_first_call_signs_in_and_the_next_ones_carry_the_token(transport: FakeTransport) -> None:
    http = signing_in(transport)
    auth = AuthResource(http)
    assert auth.session() is None

    transport.will_answer(202, account(TOKEN)).will_answer(200, '{"count":0}')
    http.get("/asset")

    assert paths(transport) == ["POST https://api.test/account/login", "GET https://api.test/asset"]
    login, call = transport.requests
    assert body_of(login.body) == {"login": "user@example.com", "password": "secret-password", "remember": False}
    assert "Authorization" not in login.headers
    assert "Api-key" not in login.headers
    assert login.headers["BITGEN-Scope"] == "org-uuid"
    assert call.headers["Authorization"] == f"Bearer {TOKEN}"
    assert "Api-key" not in call.headers

    transport.will_answer(200, '{"count":0}')
    http.get("/asset")
    assert len(transport.requests) == 3

    session = auth.session()
    assert session is not None
    assert session.user == "user-uuid"
    assert session.token == TOKEN
    assert session.startAt is not None and session.endAt == session.startAt + 3600
    assert session.rememberMe is False
    assert session.isTfaRequired is False


def test_login_signs_in_early_and_remember_asks_for_a_week(transport: FakeTransport) -> None:
    week = 7 * 24 * 3600
    transport.will_answer(202, account(TOKEN, week, rememberMe=True))
    auth = AuthResource(signing_in(transport, remember=True))

    session = auth.login()
    assert session.token == TOKEN
    assert session.startAt is not None and session.endAt == session.startAt + week
    assert session.rememberMe is True
    assert body_of(transport.last().body)["remember"] is True


def test_a_sign_in_refused_carries_the_code_of_the_api(transport: FakeTransport) -> None:
    transport.will_answer(401, error(401, "login_failed"))
    auth = AuthResource(signing_in(transport))

    with pytest.raises(BitgenError) as caught:
        auth.login()
    assert caught.value.status == 401
    assert caught.value.code == "login_failed"
    assert paths(transport) == ["POST https://api.test/account/login"]
    assert auth.session() is None


# ─── Renewal ──────────────────────────────────────────────────────────────────


def test_a_session_the_api_refuses_is_opened_again_and_the_call_sent_once_more(transport: FakeTransport) -> None:
    http = signing_in(transport)
    auth = AuthResource(http)
    transport.will_answer(202, account(TOKEN)).will_answer(401, error(401, "token_missmatch"))
    transport.will_answer(202, account(NEXT_TOKEN)).will_answer(200, '{"count":0}')

    assert http.get("/asset") == {"count": 0}
    assert paths(transport) == [
        "POST https://api.test/account/login",
        "GET https://api.test/asset",
        "POST https://api.test/account/login",
        "GET https://api.test/asset",
    ]
    assert transport.last().headers["Authorization"] == f"Bearer {NEXT_TOKEN}"
    session = auth.session()
    assert session is not None
    assert session.token == NEXT_TOKEN


def test_a_401_is_answered_with_one_retry_not_a_second_one(transport: FakeTransport) -> None:
    http = signing_in(transport)
    transport.will_answer(202, account(TOKEN)).will_answer(401, error(401, "token_missmatch"))
    transport.will_answer(202, account(TOKEN)).will_answer(401, error(401, "token_missmatch"))

    with pytest.raises(BitgenError) as caught:
        http.get("/asset")
    assert caught.value.code == "token_missmatch"
    assert len(transport.requests) == 4


def test_a_session_known_to_be_over_is_renewed_before_the_call(transport: FakeTransport) -> None:
    http = signing_in(transport)
    auth = AuthResource(http)
    # a session shorter than the margin the SDK renews within: it is over before the call is sent
    transport.will_answer(202, account(TOKEN, 3))
    transport.will_answer(202, account(NEXT_TOKEN)).will_answer(200, '{"count":0}')

    auth.login()
    http.get("/asset")

    assert paths(transport) == [
        "POST https://api.test/account/login",
        "POST https://api.test/account/login",
        "GET https://api.test/asset",
    ]
    assert transport.last().headers["Authorization"] == f"Bearer {NEXT_TOKEN}"


def test_a_token_given_in_the_configuration_is_sent_as_is_and_never_renewed(transport: FakeTransport) -> None:
    credentials = SessionCredentials(None, None, False, TOKEN)
    http = HttpClient(transport, "org-uuid", credentials, "https://api.test", 30.0, "ua")
    auth = AuthResource(http)

    session = auth.session()
    assert session is not None
    assert session.user is None
    assert session.token == TOKEN
    assert session.endAt is None

    transport.will_answer(200, '{"count":0}').will_answer(401, error(401, "token_missmatch"))
    http.get("/asset")
    assert transport.last().headers["Authorization"] == f"Bearer {TOKEN}"

    with pytest.raises(BitgenError, match="token_missmatch"):
        http.get("/asset")
    assert paths(transport) == ["GET https://api.test/asset", "GET https://api.test/asset"]


# ─── Second factor ────────────────────────────────────────────────────────────


def test_a_second_factor_holds_every_call_back_until_the_code_is_given(transport: FakeTransport) -> None:
    http = signing_in(transport)
    auth = AuthResource(http)
    transport.will_answer(202, json.dumps({"token": TFA_TOKEN, "checker": "tfa", "isAuth": False}))

    pending = auth.login()
    assert pending.isTfaRequired is True
    assert pending.token == TFA_TOKEN
    assert pending.user is None

    with pytest.raises(BitgenError) as caught:
        http.get("/asset")
    assert caught.value.status == 0
    assert caught.value.code == "tfa_required"
    assert len(transport.requests) == 1

    transport.will_answer(417, error(417, "unvalid_tfa"))
    with pytest.raises(BitgenError, match="unvalid_tfa"):
        auth.tfa("000000")

    transport.will_answer(202, account(NEXT_TOKEN)).will_answer(200, '{"count":0}')
    session = auth.tfa("123456")
    assert session.isTfaRequired is False
    assert session.token == NEXT_TOKEN
    assert body_of(transport.last().body) == {"token": TFA_TOKEN, "code": "123456"}

    http.get("/asset")
    assert transport.last().headers["Authorization"] == f"Bearer {NEXT_TOKEN}"


def test_the_second_factor_is_awaited_even_when_the_sign_in_happens_on_the_first_call(
    transport: FakeTransport,
) -> None:
    http = signing_in(transport)
    auth = AuthResource(http)
    transport.will_answer(202, json.dumps({"token": TFA_TOKEN, "checker": "tfa", "isAuth": False}))

    # No login() first: the call signs in, finds a second factor awaited, and nothing is sent with that token
    with pytest.raises(BitgenError) as caught:
        http.get("/asset")
    assert (caught.value.status, caught.value.code) == (0, "tfa_required")
    assert paths(transport) == ["POST https://api.test/account/login"]
    session = auth.session()
    assert session is not None and session.isTfaRequired is True


def test_logout_of_a_sign_in_awaiting_its_second_factor_sends_nothing(transport: FakeTransport) -> None:
    auth = AuthResource(signing_in(transport))
    transport.will_answer(202, json.dumps({"token": TFA_TOKEN, "checker": "tfa", "isAuth": False}))
    auth.login()

    auth.logout()
    assert auth.session() is None
    assert paths(transport) == ["POST https://api.test/account/login"]


def test_a_sign_in_without_a_session_is_reported_not_carried(transport: FakeTransport) -> None:
    http = signing_in(transport)
    auth = AuthResource(http)
    transport.will_answer(202, json.dumps({"uuid": "user-uuid"}))

    with pytest.raises(BitgenError) as caught:
        http.get("/asset")
    assert (caught.value.status, caught.value.code) == (0, "session_not_opened")
    assert paths(transport) == ["POST https://api.test/account/login"]
    assert auth.session() is None

    # login() reports it the same way, rather than answering a session whose token is empty
    transport.will_answer(202, json.dumps({"uuid": "user-uuid"}))
    with pytest.raises(BitgenError, match="session_not_opened"):
        auth.login()


def test_a_client_given_a_token_alone_says_what_it_would_need_to_sign_in_again(transport: FakeTransport) -> None:
    credentials = SessionCredentials(None, None, False, TOKEN)
    http = HttpClient(transport, "org-uuid", credentials, "https://api.test", 30.0, "ua")
    auth = AuthResource(http)
    transport.will_answer(202, "[]")
    auth.logout()

    with pytest.raises(ValueError, match=r"^login and password are needed to open a session$"):
        auth.login()


def test_a_token_that_could_not_travel_in_a_header_is_refused(transport: FakeTransport) -> None:
    http = signing_in(transport)
    auth = AuthResource(http)
    now = int(time.time())
    session = {"accessToken": "tok\r\nInjected: yes", "sessionStartAt": now, "sessionEndAt": now + 3600}
    transport.will_answer(202, json.dumps({"uuid": "user-uuid", "session": session}))

    with pytest.raises(BitgenError) as caught:
        http.get("/asset")
    assert (caught.value.status, caught.value.code) == (0, "session_not_opened")
    assert paths(transport) == ["POST https://api.test/account/login"]
    assert auth.session() is None


def test_a_sign_in_that_answers_nothing_at_all_is_reported(transport: FakeTransport) -> None:
    auth = AuthResource(signing_in(transport))
    transport.will_answer(204)

    with pytest.raises(UnexpectedAnswerError):
        auth.login()


def test_login_does_not_open_a_second_session_while_the_one_held_is_live(transport: FakeTransport) -> None:
    transport.will_answer(202, account(TOKEN))
    auth = AuthResource(signing_in(transport))

    first = auth.login()
    again = auth.login()

    assert again == first
    assert paths(transport) == ["POST https://api.test/account/login"]


def test_a_clock_far_off_does_not_renew_on_every_call(transport: FakeTransport) -> None:
    """The API says when the session ends on its own clock; the SDK counts the length it was given. A clock an hour
    behind would otherwise answer a session already over, and every call would sign in again."""
    http = signing_in(transport)
    behind = int(time.time()) - 3600
    session = {"accessToken": TOKEN, "sessionStartAt": behind, "sessionEndAt": behind + 3600, "rememberMe": False}
    transport.will_answer(202, json.dumps({"uuid": "user-uuid", "session": session}))
    transport.will_answer(200, '{"count":0}').will_answer(200, '{"count":0}')

    http.get("/asset")
    http.get("/asset")
    assert len([path for path in paths(transport) if path.startswith("POST")]) == 1


def test_logout_keeps_the_session_when_no_answer_came_at_all(transport: FakeTransport) -> None:
    auth = AuthResource(signing_in(transport))
    transport.will_answer(202, account(TOKEN))
    auth.login()
    transport.will_fail(TransportError("network_error", "connection refused"))

    with pytest.raises(BitgenError) as caught:
        auth.logout()
    assert caught.value.status == 0
    # Nothing says the API forgot the session: the token is kept rather than stranding a live session
    session = auth.session()
    assert session is not None and session.token == TOKEN


def test_the_password_is_redacted_from_a_code_that_echoes_it(transport: FakeTransport) -> None:
    """A proxy that echoes the request must not put the password of a sign-in in an error"""
    http = signing_in(transport)
    transport.will_answer(502, 'proxy error while sending {"password":"secret-password"}')

    with pytest.raises(BitgenError) as caught:
        http.get("/asset")
    assert caught.value.code == 'proxy error while sending {"password":"[redacted]"}'


class SlowSignIn:
    """The fake transport with a sign-in that takes its time: without a lock, the threads waiting on it would all find
    no session and sign in too"""

    def __init__(self, inner: FakeTransport) -> None:
        self._inner = inner
        self.requests = inner.requests

    def send(self, method: str, url: str, headers: dict[str, str], body: bytes | None, timeout: float) -> Response:
        if url.endswith(LOGIN_PATH):
            time.sleep(0.05)
        return self._inner.send(method, url, headers, body, timeout)


def test_one_session_is_opened_when_threads_share_a_client(transport: FakeTransport) -> None:
    """A client shared between threads signs in once, not once per thread"""
    slow = SlowSignIn(transport)
    credentials = SessionCredentials("user@example.com", "secret-password", False, None)
    http = HttpClient(slow, "org-uuid", credentials, "https://api.test", 30.0, "ua")
    transport.will_answer(202, account(TOKEN))
    for _ in range(8):
        transport.will_answer(200, '{"count":0}')

    threads = [threading.Thread(target=lambda: http.get("/asset")) for _ in range(8)]
    for thread in threads:
        thread.start()
    for thread in threads:
        thread.join()

    assert len([path for path in paths(transport) if path.startswith("POST")]) == 1
    assert len(transport.requests) == 9


def test_login_starts_a_sign_in_awaiting_its_second_factor_over(transport: FakeTransport) -> None:
    auth = AuthResource(signing_in(transport))
    transport.will_answer(202, json.dumps({"token": TFA_TOKEN, "checker": "tfa", "isAuth": False}))
    transport.will_answer(202, json.dumps({"token": "tfa-token-2", "checker": "tfa", "isAuth": False}))

    auth.login()
    again = auth.login()

    assert again.token == "tfa-token-2"
    assert paths(transport) == ["POST https://api.test/account/login"] * 2


class ApiLikeTransport:
    """A fake API that answers by the token a request carries: a sign-in hands out the next one, a call with any other
    is refused. The sign-in takes its time, so two calls refused at once overlap."""

    def __init__(self) -> None:
        self.requests: list[Request] = []
        self.accepted: set[str] = set()
        self._handed = 0
        self._lock = threading.Lock()

    def send(self, method: str, url: str, headers: dict[str, str], body: bytes | None, timeout: float) -> Response:
        with self._lock:
            self.requests.append(Request(method, url, dict(headers), body, timeout))
        if url.endswith(LOGIN_PATH):
            time.sleep(0.05)
            with self._lock:
                self._handed += 1
                token = f"token-{self._handed}"
                self.accepted = {token}  # a new session, the former one forgotten
            return Response(202, "OK", account(token).encode())
        time.sleep(0.03)  # both calls are in flight before either is answered
        with self._lock:
            known = headers.get("Authorization") in {f"Bearer {token}" for token in self.accepted}
        if known:
            return Response(200, "OK", b'{"count":0}')
        return Response(401, "Unauthorized", error(401, "token_missmatch").encode())


def test_two_calls_refused_at_once_open_one_session_and_both_are_sent_again() -> None:
    api = ApiLikeTransport()
    credentials = SessionCredentials("user@example.com", "secret-password", False, None)
    http = HttpClient(api, "org-uuid", credentials, "https://api.test", 30.0, "ua")
    http.get("/asset")  # one session, which the next sign-in of the API will replace
    api.accepted = set()  # the session is gone, as after a sign-out elsewhere

    threads = [threading.Thread(target=lambda: http.get("/asset")) for _ in range(2)]
    for thread in threads:
        thread.start()
    for thread in threads:
        thread.join()

    logins = [request for request in api.requests if request.url.endswith(LOGIN_PATH)]
    calls = [request for request in api.requests if request.url.endswith("/asset")]
    # The second call finds the session already renewed and is simply sent again: two sign-ins in all, not three
    assert len(logins) == 2, [request.url for request in api.requests]
    assert len(calls) == 5  # one before, two refused, two sent again


def test_a_sign_in_the_api_no_longer_holds_is_dropped_a_wrong_code_is_not(transport: FakeTransport) -> None:
    http = signing_in(transport)
    auth = AuthResource(http)
    transport.will_answer(202, json.dumps({"token": TFA_TOKEN, "checker": "tfa", "isAuth": False}))
    auth.login()

    # a wrong code leaves the sign-in where it was: another code is still accepted
    transport.will_answer(417, error(417, "unvalid_tfa"))
    with pytest.raises(BitgenError, match="unvalid_tfa"):
        auth.tfa("000000")
    pending = auth.session()
    assert pending is not None and pending.isTfaRequired is True

    # a 404 says the API does not hold that sign-in any more
    transport.will_answer(404, error(404, "unknown_session"))
    with pytest.raises(BitgenError, match="unknown_session"):
        auth.tfa("123456")
    assert auth.session() is None

    # and the next call simply signs in again
    transport.will_answer(202, account(NEXT_TOKEN)).will_answer(200, '{"count":0}')
    http.get("/asset")
    assert transport.last().headers["Authorization"] == f"Bearer {NEXT_TOKEN}"


def test_tfa_outside_a_sign_in_that_awaits_it_is_a_usage_error(transport: FakeTransport) -> None:
    transport.will_answer(202, account(TOKEN))
    auth = AuthResource(signing_in(transport))
    auth.login()

    with pytest.raises(ValueError, match=r"^tfa\(\) needs a sign-in awaiting its second factor$"):
        auth.tfa("123456")


# ─── Sign-out ─────────────────────────────────────────────────────────────────


def test_logout_closes_the_session_and_the_next_call_opens_another_one(transport: FakeTransport) -> None:
    http = signing_in(transport)
    auth = AuthResource(http)
    transport.will_answer(202, account(TOKEN)).will_answer(202, "[]")
    transport.will_answer(202, account(NEXT_TOKEN)).will_answer(200, '{"count":0}')

    auth.login()
    auth.logout()
    assert auth.session() is None
    assert transport.last().headers["Authorization"] == f"Bearer {TOKEN}"

    http.get("/asset")
    assert paths(transport) == [
        "POST https://api.test/account/login",
        "DELETE https://api.test/account/login/logout",
        "POST https://api.test/account/login",
        "GET https://api.test/asset",
    ]
    assert transport.last().headers["Authorization"] == f"Bearer {NEXT_TOKEN}"


def test_logout_drops_the_token_when_the_api_refuses_the_session(transport: FakeTransport) -> None:
    auth = AuthResource(signing_in(transport))
    transport.will_answer(202, account(TOKEN)).will_answer(404, error(404, "unknown_session"))
    auth.login()

    with pytest.raises(BitgenError, match="unknown_session"):
        auth.logout()
    # The API has answered: whatever it says, it is not holding that session any more
    assert auth.session() is None


def test_logout_without_a_session_does_nothing(transport: FakeTransport) -> None:
    AuthResource(signing_in(transport)).logout()
    assert transport.requests == []


# ─── Scope ────────────────────────────────────────────────────────────────────


def test_use_carries_the_token_given_and_drops_the_sign_in_awaiting_its_second_factor(transport: FakeTransport) -> None:
    http = signing_in(transport)
    auth = AuthResource(http)
    transport.will_answer(202, json.dumps({"token": TFA_TOKEN, "checker": "tfa", "isAuth": False}))
    auth.login()

    carried = auth.use(TOKEN)

    assert carried.isTfaRequired is False
    transport.will_answer(200, '{"count":0}')
    http.get("/asset")
    assert transport.last().headers["Authorization"] == f"Bearer {TOKEN}"


def test_use_forgets_the_user_and_the_bounds_of_the_session_held(transport: FakeTransport) -> None:
    auth = AuthResource(signing_in(transport, remember=True))
    transport.will_answer(202, account(TOKEN, rememberMe=True))
    auth.login()

    carried = auth.use(NEXT_TOKEN)

    assert (carried.user, carried.token, carried.startAt, carried.endAt) == (None, NEXT_TOKEN, None, None)
    assert (carried.rememberMe, carried.isTfaRequired) == (False, False)


def test_use_refuses_an_empty_token(transport: FakeTransport) -> None:
    auth = AuthResource(signing_in(transport))

    with pytest.raises(ValueError, match="token must be a non-empty printable ASCII string"):
        auth.use("")


def test_use_refuses_a_token_that_could_not_travel_in_a_header(transport: FakeTransport) -> None:
    auth = AuthResource(signing_in(transport))

    with pytest.raises(ValueError, match="token must be a non-empty printable ASCII string"):
        auth.use("tok\r\nInjected: yes")


def test_use_scope_moves_the_calls_to_another_organization(transport: FakeTransport) -> None:
    http = signing_in(transport)
    transport.will_answer(202, account(TOKEN)).will_answer(200, '{"count":0}')
    http.get("/asset")

    http.useScope("other-org")
    transport.will_answer(200, '{"count":0}')
    http.get("/asset")

    assert transport.last().headers["BITGEN-Scope"] == "other-org"
    assert transport.last().headers["Authorization"] == f"Bearer {TOKEN}"
    assert http.scope == "other-org"


def test_the_token_of_a_session_is_redacted_from_a_code_that_echoes_it(transport: FakeTransport) -> None:
    http = signing_in(transport)
    transport.will_answer(202, account(TOKEN))
    transport.will_answer(502, f"proxy error: Authorization: Bearer {TOKEN}")

    with pytest.raises(BitgenError) as caught:
        http.get("/asset")
    assert caught.value.code == "proxy error: Authorization: Bearer [redacted]"


# ─── Scope chosen after signing in ───────────────────────────────────────────


def test_a_key_always_names_its_organization_a_session_may_go_without_one_never_an_empty_one() -> None:
    with pytest.raises(ValueError, match=r"^scope must be a non-empty string$"):
        BitgenClient(apiKey="k")
    with pytest.raises(ValueError, match=r"^scope must be a non-empty string$"):
        BitgenClient(scope="", login="user@example.com", password="p")
    assert BitgenClient(login="user@example.com", password="p").auth.session() is None
    session = BitgenClient(token=TOKEN).auth.session()
    assert session is not None and session.token == TOKEN


def test_without_a_scope_signing_in_answers_the_organizations_and_a_scoped_call_is_refused_before_any_request(
    transport: FakeTransport,
) -> None:
    http = signing_in(transport, scope=None)
    auth = AuthResource(http)

    # refused before the lazy sign-in: not even the sign-in leaves
    with pytest.raises(ValueError, match=re.escape(NO_SCOPE)):
        http.get("/asset")
    assert transport.requests == []

    transport.will_answer(202, account(TOKEN))
    organizations = auth.login().organizations
    assert organizations is not None and len(organizations) == 1
    assert organizations[0].uuid == "org-uuid"
    assert organizations[0].name == "ACME"
    assert paths(transport) == ["POST https://api.test/account/login"]
    assert "BITGEN-Scope" not in transport.requests[0].headers

    # signed in, still no organization chosen: refused, nothing sent — the same refusal where the scope is a path
    # segment or a field of the body
    for call in (
        lambda: http.get("/asset"),
        ApikeysResource(http).list,
        lambda: WebhooksResource(http).subscribe("a-type"),
    ):
        with pytest.raises(ValueError, match=re.escape(NO_SCOPE)):
            call()
    assert len(transport.requests) == 1

    # one organization: the application takes it
    http.useScope(organizations[0].uuid)
    transport.will_answer(200, '{"count":0}')
    http.get("/asset")
    assert transport.last().headers["BITGEN-Scope"] == "org-uuid"
    assert transport.last().headers["Authorization"] == f"Bearer {TOKEN}"


def test_without_a_scope_the_second_factor_and_the_sign_out_go_through_the_header_left_out(
    transport: FakeTransport,
) -> None:
    auth = AuthResource(signing_in(transport, scope=None))
    transport.will_answer(202, json.dumps({"token": TFA_TOKEN, "checker": "tfa", "isAuth": False}))
    transport.will_answer(202, account(NEXT_TOKEN))
    transport.will_answer(202, "[]")

    assert auth.login().organizations is None
    assert len(auth.tfa("123456").organizations or []) == 1
    auth.logout()

    assert paths(transport) == [
        "POST https://api.test/account/login",
        "PATCH https://api.test/account/login",
        "DELETE https://api.test/account/login/logout",
    ]
    assert all("BITGEN-Scope" not in request.headers for request in transport.requests)
    assert auth.session() is None


def test_the_organizations_stay_with_the_session_and_a_renewal_brings_the_new_ones(transport: FakeTransport) -> None:
    http = signing_in(transport)
    auth = AuthResource(http)
    transport.will_answer(202, account(TOKEN))
    auth.login()

    assert len(auth.login().organizations or []) == 1
    held = auth.session()
    assert held is not None and len(held.organizations or []) == 1
    assert len(transport.requests) == 1

    # the session is refused: the SDK signs in again, and the answer of that sign-in is what it holds
    transport.will_answer(401, error(401, "token_missmatch"))
    transport.will_answer(202, account(NEXT_TOKEN, organizations=[]))
    transport.will_answer(200, '{"count":0}')
    http.get("/asset")
    renewed = auth.session()
    assert renewed is not None and renewed.organizations == []

    # a session carried from a token comes with no sign-in answer
    assert auth.use(TOKEN).organizations is None


@pytest.mark.parametrize("organizations", [None, ABSENT], ids=["null", "absent"])
def test_a_user_who_works_nowhere_reads_as_no_organization(transport: FakeTransport, organizations: object) -> None:
    transport.will_answer(202, account(TOKEN, organizations=organizations))
    assert AuthResource(signing_in(transport, scope=None)).login().organizations == []
