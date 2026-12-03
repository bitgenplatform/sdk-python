"""`client.identity` against the fake transport (§ 11 decies): questionnaire, documents, renewal, review."""

from __future__ import annotations

import inspect
import json
import re
from collections.abc import Callable
from dataclasses import asdict
from typing import Any

import pytest

from bitgen import BitgenError
from bitgen._http.auth import SessionCredentials
from bitgen._http.client import HttpClient
from bitgen.models import (
    BusinessActivity,
    CryptoExperience,
    Customer,
    Identity,
    IdentityDocument,
    IdentityDocumentType,
    IdentityMode,
    IdentityRenewal,
    IdentityStep,
    IncomeSource,
    KycSurvey,
    NetIncome,
)
from bitgen.resources.identity import IdentityResource
from tests.fake_transport import FakeTransport

TOKEN = "0f1e2d3c4b5a69788796a5b4c3d2e1f0"
USER = "3c9e7a51-2b4d-4f6a-8e1c-5d7b9a0f2e48"
KYB = "8f2a6c4e-1d3b-4e5f-9a7c-0b2d4f6a8c1e"
OFFICER = "6a1d3f5b-7c9e-4b2a-8d0f-2e4c6a8b0d1f"
PNG = {"data": "iVBORw0KGgo=", "extension": "png"}
PDF = {"data": "JVBERi0xLjQ=", "extension": "pdf"}
KYC_ANSWERS: KycSurvey = {
    "source_income": IncomeSource.SALARY,
    "net_income": NetIncome.FROM_25000_TO_40000,
    "experience": CryptoExperience.NEVER,
    "ppe": False,
}
NEEDS_A_SESSION = "needs a session: give a login and a password, or a token, in the configuration"


@pytest.fixture
def transport() -> FakeTransport:
    return FakeTransport()


def _identity(transport: FakeTransport, *, signed_in: bool) -> IdentityResource:
    credentials: Any = SessionCredentials(None, None, False, TOKEN) if signed_in else "a-long-api-key"
    return IdentityResource(HttpClient(transport, "org-uuid", credentials, "https://api.test", 1.0, "ua"))


@pytest.fixture
def keyed(transport: FakeTransport) -> IdentityResource:
    return _identity(transport, signed_in=False)


@pytest.fixture
def signed(transport: FakeTransport) -> IdentityResource:
    return _identity(transport, signed_in=True)


def _exact(message: str) -> str:
    return f"^{re.escape(message)}$"


def _body(transport: FakeTransport) -> Any:
    sent = transport.last().body
    return json.loads(sent) if sent else None


def test_the_constants_of_the_questionnaire_and_of_the_documents() -> None:
    assert IdentityDocument.VALUES == ("identity", "residency", "kbis", "status", "domiciliation", "rbe")
    assert IdentityDocumentType.VALUES == ("passport", "id")
    assert IdentityRenewal.VALUES == ("reset", "requested")
    assert IncomeSource.VALUES == (
        "salary",
        "self_employed",
        "rental_income",
        "investments",
        "pension",
        "inheritance",
        "social_benefits",
        "other",
    )
    assert NetIncome.VALUES == (
        "under_15000",
        "from_15000_to_25000",
        "from_25000_to_40000",
        "from_40000_to_60000",
        "from_60000_to_100000",
        "over_100000",
    )
    assert CryptoExperience.VALUES == ("never", "less_than_1_year", "from_1_to_3_years", "over_3_years")
    assert len(BusinessActivity.VALUES) == 25
    assert BusinessActivity.VALUES[:3] == ("none", "lawyers", "real_estate")
    assert BusinessActivity.VALUES[-1] == "ngos_and_associations"


