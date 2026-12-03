"""The model of the `auth` resource: the session of a user."""

from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True, slots=True)
class AuthSession:
    """The session the SDK holds, as `client.auth` answers it"""

    user: str | None
    """uuid of the user the session belongs to — `None` while the second factor is awaited"""
    token: str
    """The token sent on every call; while `isTfaRequired`, the one `tfa()` completes"""
    startAt: int | None
    """Epoch seconds — `None` while the second factor is awaited"""
    endAt: int | None
    """Epoch seconds: a week after `startAt` with `remember`, an hour otherwise — `None` while the second factor is
    awaited"""
    rememberMe: bool
    """Whether the session was opened for a week"""
    isTfaRequired: bool
    """`True` when the account carries a second factor and `tfa()` has not been called yet: no call is authenticated
    until then"""
