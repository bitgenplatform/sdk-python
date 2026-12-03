"""The verification of a person (KYC) or of a business (KYB) (`client.identity`)."""

from __future__ import annotations

from collections.abc import Mapping
from typing import Any

from bitgen._http.client import HttpClient
from bitgen._support import path, reference, values
from bitgen.models import _cast
from bitgen.models.customer import (
    Account,
    Created,
    Customer,
    Identity,
    IdentityMode,
    OrderUser,
    UserRef,
    UserSummary,
)
from bitgen.models.identity import IdentityRef, KybSurvey, KycSurvey

_USERS = (Created, Customer, Account, UserSummary, OrderUser)
_FILE_FIELDS = ("passport", "recto", "verso", "residency", "kbis", "status", "domiciliation", "rbe")
"""The fields of a document that carry a file"""
_SINGLE_FILE = ("residency", "kbis", "status", "domiciliation", "rbe")
"""The documents made of one file, carried by the field of their name"""
_FLAGS = ("european_residency", "ppe", "ppp")
"""The answers of the KYC questionnaire the API reads as true or false"""


class IdentityResource:
    """The questionnaire, the documents and the renewal take a key or a session; reading and reviewing a document is
    the work of the compliance of the organization, with a session only — a key is refused before any request.

    A file is given as the uuid of a person or one of their models — their KYC file — or as the uuid of a file or an
    `Identity` — a KYC file, or the KYB file of a business (`business[].identity`).

    Every method raises a `BitgenError` when the API answers an error or no HTTP answer is received; an invalid
    argument raises a `ValueError` (or a `TypeError`) before any request."""

    def __init__(self, http: HttpClient) -> None:
        self._http = http

    def survey(self, identity: IdentityRef, answers: KycSurvey | KybSurvey) -> str | None:
        """Answers the questionnaire of a file still `CREATED` or `IN_PROGRESS`. Answers the page of the verification
        provider to send the person to, or `None` when there is none: the documents are then sent with `upload()`."""
        if not isinstance(answers, Mapping):
            raise TypeError("answers must be a mapping: the questionnaire")
        for flag in _FLAGS:
            if flag in answers and not isinstance(answers[flag], bool):  # type: ignore[literal-required]
                raise TypeError(f"answers.{flag} must be True or False")
        answer = self._http.post(f"/identity/survey/{_target(identity)}", dict(answers))
        return _cast.nullable_string(_cast.as_object(answer), "url")

    def upload(self, identity: IdentityRef, document: Mapping[str, Any]) -> None:
        """Sends one document of a file — once every document is sent, the file awaits the decision of the compliance.
        `mode` names the document (`IdentityDocument`), a field of the same name carries its file — `documentType` and
        `passport`, or `recto` and `verso`, for `identity`. Each file is `{"data": <base64>, "extension": "pdf"}`."""
        _check_upload(document)
        self._http.post(f"/identity/documents/{_target(identity)}", dict(document))

    def renew(self, user: UserRef, mode: str) -> str:
        """Renews a file `VALIDATED` or `EXPIRED`. With a key, or by the compliance, the file starts again at once
        (`reset`) and the person is no longer verified; by the person themselves, only in the 30 days before it
        expires — otherwise the compliance is asked (`requested`). Answers one of `IdentityRenewal.VALUES`."""
        values.ensure(mode, IdentityMode.VALUES, "mode")
        segment = path.segment(reference.resolve(user, _USERS, "user"), "user")
        return _cast.string(_cast.answer(self._http.patch(f"/identity/renew/{segment}/{mode}")), "status")

    def document(self, identity: IdentityRef, document: str) -> list[str]:
        """The files of a document, in base64 — one, two for an identity card. Compliance of the organization, session
        only."""
        self._http.require_session("client.identity.document()")
        answer = self._http.get(f"{_documents(identity)}/{path.segment(document, 'document')}")
        return _cast.strings(_cast.answer(answer), "data")

    def validate(self, identity: IdentityRef, step: str, reason: str | None = None) -> None:
        """Validates a step `PENDING`; the file is validated with its last step. Compliance of the organization,
        session only."""
        self._http.require_session("client.identity.validate()")
        if reason is not None and not isinstance(reason, str):
            raise TypeError("reason must be a string")
        body = {"action": "validate"} if reason is None else {"action": "validate", "reason": reason}
        self._review(identity, step, body)

    def reject(self, identity: IdentityRef, step: str, reason: str) -> None:
        """Rejects a step — and with it the whole file, until the compliance asks for the step again. Session only."""
        self._http.require_session("client.identity.reject()")
        self._review(identity, step, {"action": "reject", "reason": _reason(reason)})

    def request(self, identity: IdentityRef, step: str, reason: str) -> None:
        """Asks for a step again: the person sends it anew, a rejected file is reopened. Session only."""
        self._http.require_session("client.identity.request()")
        self._review(identity, step, {"action": "request", "reason": _reason(reason)})

    def _review(self, identity: IdentityRef, step: str, body: dict[str, str]) -> None:
        self._http.patch(f"{_documents(identity)}/{path.segment(step, 'step')}", body)


def _target(identity: IdentityRef) -> str:
    return path.segment(reference.resolve(identity, (*_USERS, Identity), "identity"), "identity")


def _documents(identity: IdentityRef) -> str:
    return f"/identity/documents/{_target(identity)}"


def _reason(reason: object) -> str:
    if not isinstance(reason, str):
        raise TypeError("reason must be a non-empty string")
    if reason.strip() == "":
        raise ValueError("reason must be a non-empty string")
    return reason


def _text(document: Mapping[str, Any], key: str) -> str:
    value = document.get(key)
    if not isinstance(value, str):
        raise TypeError(f"document.{key} must be a non-empty string")
    if value.strip() == "":
        raise ValueError(f"document.{key} must be a non-empty string")
    return value


def _check_upload(document: object) -> None:
    """A file the API cannot read answers an error 500: every file is checked before the request"""
    if not isinstance(document, Mapping):
        raise TypeError("document must be a mapping: {mode, …} and its files")
    mode = _text(document, "mode")
    required: tuple[str, ...] = (mode,) if mode in _SINGLE_FILE else ()
    if mode == "identity":
        kind = _text(document, "documentType")
        required = {"passport": ("passport",), "id": ("recto", "verso")}.get(kind, ())
    for field in _FILE_FIELDS:
        if (field in document or field in required) and not _is_file(document.get(field)):
            raise TypeError(f"document.{field} must be a file: {{data, extension}}, data in base64")


def _is_file(file: object) -> bool:
    if not isinstance(file, Mapping):
        return False
    data, extension = file.get("data"), file.get("extension")
    return isinstance(data, str) and data.strip() != "" and isinstance(extension, str) and extension.strip() != ""