def test_survey_sends_the_answers_as_given_and_answers_the_page_of_the_provider(
    transport: FakeTransport, keyed: IdentityResource, signed: IdentityResource
) -> None:
    transport.will_answer(201, json.dumps({"url": "https://verify.example.com/session/1"}))
    assert keyed.survey(USER, KYC_ANSWERS) == "https://verify.example.com/session/1"
    assert transport.last().method == "POST"
    assert transport.last().url == f"https://api.test/identity/survey/{USER}"
    assert _body(transport) == KYC_ANSWERS
    assert transport.last().headers["Api-key"] == "a-long-api-key"

    # a KYB file by the model of the file, no page: None
    kyb = Identity.from_dict({"uuid": KYB, "state": "CREATED", "mode": "KYB", "data": {}, "form": {}})
    transport.will_answer(201, json.dumps({"url": None}))
    assert signed.survey(kyb, {"activity": BusinessActivity.NONE}) is None
    assert transport.last().url == f"https://api.test/identity/survey/{KYB}"
    assert _body(transport) == {"activity": "none"}

    transport.will_answer(423, json.dumps({"error": True, "message": "identity_blocked", "code": 423}))
    with pytest.raises(BitgenError) as error:
        keyed.survey(USER, KYC_ANSWERS)
    assert (error.value.status, error.value.code) == (423, "identity_blocked")


@pytest.mark.parametrize("flag", ["european_residency", "ppe", "ppp"])
@pytest.mark.parametrize("bad", ["false", 0, 1, None])
def test_survey_refuses_a_yes_or_no_answer_that_is_not_a_boolean(
    transport: FakeTransport, keyed: IdentityResource, flag: str, bad: object
) -> None:
    # the API reads "false" as true: a person would be declared politically exposed
    with pytest.raises(TypeError, match=_exact(f"answers.{flag} must be True or False")):
        answers: Any = {**KYC_ANSWERS, flag: bad}
        keyed.survey(USER, answers)
    assert transport.requests == []


def test_survey_refuses_answers_that_are_not_a_mapping_and_sends_booleans(
    transport: FakeTransport, keyed: IdentityResource
) -> None:
    bad: object
    for bad in (None, [], "salary"):
        with pytest.raises(TypeError, match=_exact("answers must be a mapping: the questionnaire")):
            keyed.survey(USER, bad)  # type: ignore[arg-type]
    assert transport.requests == []
    transport.will_answer(201, json.dumps({"url": None}))
    keyed.survey(USER, {**KYC_ANSWERS, "european_residency": True, "ppp": True})
    assert _body(transport) == {**KYC_ANSWERS, "european_residency": True, "ppp": True}


@pytest.mark.parametrize(
    ("identity", "document"),
    [
        (USER, {"mode": IdentityDocument.IDENTITY, "documentType": IdentityDocumentType.PASSPORT, "passport": PNG}),
        (
            USER,
            {"mode": IdentityDocument.IDENTITY, "documentType": IdentityDocumentType.ID, "recto": PNG, "verso": PNG},
        ),
        (USER, {"mode": IdentityDocument.RESIDENCY, "residency": PDF}),
        (KYB, {"mode": IdentityDocument.KBIS, "kbis": PDF}),
        (KYB, {"mode": IdentityDocument.STATUS, "status": PDF}),
        (KYB, {"mode": IdentityDocument.DOMICILIATION, "domiciliation": PDF}),
        (KYB, {"mode": IdentityDocument.RBE, "rbe": PDF}),
        # what the API judges goes through: an unknown document or type, the content and the extension
        (USER, {"mode": "selfie"}),
        (USER, {"mode": "identity", "documentType": "driving_licence"}),
        (USER, {"mode": "residency", "residency": {"data": "not base64!", "extension": "exe"}}),
    ],
)
def test_upload_sends_the_document_as_given(
    transport: FakeTransport, keyed: IdentityResource, identity: str, document: dict[str, Any]
) -> None:
    transport.will_answer(201, "[]")
    assert keyed.upload(identity, document) is None  # type: ignore[func-returns-value]
    assert transport.last().method == "POST"
    assert transport.last().url == f"https://api.test/identity/documents/{identity}"
    assert _body(transport) == document


FILE = "must be a file: {data, extension}, data in base64"


