"""The models of the `alert` resource: the compliance alerts of the organization."""

from __future__ import annotations

from collections.abc import Mapping
from dataclasses import dataclass
from typing import Any, Final

from bitgen._support.constants import ConstantsMeta
from bitgen.models import _cast
from bitgen.models.transaction import TransactionAlert


class AlertState(metaclass=ConstantsMeta):
    """The states of a compliance alert — `Alert.state` is a string; `OPEN`, `DECLARATED` and `CONFIRMED` are active
    and block the customer"""

    OPEN: Final = "OPEN"
    RESOLVED: Final = "RESOLVED"
    DISMISSED: Final = "DISMISSED"
    DECLARATED: Final = "DECLARATED"
    CONFIRMED: Final = "CONFIRMED"

    VALUES: Final[tuple[str, ...]] = (OPEN, RESOLVED, DISMISSED, DECLARATED, CONFIRMED)
    """Every value, in the order of the contract"""


class AlertSeverity(metaclass=ConstantsMeta):
    """The severities of a compliance alert — `Alert.severity` is a string"""

    SUCCESS: Final = "SUCCESS"
    WARNING: Final = "WARNING"
    CRITICAL: Final = "CRITICAL"

    VALUES: Final[tuple[str, ...]] = (SUCCESS, WARNING, CRITICAL)
    """Every value, in the order of the contract"""


class AlertType(metaclass=ConstantsMeta):
    """The types of a compliance alert — `Alert.type` is a string"""

    KYT: Final = "KYT"
    KYC_EXPIRE: Final = "KYC_EXPIRE"
    SUSPICIOUS_ACTIVITY: Final = "SUSPICIOUS_ACTIVITY"
    AML: Final = "AML"
    SANCTIONS: Final = "SANCTIONS"

    VALUES: Final[tuple[str, ...]] = (KYT, KYC_EXPIRE, SUSPICIOUS_ACTIVITY, AML, SANCTIONS)
    """Every value, in the order of the contract"""


@dataclass(frozen=True, slots=True)
class Alert:
    """A compliance alert of the organization (`client.alert.list()`): the alert of a transaction, and a risk profile —
    analysis data kept as the API gives it beyond the identified fields"""

    uuid: str
    state: str
    """One of `AlertState.VALUES`"""
    severity: str
    """One of `AlertSeverity.VALUES`"""
    type: str
    """One of `AlertType.VALUES`"""
    description: str
    confidence: float
    """Confidence of the analysis, 0 to 100"""
    recommendation: str | None
    """Suggested action"""
    factors: Any
    """The elements that weighed in the analysis"""
    sources: dict[str, Any]
    """The observations analysed"""
    history: Any
    """The actions taken on the alert"""
    incidentKey: str | None
    """Groups the alerts of a same incident"""
    createdAt: int
    updatedAt: int
    user: Any
    """The customer"""
    assignee: Any
    """The compliance officer"""
    organization: Any
    risk_profile: Any
    """The risk profile of the customer in the organization, `None` when none was computed"""

    @classmethod
    def from_dict(cls, data: Mapping[str, Any]) -> Alert:
        return cls(
            uuid=_cast.string(data, "uuid"),
            state=_cast.string(data, "state"),
            severity=_cast.string(data, "severity"),
            type=_cast.string(data, "type"),
            description=_cast.string(data, "description"),
            confidence=_cast.number(data, "confidence"),
            recommendation=_cast.nullable_string(data, "recommendation"),
            factors=_cast.raw(data, "factors"),
            sources=_cast.obj(data, "sources"),
            history=_cast.raw(data, "history"),
            incidentKey=_cast.nullable_string(data, "incidentKey"),
            createdAt=_cast.integer(data, "createdAt"),
            updatedAt=_cast.integer(data, "updatedAt"),
            user=_cast.raw(data, "user"),
            assignee=_cast.raw(data, "assignee"),
            organization=_cast.raw(data, "organization"),
            risk_profile=_cast.raw(data, "risk_profile"),
        )


@dataclass(frozen=True, slots=True)
class AlertContext:
    """What surrounds an alert (`AlertInspection.context`)"""

    events_count: int
    """The events journaled for the customer in the organization"""
    related_alerts_count: int
    """The alerts of the customer in the organization, this one included"""
    last_event_at: str | None
    """An ISO 8601 date — not epoch seconds — or `None`"""

    @classmethod
    def from_dict(cls, data: Mapping[str, Any]) -> AlertContext:
        return cls(
            events_count=_cast.integer(data, "events_count"),
            related_alerts_count=_cast.integer(data, "related_alerts_count"),
            last_event_at=_cast.nullable_string(data, "last_event_at"),
        )


@dataclass(frozen=True, slots=True)
class AlertInspection:
    """What a compliance officer reads before acting on an alert (`client.alert.inspect()`)"""

    alert: TransactionAlert
    user: dict[str, Any]
    """The customer as the API gives them, with `identity_state`, `age` (days since the account was created) and
    `risk_profile`"""
    context: AlertContext

    @classmethod
    def from_dict(cls, data: Mapping[str, Any]) -> AlertInspection:
        return cls(
            alert=TransactionAlert.from_dict(_cast.obj(data, "alert")),
            user=_cast.obj(data, "user"),
            context=AlertContext.from_dict(_cast.obj(data, "context")),
        )


AlertRef = str | Alert | TransactionAlert
"""An alert as accepted by every method expecting one: its uuid, or the model"""
