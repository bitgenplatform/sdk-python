"""What authenticates every request: a key sent as is, or a session of a user the SDK opens, carries and renews."""

from __future__ import annotations

import re
import threading
import time
from collections.abc import Mapping
from typing import Any, Protocol

from bitgen.errors import BitgenError
from bitgen.models import _cast
from bitgen.models.auth import AuthSession
from bitgen.models.collaboration import UserOrganization

LOGIN_PATH = "/account/login"
"""Where a session is opened and completed"""
LOGOUT_PATH = "/account/login/logout"
"""Where it is closed"""

_EARLY_RENEWAL = 5
"""Seconds of margin before a session ends: it is renewed slightly early, rather than on the very second"""

_HEADER_SAFE = re.compile(r"[\x20-\x7E]+")
"""A token travels in a header: printable ASCII only, so nothing a malformed answer carries can start a header of its
own"""


class AuthTransport(Protocol):
    """One request as the credentials need it to sign in: with the headers given, nothing added to authenticate it,
    nothing sent again."""

    def send(
        self,
        method: str,
        path: str,
        query: Mapping[str, Any] | None = None,
        body: object = None,
        auth: Mapping[str, str] | None = None,
    ) -> Any:
        """Raises `BitgenError` when the API answers an error or no HTTP answer is received."""
        ...


class Credentials(Protocol):
    """How a request is authenticated, and whether a `401` is worth sending it again."""

    def headers(self) -> dict[str, str]:
        """The headers that authenticate one request"""
        ...

    def renew(self, sent: Mapping[str, str]) -> bool:
        """Called once when a call answered `401`, with the headers that call carried: `True` when the call is worth
        sending again — a session was opened again, or another call had already done it"""
        ...

    def secrets(self) -> tuple[str, ...]:
        """The values the requests carry that must never appear in an error"""
        ...

    def attach(self, transport: AuthTransport) -> None:
        """The transport a sign-in travels through — given by the HttpClient that holds these credentials"""
        ...


class ApiKeyCredentials:
    """A key, sent as is on every request."""

    def __init__(self, apiKey: str) -> None:
        self._apiKey = apiKey

    def headers(self) -> dict[str, str]:
        return {"Api-key": self._apiKey}

    def renew(self, sent: Mapping[str, str]) -> bool:
        return False

    def secrets(self) -> tuple[str, ...]:
        return (self._apiKey,)

    def attach(self, transport: AuthTransport) -> None:
        pass


