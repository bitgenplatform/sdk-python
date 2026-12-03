"""The extensions of the BITGEN store, and the ones an organization installed (`client.extension`)."""

from __future__ import annotations

from typing import Any

from bitgen._http.client import HttpClient
from bitgen._support import path, reference
from bitgen.models import _cast
from bitgen.models.collaboration import OrganizationRef, UserOrganization
from bitgen.models.customer import Created
from bitgen.models.extension import Application, ApplicationRef, Extension, ExtensionRef, ScheduledEnding
from bitgen.models.organization import Organization, OrganizationListItem
from bitgen.page import Page


class ExtensionResource:
    """Reading the catalogue and the extensions installed takes an API key; asking for an extension and changing its
    course need a session, and refuse a key before any request. These calls cost money: a paid extension asked for
    is invoiced, and taking one up again may invoice a new period.

    Every method raises a `BitgenError` when the API answers an error or no HTTP answer is received; an invalid
    argument raises a `ValueError` (or a `TypeError`) before any request."""

    def __init__(self, http: HttpClient) -> None:
        self._http = http

    def list(self) -> Page[Extension]:
        """The catalogue — the disabled extensions are listed too"""
        return Page.from_dict(_cast.answer(self._http.get("/applications/extensions")), Extension.from_dict)

    def get(self, extension: ExtensionRef) -> Extension:
        """One extension of the catalogue, by uuid or by model"""
        segment = path.segment(reference.resolve(extension, Extension, "extension"), "extension")
        return Extension.from_dict(_cast.answer(self._http.get(f"/applications/extensions/{segment}")))

    def installed(self, organization: OrganizationRef | None = None) -> Page[Application]:
        """The extensions an organization installed — the scope of the client when none is given"""
        answer = self._http.get(f"/applications/{self._organization(organization)}/apps")
        return Page.from_dict(_cast.answer(answer), Application.from_dict)

    def request(self, extension: ExtensionRef, organization: OrganizationRef | None = None) -> Created:
        """Asks for an extension: a free one is active at once, a paid one waits in `PENDING` for its invoice to be
        paid and BITGEN to validate it. Answers the uuid of the installed application. Needs a session."""
        self._http.require_session("client.extension.request()")
        body = {"extension": reference.resolve(extension, Extension, "extension")}
        answer = self._http.post(f"/applications/{self._organization(organization)}/extension", body)
        return Created.from_dict(_cast.answer(answer))

    def activate(self, application: ApplicationRef) -> str | None:
        """Takes an application up again, or withdraws a pause or a cancellation still to come. Answers the state
        after taking it up — `ENABLED`, or `PENDING` while a new period awaits payment — and `None` when a scheduled
        end was withdrawn. Needs a session."""
        self._http.require_session("client.extension.activate()")
        answer = self._http.patch(f"{_application(application)}/activate")
        return _cast.nullable_string(_cast.as_object(answer), "state")

    def suspend(self, application: ApplicationRef) -> ScheduledEnding | None:
        """Pauses an application: at the end of the period paid when one runs (answered), at once otherwise
        (`None`). Needs a session."""
        self._http.require_session("client.extension.suspend()")
        return _ending(self._http.patch(f"{_application(application)}/suspend"))

    def cancel(self, application: ApplicationRef) -> ScheduledEnding | None:
        """Cancels an application: at the end of the period paid when one runs (answered), at once otherwise
        (`None`). Needs a session."""
        self._http.require_session("client.extension.cancel()")
        return _ending(self._http.patch(f"{_application(application)}/cancel"))

    def _organization(self, organization: OrganizationRef | None) -> str:
        if organization is None:
            return path.segment(self._http.scope, "organization")
        uuid = reference.resolve(organization, (Organization, OrganizationListItem, UserOrganization), "organization")
        return path.segment(uuid, "organization")


def _application(application: ApplicationRef) -> str:
    segment = path.segment(reference.resolve(application, Application, "application"), "application")
    return f"/applications/extensions/{segment}"


def _ending(answer: Any) -> ScheduledEnding | None:
    # the API answers an empty list when the end applied at once
    if answer == []:
        return None
    return ScheduledEnding.from_dict(_cast.answer(answer))
