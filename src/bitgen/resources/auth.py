"""The session of a user: sign-in, second factor, sign-out (`client.auth`)."""

from __future__ import annotations

from bitgen._http.client import HttpClient
from bitgen.models.auth import AuthSession


class AuthResource:
    """The session of a user (`client.auth`) — only with a login and a password, or a token, in the configuration;
    a client built on an API key has no session, and every method here raises a `ValueError`. Every method raises a
    `BitgenError` when the API answers an error or no HTTP answer is received."""

    def __init__(self, http: HttpClient) -> None:
        self._http = http

    def login(self) -> AuthSession:
        """Opens the session now and answers it — the first call of any resource does it on its own"""
        return self._http.session().signIn()

    def tfa(self, code: str) -> AuthSession:
        """Completes a sign-in the second factor held back, with the code of the authenticator of the user. An empty
        code, or no sign-in awaiting a second factor, raises a `ValueError` before any request."""
        if not isinstance(code, str):
            raise TypeError("code must be a non-empty string")
        if code.strip() == "":
            raise ValueError("code must be a non-empty string")
        return self._http.session().tfa(code)

    def use(self, token: str) -> AuthSession:
        """Carries a session opened elsewhere — the token of a sign-in kept in your own state, or the one
        `client.account.activate()` answered. What the client held is dropped."""
        return self._http.session().use(token)

    def logout(self) -> None:
        """Closes the session: the API forgets it, the SDK drops its token, and the next call opens another one"""
        self._http.session().logout()

    def session(self) -> AuthSession | None:
        """The session the SDK holds — its token, to keep elsewhere, and when it ends; `None` when it holds none"""
        return self._http.session().session()