class SessionCredentials:
    """A session of a user: opened from a login and a password on the first call, carried as a bearer token, renewed
    when it ends or when the API refuses it. With a token alone, the token is sent as is and never renewed."""

    def __init__(self, login: str | None, password: str | None, remember: bool, token: str | None) -> None:
        self._login = login
        self._password = password
        self._remember = remember
        self._transport: AuthTransport | None = None
        self._token = token
        self._user: str | None = None
        self._startAt: int | None = None
        self._endAt: int | None = None
        self._expiresAt: float | None = None
        """When the session held runs out, on this machine's clock: the length the API gave it, counted from the
        answer. Measuring the length rather than trusting `endAt` keeps a clock that is off by minutes from renewing
        every call."""
        self._rememberMe = False
        self._tfaPending = False
        self._organizations: list[UserOrganization] | None = None
        self._lock = threading.RLock()
        """One sign-in at a time: a client shared between threads opens one session, not one per thread. The calls of
        that client wait while it signs in, renews or signs out — the request of a sign-in is sent under the lock, so
        no second one can start."""

    def attach(self, transport: AuthTransport) -> None:
        self._transport = transport

    def headers(self) -> dict[str, str]:
        with self._lock:
            # A sign-in awaiting its second factor authenticates nothing: the code has to come first
            if self._tfaPending:
                raise BitgenError(0, "tfa_required")
            token = self._token
            if token is None or self._has_ended():
                session = self.signIn()
                if session.isTfaRequired:
                    raise BitgenError(0, "tfa_required")
                token = session.token
            return {"Authorization": f"Bearer {token}"}

    def renew(self, sent: Mapping[str, str]) -> bool:
        with self._lock:
            if not self._can_sign_in() or self._tfaPending:
                return False
            # Another call renewed the session while this one was in flight: sending it again is enough
            if self._token is not None and sent.get("Authorization") != f"Bearer {self._token}":
                return True
            # The session the API refused must not be taken for a live one by signIn()
            self._forget()
            return not self.signIn().isTfaRequired

    def secrets(self) -> tuple[str, ...]:
        """The token of the session and the password it is opened with: neither belongs in an error"""
        return tuple(value for value in (self._token, self._password) if value is not None)

    def signIn(self) -> AuthSession:
        """Opens the session now, or answers the one held when it is still live. A sign-in awaiting its second factor
        is started over, the person having had their chance to give the code. Raises a `ValueError` when the client
        holds no login and password to sign in with."""
        with self._lock:
            held = self.session()
            if held is not None and not self._tfaPending and not self._has_ended():
                return held
            if self._login is None or self._password is None:
                raise ValueError("login and password are needed to open a session")
            body = {"login": self._login, "password": self._password, "remember": self._remember}
            return self._adopt(_cast.answer(self._send("POST", LOGIN_PATH, body)))

    def tfa(self, code: str) -> AuthSession:
        """Completes a sign-in the second factor held back. A code that does not match leaves the sign-in where it was,
        another one being accepted; a `404` says the API no longer holds that sign-in, so it is dropped. Raises a
        `ValueError` when no sign-in awaits a second factor."""
        with self._lock:
            if self._token is None or not self._tfaPending:
                raise ValueError("tfa() needs a sign-in awaiting its second factor")
            body = {"token": self._token, "code": code}
            try:
                return self._adopt(_cast.answer(self._send("PATCH", LOGIN_PATH, body)))
            except BitgenError as error:
                if error.status == 404:
                    self._forget()
                raise

    def logout(self) -> None:
        """Closes the session: the token is dropped as soon as the API has answered, kept when it did not answer at
        all."""
        with self._lock:
            if self._token is None:
                return
            # A sign-in awaiting its second factor holds no open session: dropping the token is the whole of it
            if self._tfaPending:
                self._forget()
                return
            auth = {"Authorization": f"Bearer {self._token}"}
            try:
                self._transport_or_fail().send("DELETE", LOGOUT_PATH, None, None, auth)
            except BitgenError as error:
                if error.status != 0:
                    self._forget()
                raise
            self._forget()

    def session(self) -> AuthSession | None:
        """The session held, `None` when none is"""
        with self._lock:
            return None if self._token is None else self._snapshot()

    def _can_sign_in(self) -> bool:
        return self._login is not None and self._password is not None

    def _has_ended(self) -> bool:
        """Whether the session the SDK holds has run out — a token given in the configuration has no known length"""
        return self._expiresAt is not None and time.time() >= self._expiresAt

    def _send(self, method: str, path: str, body: object) -> Any:
        return self._transport_or_fail().send(method, path, None, body, None)

    def _transport_or_fail(self) -> AuthTransport:
        if self._transport is None:
            raise RuntimeError("these credentials were not attached to a transport")
        return self._transport

    def use(self, token: str) -> AuthSession:
        """Carries this token from now on, as a token given to the constructor does: nothing is known of when it
        ends, so it is sent until the API refuses it. What the session held before is dropped."""
        if not isinstance(token, str):
            raise TypeError("token must be a string")
        if not _HEADER_SAFE.fullmatch(token):
            raise ValueError("token must be a non-empty printable ASCII string")
        with self._lock:
            self._forget()
            self._token = token
            return self._snapshot()

    def _adopt(self, answer: Mapping[str, Any]) -> AuthSession:
        """Takes in what the API answered: a session to carry, or the token its second factor completes. An answer that
        carries neither leaves nothing to send: it is reported rather than kept."""
        read = read_session(answer)
        if read is None:
            self._forget()
            raise BitgenError(0, "session_not_opened")
        self._tfaPending = read.isTfaRequired
        self._token = read.token
        self._user = read.user
        self._startAt = read.startAt
        self._endAt = read.endAt
        self._rememberMe = read.rememberMe
        self._organizations = read.organizations
        length = _length_of(self._startAt, self._endAt)
        self._expiresAt = None if length is None else time.time() + length - _EARLY_RENEWAL
        return self._snapshot()

    def _forget(self) -> None:
        self._token = None
        self._user = None
        self._startAt = None
        self._endAt = None
        self._expiresAt = None
        self._rememberMe = False
        self._tfaPending = False
        self._organizations = None

    def _snapshot(self) -> AuthSession:
        return AuthSession(
            user=self._user,
            token=self._token or "",
            startAt=self._startAt,
            endAt=self._endAt,
            rememberMe=self._rememberMe,
            isTfaRequired=self._tfaPending,
            organizations=None if self._organizations is None else list(self._organizations),
        )


def _length_of(startAt: int | None, endAt: int | None) -> int | None:
    """How long the API gave the session, in seconds — `None` when its answer does not say"""
    if startAt is None or endAt is None or endAt <= startAt:
        return None
    return endAt - startAt


def read_session(answer: Mapping[str, Any]) -> AuthSession | None:
    """What a sign-in — or an activation that opens one — answered, read as a session. `None` when the answer
    carries no token to send: an activation that only confirms the account, or a malformed token."""
    session = _cast.obj(answer, "session")
    tfaPending = _cast.nullable_string(answer, "checker") == "tfa"
    token = _cast.nullable_string(answer, "token") if tfaPending else _cast.nullable_string(session, "accessToken")
    if token is None or not _HEADER_SAFE.fullmatch(token):
        return None
    return AuthSession(
        user=None if tfaPending else _cast.nullable_string(answer, "uuid"),
        token=token,
        startAt=None if tfaPending else _cast.nullable_int(session, "sessionStartAt"),
        endAt=None if tfaPending else _cast.nullable_int(session, "sessionEndAt"),
        rememberMe=not tfaPending and _cast.boolean(session, "rememberMe"),
        isTfaRequired=tfaPending,
        organizations=None if tfaPending else _cast.objects(answer, "organizations", UserOrganization.from_dict),
    )