@pytest.mark.parametrize(
    ("document", "error", "message"),
    [
        (None, TypeError, "document must be a mapping: {mode, …} and its files"),
        ([], TypeError, "document must be a mapping: {mode, …} and its files"),
        ({"residency": PDF}, TypeError, "document.mode must be a non-empty string"),
        ({"mode": 12, "residency": PDF}, TypeError, "document.mode must be a non-empty string"),
        ({"mode": " ", "residency": PDF}, ValueError, "document.mode must be a non-empty string"),
        ({"mode": "identity", "passport": PNG}, TypeError, "document.documentType must be a non-empty string"),
        ({"mode": "identity", "documentType": ""}, ValueError, "document.documentType must be a non-empty string"),
        ({"mode": "identity", "documentType": "passport"}, TypeError, f"document.passport {FILE}"),
        (
            {"mode": "identity", "documentType": "passport", "passport": "iVBORw0KGgo="},
            TypeError,
            f"document.passport {FILE}",
        ),
        ({"mode": "identity", "documentType": "id", "recto": PNG}, TypeError, f"document.verso {FILE}"),
        ({"mode": "identity", "documentType": "id", "verso": PNG}, TypeError, f"document.recto {FILE}"),
        ({"mode": "residency", "residency": True}, TypeError, f"document.residency {FILE}"),
        ({"mode": "residency", "residency": {"data": "", "extension": "pdf"}}, TypeError, f"document.residency {FILE}"),
        ({"mode": "residency", "residency": {"data": "JVBERi0xLjQ="}}, TypeError, f"document.residency {FILE}"),
        (
            {"mode": "residency", "residency": {"data": "JVBERi0xLjQ=", "extension": 7}},
            TypeError,
            f"document.residency {FILE}",
        ),
        ({"mode": "residency"}, TypeError, f"document.residency {FILE}"),
        ({"mode": "kbis"}, TypeError, f"document.kbis {FILE}"),
        ({"mode": "status"}, TypeError, f"document.status {FILE}"),
        ({"mode": "domiciliation"}, TypeError, f"document.domiciliation {FILE}"),
        ({"mode": "rbe"}, TypeError, f"document.rbe {FILE}"),
        ({"mode": "status", "status": [PDF]}, TypeError, f"document.status {FILE}"),
        ({"mode": "domiciliation", "domiciliation": None}, TypeError, f"document.domiciliation {FILE}"),
        ({"mode": "rbe", "rbe": {"data": " ", "extension": "pdf"}}, TypeError, f"document.rbe {FILE}"),
        ({"mode": "rbe", "rbe": {"data": "JVBERi0xLjQ=", "extension": " "}}, TypeError, f"document.rbe {FILE}"),
        # a file sent beside the one of the document is checked too
        ({"mode": "kbis", "kbis": PDF, "rbe": "x"}, TypeError, f"document.rbe {FILE}"),
    ],
)
def test_upload_refuses_a_file_the_api_could_not_read_before_any_request(
    transport: FakeTransport, keyed: IdentityResource, document: Any, error: type[Exception], message: str
) -> None:
    with pytest.raises(error) as raised:
        keyed.upload(USER, document)
    assert str(raised.value) == message
    assert transport.requests == []


def test_renew_answers_what_was_done(
    transport: FakeTransport, keyed: IdentityResource, signed: IdentityResource
) -> None:
    transport.will_answer(200, json.dumps({"status": "reset"}))
    assert keyed.renew(USER, IdentityMode.KYC) == IdentityRenewal.RESET
    assert transport.last().method == "PATCH"
    assert transport.last().url == f"https://api.test/identity/renew/{USER}/KYC"

    transport.will_answer(200, json.dumps({"status": "requested"}))
    assert signed.renew(Customer.from_dict({"uuid": USER}), IdentityMode.KYB) == IdentityRenewal.REQUESTED
    assert transport.last().url == f"https://api.test/identity/renew/{USER}/KYB"

    for bad in ("kyc", "KYX", ""):
        with pytest.raises(ValueError, match=_exact("mode must be KYC or KYB")):
            keyed.renew(USER, bad)
    with pytest.raises(TypeError, match=_exact("mode must be a string, one of KYC or KYB")):
        keyed.renew(USER, None)  # type: ignore[arg-type]
    with pytest.raises(ValueError, match=_exact("user must be a non-empty uuid, or a model with a non-empty uuid")):
        keyed.renew(" ", "KYC")
    assert len(transport.requests) == 2


