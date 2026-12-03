"""The compliance alerts of the organization (`client.alert`)."""

from __future__ import annotations

from bitgen._http.client import HttpClient
from bitgen._support import path, reference, user_id, values
from bitgen.models import _cast
from bitgen.models.alert import (
    Alert,
    AlertInspection,
    AlertRef,
    AlertSeverity,
    AlertState,
    AlertType,
)
from bitgen.models.customer import UserRef
from bitgen.models.transaction import TransactionAlert
from bitgen.page import Page

_TRACFIN_REF_LENGTH = 100
_TRACFIN_REF = f"tracfinRef must be a non-empty string of at most {_TRACFIN_REF_LENGTH} characters"


class AlertResource:
    """The compliance alerts of the organization. Listing takes an API key or a session; inspecting and acting on an
    alert take the session of its compliance — with real effects: an alert closed unblocks the customer, an escalation
    or a request emails, a report files a declaration. Every method raises a `BitgenError` when the API answers an
    error or no HTTP answer is received; an invalid argument raises a `ValueError` (or a `TypeError`) before any
    request."""

    def __init__(self, http: HttpClient) -> None:
        self._http = http

    def list(
        self,
        *,
        status: str | None = None,
        severity: str | None = None,
        type: str | None = None,
        user: UserRef | None = None,
        offset: int | None = None,
        limit: int | None = None,
    ) -> Page[Alert]:
        """The alerts of the organization of the scope, newest first, filtered; bots are left out. `status`
        `AlertState.OPEN` answers every active alert."""
        query = {
            "status": values.optional_choice(status, AlertState.VALUES, "status"),
            "severity": values.optional_choice(severity, AlertSeverity.VALUES, "severity"),
            "type": values.optional_choice(type, AlertType.VALUES, "type"),
            "user": None if user is None else user_id.resolve(user),
            "offset": values.optional_int(offset, "offset"),
            "limit": values.optional_int(limit, "limit"),
        }
        return Page.from_dict(_cast.answer(self._http.get("/alert", query)), Alert.from_dict)

    def inspect(self, alert: AlertRef) -> AlertInspection:
        """The alert, the customer and the context — for the compliance, with a session"""
        self._http.require_session("client.alert.inspect()")
        return AlertInspection.from_dict(_cast.answer(self._http.get(f"{_path(alert)}/inspect")))

    def proceed(self, alert: AlertRef, reason: str | None = None) -> None:
        """Closes an active alert (`RESOLVED`): the customer is unblocked"""
        self._act("proceed", alert, reason)

    def ignore(self, alert: AlertRef, reason: str | None = None) -> None:
        """Dismisses an alert still `OPEN` (`DISMISSED`): the customer is unblocked"""
        self._act("ignore", alert, reason)

    def escalate(self, alert: AlertRef, reason: str | None = None) -> None:
        """Hands the alert to a compliance administrator of the hierarchy, or to the owner — who is emailed"""
        self._act("escalate", alert, reason)

    def request(self, alert: AlertRef, reason: str | None = None) -> None:
        """Asks the hierarchy — compliance administrator, administrator, or the owner — for its opinion, by email"""
        self._act("request", alert, reason)

    def report(self, alert: AlertRef, reason: str | None = None) -> None:
        """Files a declaration to TRACFIN (`DECLARATED`): its document is produced and emailed to the person"""
        self._act("report", alert, reason)

    def confirmDeclaration(self, alert: AlertRef, tracfinRef: str) -> None:
        """Records the reference TRACFIN gave the declaration of the alert (`CONFIRMED`)"""
        self._http.require_session("client.alert.confirmDeclaration()")
        if not isinstance(tracfinRef, str):
            raise TypeError(_TRACFIN_REF)
        if tracfinRef.strip() == "" or len(tracfinRef) > _TRACFIN_REF_LENGTH:
            raise ValueError(_TRACFIN_REF)
        self._http.patch(f"{_path(alert)}/declaration", {"tracfinRef": tracfinRef})

    def _act(self, action: str, alert: AlertRef, reason: str | None) -> None:
        self._http.require_session(f"client.alert.{action}()")
        if reason is not None and not isinstance(reason, str):
            raise TypeError("reason must be a string")
        body = {"action": action} if reason is None else {"action": action, "reason": reason}
        self._http.patch(_path(alert), body)


def _path(alert: AlertRef) -> str:
    return "/alert/" + path.segment(reference.resolve(alert, (Alert, TransactionAlert), "alert"), "alert")
