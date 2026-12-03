"""Invitations received and sent (`client.invitation`)."""

from __future__ import annotations

from bitgen._http.client import HttpClient
from bitgen._support import path, user_id
from bitgen.models import _cast
from bitgen.models.collaboration import (
    Collaboration,
    CollaborationLink,
    CollaborationRef,
    InvitationAction,
)
from bitgen.models.customer import Created, UserRef


class InvitationResource:
    """An invitation is opened when an organization attaches an account that **already exists**: the link waits,
    BITGEN emails the person, and they accept or decline. An account created from scratch has no invitation — it
    joins the organization by activating itself.

    These methods take the **link**, not the invitation: the `collaboration` of an organization of
    `client.account.get()`, or a `CollaborationState.WAIT` link of `client.collaborator.list()`.

    Every method raises a `BitgenError` when the API answers an error or no HTTP answer is received; an invalid
    argument raises a `ValueError` (or a `TypeError`) before any request."""

    def __init__(self, http: HttpClient) -> None:
        self._http = http

    def accept(self, collaboration: CollaborationRef) -> None:
        """Accepts one's own invitation: the link becomes active, **the invitation is destroyed**, and whoever is
        responsible for the person is emailed. Needs a session: an API key never answers an invitation."""
        self._http.require_session("client.invitation.accept()")
        self._http.patch(_path(collaboration), {"action": InvitationAction.ACCEPT})

    def decline(self, collaboration: CollaborationRef) -> None:
        """Declines one's own invitation: the link is revoked, the invitation destroyed, and nobody is emailed.
        Needs a session, like accepting."""
        self._http.require_session("client.invitation.decline()")
        self._http.patch(_path(collaboration), {"action": InvitationAction.DECLINE})

    def resend(self, collaboration: CollaborationRef) -> None:
        """Emails the invitation again to the person invited — open to whoever is responsible for the link and to
        the compliance of the organization"""
        self._http.post(f"{_path(collaboration)}/resend")

    def resendActivation(self, user: UserRef) -> Created:
        """Emails the **activation** link again, for an account the organization created and that never activated —
        the other half of the subject, for the accounts born without an invitation"""
        url = f"/customer/{path.segment(user_id.resolve(user), 'user')}/resend-activation"
        return Created.from_dict(_cast.answer(self._http.patch(url)))


def _path(collaboration: CollaborationRef) -> str:
    if isinstance(collaboration, str):
        uuid = collaboration
    elif isinstance(collaboration, Collaboration | CollaborationLink):
        uuid = collaboration.uuid
    else:
        raise TypeError("collaboration must be a uuid string, or a Collaboration / CollaborationLink model")
    if uuid.strip() == "":
        raise ValueError("collaboration must be a non-empty uuid, or a model with a non-empty uuid")
    return f"/invitation/{path.segment(uuid, 'collaboration')}"