def test_document_answers_the_files_in_base64(transport: FakeTransport, signed: IdentityResource) -> None:
    transport.will_answer(200, json.dumps({"data": ["cmVjdG8=", "dmVyc28="]}))
    assert signed.document(USER, IdentityDocument.IDENTITY) == ["cmVjdG8=", "dmVyc28="]
    assert transport.last().method == "GET"
    assert transport.last().url == f"https://api.test/identity/documents/{USER}/identity"
    assert transport.last().headers["Authorization"] == f"Bearer {TOKEN}"


@pytest.mark.parametrize(
    ("name", "args", "body"),
    [
        ("validate", (USER, "identity"), {"action": "validate"}),
        ("validate", (USER, "identity", "checked by hand"), {"action": "validate", "reason": "checked by hand"}),
        ("validate", (USER, "identity", ""), {"action": "validate", "reason": ""}),
        ("reject", (USER, "identity", "expired passport"), {"action": "reject", "reason": "expired passport"}),
        (
            "request",
            (KYB, "kbis", "older than three months"),
            {"action": "request", "reason": "older than three months"},
        ),
    ],
)
def test_the_review_sends_the_action_and_its_reason(
    transport: FakeTransport, signed: IdentityResource, name: str, args: tuple[str, ...], body: dict[str, str]
) -> None:
    transport.will_answer(200, "[]")
    assert getattr(signed, name)(*args) is None
    assert transport.last().method == "PATCH"
    assert transport.last().url == f"https://api.test/identity/documents/{args[0]}/{args[1]}"
    assert _body(transport) == body


@pytest.mark.parametrize("name", ["reject", "request"])
def test_reject_and_request_need_a_reason(transport: FakeTransport, signed: IdentityResource, name: str) -> None:
    for bad in ("", "   "):
        with pytest.raises(ValueError, match=_exact("reason must be a non-empty string")):
            getattr(signed, name)(USER, "identity", bad)
    for wrong in (None, 12):
        with pytest.raises(TypeError, match=_exact("reason must be a non-empty string")):
            getattr(signed, name)(USER, "identity", wrong)
    assert transport.requests == []


def test_validate_takes_a_string_reason(transport: FakeTransport, signed: IdentityResource) -> None:
    for bad in (12, {"text": "x"}):
        with pytest.raises(TypeError, match=_exact("reason must be a string")):
            signed.validate(USER, "identity", bad)  # type: ignore[arg-type]
    assert transport.requests == []


SESSION_ONLY = ["document", "validate", "reject", "request"]
WITH_A_KEY = ["survey", "upload", "renew"]


@pytest.mark.parametrize("name", SESSION_ONLY)
def test_reading_and_reviewing_need_a_session(transport: FakeTransport, keyed: IdentityResource, name: str) -> None:
    args = (USER, "identity") if name == "document" else (USER, "identity", "a reason")
    with pytest.raises(ValueError, match=_exact(f"client.identity.{name}() {NEEDS_A_SESSION}")):
        getattr(keyed, name)(*args)
    assert transport.requests == []


def test_the_questionnaire_the_documents_and_the_renewal_take_a_session_too(
    transport: FakeTransport, signed: IdentityResource
) -> None:
    transport.will_answer(201, json.dumps({"url": None}))
    signed.survey(USER, KYC_ANSWERS)
    assert transport.last().headers["Authorization"] == f"Bearer {TOKEN}"
    transport.will_answer(201, "[]")
    signed.upload(USER, {"mode": "residency", "residency": PDF})
    assert transport.last().headers["Authorization"] == f"Bearer {TOKEN}"
    transport.will_answer(200, json.dumps({"status": "reset"}))
    signed.renew(USER, "KYC")
    assert transport.last().headers["Authorization"] == f"Bearer {TOKEN}"


def test_every_method_is_in_one_of_the_two_lists() -> None:
    methods = [name for name, _ in inspect.getmembers(IdentityResource, inspect.isfunction) if not name.startswith("_")]
    assert sorted(methods) == sorted(SESSION_ONLY + WITH_A_KEY)


