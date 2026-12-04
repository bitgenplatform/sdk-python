"""The account of the signed-in person, and the public calls around a session (`client.account`)."""

from __future__ import annotations

from bitgen._http.auth import read_session
from bitgen._http.client import HttpClient
from bitgen._support import values
from bitgen.models import _cast
from bitgen.models.account import Me, TfaMode
from bitgen.models.auth import AuthSession
from bitgen.models.collaboration import Collaboration
from bitgen.models.customer import Created, Locale, Notifications
from bitgen.page import Page

_SECURITY_PATH = "/account/security/password"
_REGISTER_PATH = "/account/register"


class AccountResource:
    """What the signed-in person sees of themselves, what they may change, and the four public calls around a
    session — a forgotten password, signing up, activating. An account of someone else is read and written through
    `client.customer`.

    Everything but those four needs a session: a client built on an API key raises a `ValueError` before any request.
    Every method raises a `BitgenError` when the API answers an error or no HTTP answer is received; an invalid
    argument raises a `ValueError` (or a `TypeError`) before any request."""

    def __init__(self, http: HttpClient) -> None:
        self._http = http

    def get(self) -> Me:
        """The whole account: identity file, organizations with their links, settings, security, session in use. Goes
        with or without a scope: it is where a session carried from a token finds the organizations to choose from."""
        self._http.require_session("client.account.get()")
        return Me.from_dict(_cast.answer(self._http.request("GET", "/account", unscoped=True)))

    def update(
        self,
        *,
        theme: str | None = None,
        locale: str | None = None,
        notifications: Notifications | None = None,
        email: str | None = None,
        fin: str | None = None,
    ) -> None:
        """The settings of the account — a field left out keeps its value. Names, phone and address are not of this
        call: BITGEN leaves them to the compliance of the organization."""
        self._http.require_session("client.account.update()")
        action = _compact(
            {
                "theme": values.optional_string(theme, "theme"),
                "locale": values.optional_choice(locale, Locale.VALUES, "locale"),
            }
        )
        account = _compact({"email": values.optional_string(email, "email"), "fin": values.optional_string(fin, "fin")})
        body = _compact({"action": action or None, "notifications": notifications, "account": account or None})
        self._http.put("/account", body)

    def address(
        self,
        *,
        address: str | None = None,
        uuid: str | None = None,
        main: str | None = None,
        asDefault: bool | None = None,
    ) -> None:
        """The postal address of the account — BITGEN opens this one to the compliance of the organization. Three
        forms: `address` alone writes the first one, `uuid` with `address` rewrites that one (`asDefault` makes it
        the main address), `main` promotes an address already known."""
        self._http.require_session("client.account.address()")
        body = _compact(
            {
                "address": values.optional_string(address, "address"),
                "uuid": values.optional_string(uuid, "uuid"),
                "main": values.optional_string(main, "main"),
                "asDefault": values.optional_bool(asDefault, "asDefault"),
            }
        )
        self._http.put("/account/address", body)

    def password(self, oldPassword: str, password: str) -> None:
        """Changes the password, and **ends every session of the account** — the one that made the call included.
        Neither password ever appears in a `BitgenError`."""
        self._http.require_session("client.account.password()")
        body = {
            "oldPassword": values.string(oldPassword, "oldPassword"),
            "password": values.string(password, "password"),
        }
        self._http.put("/account/password", body, (oldPassword, password))

    def tfa(self, mode: str, code: str, secret: str | None = None) -> None:
        """Turns the second factor on with the secret just read, or off — the code of the authenticator either way.
        `mode` is `TfaMode.ENABLED` or `TfaMode.DISABLED`."""
        self._http.require_session("client.account.tfa()")
        body = _compact(
            {
                "mode": values.ensure(mode, TfaMode.VALUES, "mode"),
                "code": values.string(code, "code"),
                "secret": values.optional_string(secret, "secret"),
            }
        )
        self._http.put("/account/tfa", body, () if secret is None else (secret,))

    def phishing(self, phishing: str) -> None:
        """The anti-phishing sentence BITGEN repeats in its emails, so the person recognizes them"""
        self._http.require_session("client.account.phishing()")
        self._http.put("/account/phishing", {"phishing": values.string(phishing, "phishing")})

    def collaborations(self, *, includeRevoked: bool | None = None) -> Page[Collaboration]:
        """The active links of the person — the revoked ones with `includeRevoked`. Not paginated, and the links
        awaiting an answer are not here: they are in `get()`, among the organizations."""
        self._http.require_session("client.account.collaborations()")
        query = {"includeRevoked": values.optional_bool(includeRevoked, "includeRevoked")}
        answer = self._http.get("/account/collaborations", query)
        return Page.from_dict(_cast.answer(answer), Collaboration.from_dict)

    def close(self, *, rebalanceTo: str | None = None) -> None:
        """Closes the account — BITGEN keeps this call for its own administrators. `rebalanceTo` names who takes
        over the people this account was responsible for."""
        self._http.require_session("client.account.close()")
        self._http.delete("/account", _compact({"rebalanceTo": values.optional_string(rebalanceTo, "rebalanceTo")}))

    def requestPasswordReset(self, login: str) -> None:
        """Emails a person the link that lets them set a new password, good for fifteen minutes. **No credentials
        are sent**, and the answer is the same whether the account exists or not."""
        self._http.send("POST", _SECURITY_PATH, None, {"login": values.string(login, "login")}, {})

    def resetPassword(self, code: str, password: str) -> None:
        """Sets the new password with the code of that email. **No credentials are sent**, and every session of the
        account ends."""
        body = {"code": values.string(code, "code"), "password": values.string(password, "password")}
        self._http.send("PATCH", _SECURITY_PATH, None, body, {}, (password,))

    def register(self, login: str, password: str, *, referral: str | None = None, locale: str | None = None) -> Created:
        """Signs up an account of its own, which then activates itself with the code BITGEN emails it. **No
        credentials are sent**, and this is never how a customer of your organization is created — that is
        `client.customer.create()`."""
        body = _compact(
            {
                "login": values.string(login, "login"),
                "password": values.string(password, "password"),
                "referral": values.optional_string(referral, "referral"),
                "locale": values.optional_choice(locale, Locale.VALUES, "locale"),
            }
        )
        answer = self._http.send("POST", _REGISTER_PATH, None, body, {}, (password,))
        return Created.from_dict(_cast.answer(answer))

    def activate(
        self,
        *,
        code: str | None = None,
        hash: str | None = None,
        uuid: str | None = None,
        password: str | None = None,
    ) -> AuthSession | None:
        """Activates an account, or sets the password of one an organization created. **No credentials are sent.**
        Two forms: a `code` for an account that signed up on its own, and `uuid` with `hash` and `password` for an
        account an organization created. Activating also accepts the invitation of that organization.

        Answers the session the API opened — carry it with `client.auth.use()` — or `None` when BITGEN only
        confirmed the account, which happens for an account that may not sign in."""
        body = _compact(
            {
                "code": values.optional_string(code, "code"),
                "hash": values.optional_string(hash, "hash"),
                "uuid": values.optional_string(uuid, "uuid"),
                "password": values.optional_string(password, "password"),
            }
        )
        secrets = () if password is None else (password,)
        answer = self._http.send("PATCH", _REGISTER_PATH, None, body, {}, secrets)
        return read_session(_cast.answer(answer))


def _compact(body: dict[str, object]) -> dict[str, object]:
    """The entries that were given: a `None` value — or an empty mapping — is not sent"""
    return {key: value for key, value in body.items() if value is not None and value != {}}