def test_identifiers_are_encoded_as_path_segments(transport: FakeTransport, signed: IdentityResource) -> None:
    transport.will_answer(201, json.dumps({"url": None}))
    signed.survey("a/b", {"activity": "none"})
    assert transport.last().url == "https://api.test/identity/survey/a%2Fb"
    transport.will_answer(201, "[]")
    signed.upload("a?b", {"mode": "rbe", "rbe": PDF})
    assert transport.last().url == "https://api.test/identity/documents/a%3Fb"
    transport.will_answer(200, json.dumps({"status": "reset"}))
    signed.renew("a/b", "KYC")
    assert transport.last().url == "https://api.test/identity/renew/a%2Fb/KYC"
    transport.will_answer(200, json.dumps({"data": []}))
    signed.document("a/b", "x/y")
    assert transport.last().url == "https://api.test/identity/documents/a%2Fb/x%2Fy"
    transport.will_answer(200, "[]")
    signed.validate("a/b", "x/y")
    assert transport.last().url == "https://api.test/identity/documents/a%2Fb/x%2Fy"

    sent = len(transport.requests)
    calls: list[Callable[[str], object]] = [
        lambda value: signed.survey(value, {"activity": "none"}),
        lambda value: signed.upload(value, {"mode": "rbe", "rbe": PDF}),
        lambda value: signed.renew(value, "KYC"),
        lambda value: signed.document(USER, value),
        lambda value: signed.reject(USER, value, "a reason"),
        lambda value: signed.document(value, "kbis"),
    ]
    for bad in ("", ".", ".."):
        for call in calls:
            with pytest.raises(ValueError):
                call(bad)
    with pytest.raises(ValueError, match=_exact("identity must be a non-empty uuid, or a model with a non-empty uuid")):
        signed.survey(" ", {"activity": "none"})
    with pytest.raises(ValueError, match=_exact('document must not be "." or ".."')):
        signed.document(USER, "..")
    with pytest.raises(ValueError, match=_exact("step must be a non-empty string")):
        signed.validate(USER, "")
    with pytest.raises(TypeError, match=f"^{re.escape('identity must be a uuid string, or a ')}"):
        signed.survey(12, {"activity": "none"})  # type: ignore[arg-type]
    assert len(transport.requests) == sent


def test_a_step_carries_the_chosen_document_and_the_decisions_taken() -> None:
    step = IdentityStep.from_dict(
        {
            "status": "IN_PROGRESS",
            "submittedAt": 1796154520,
            "selected": "passport",
            "attempts": 2,
            "history": [
                {"action": "reject", "reason": "blurred", "at": 1796154521, "by": OFFICER},
                {"action": "request", "reason": "send it again", "at": 1796154522, "by": OFFICER, "extra": True},
                "not an object",
            ],
        }
    )
    # field for field, written by hand — `attempts` and `extra` must not appear
    assert asdict(step) == {
        "status": "IN_PROGRESS",
        "submittedAt": 1796154520,
        "selected": "passport",
        "history": [
            {"action": "reject", "reason": "blurred", "at": 1796154521, "by": OFFICER},
            {"action": "request", "reason": "send it again", "at": 1796154522, "by": OFFICER},
        ],
    }
    # a step never reviewed: no choice, no decision
    assert asdict(IdentityStep.from_dict({"status": "CREATED", "submittedAt": None})) == {
        "status": "CREATED",
        "submittedAt": None,
        "selected": None,
        "history": [],
    }
    validated = IdentityStep.from_dict(
        {
            "status": "VALIDATED",
            "submittedAt": 1,
            "history": [{"action": "validate", "reason": None, "at": 2, "by": "x"}],
        }
    )
    assert [review.reason for review in validated.history] == [None]


def test_a_step_built_as_before_still_works() -> None:
    # the two fields added come last, with a default: an integrator who builds a step keeps working
    step = IdentityStep(status="PENDING", submittedAt=1796154520)
    assert step.selected is None
    assert step.history == []
    assert IdentityStep(status="PENDING", submittedAt=None).history is not step.history
