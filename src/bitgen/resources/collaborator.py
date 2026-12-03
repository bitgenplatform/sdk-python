"""The people of an organization and the roles they hold (`client.collaborator`)."""

from __future__ import annotations

from collections.abc import Sequence

from bitgen._http.client import HttpClient, Query
from bitgen._support import path, values
from bitgen.models import _cast
from bitgen.models.collaboration import (
    Collaboration,
    CollaborationLink,
    CollaborationRef,
    CollaborationRole,
    Collaborator,
    OrganizationRef,
    Person,
    UserOrganization,
)
from bitgen.models.customer import Created
from bitgen.models.organization import Organization, OrganizationListItem
from bitgen.page import Page


class CollaboratorResource:
    """A **collaboration** is the link between a person and an organization: it carries roles, someone responsible
    for them, a state, and sometimes the invitation that opened it. `list()` and `accounts()` answer the people with
    their links, the other methods work on one link at a time; a link in `CollaborationState.WAIT` is an invitation
    under way, and `client.invitation` is what answers it.

    Every method raises a `BitgenError` when the API answers an error or no HTTP answer is received; an invalid
    argument raises a `ValueError` (or a `TypeError`) before any request."""

    def __init__(self, http: HttpClient) -> None:
        self._http = http

    def list(
        self,
        *,
        offset: int | None = None,
        limit: int | None = None,
        includeClosed: bool | None = None,
        strict: bool | None = None,
        manager: str | None = None,
    ) -> Page[Collaborator]:
        """The collaborators reachable: the people who hold a role above the plain customer one. A signed-in person
        reads every organization they administer at once; `strict` bounds the answer to the scope of the client, and
        to what the caller may see in it."""
        answer = self._http.get("/user", self._filters(offset, limit, includeClosed, strict, manager))
        return Page.from_dict(_cast.answer(answer), Collaborator.from_dict)

    def accounts(
        self,
        *,
        offset: int | None = None,
        limit: int | None = None,
        includeClosed: bool | None = None,
        strict: bool | None = None,
        manager: str | None = None,
    ) -> Page[Person]:
        """Every person reachable, the customers of the organization included — same parameters as `list()`"""
        answer = self._http.get("/accounts", self._filters(offset, limit, includeClosed, strict, manager))
        return Page.from_dict(_cast.answer(answer), Person.from_dict)

    def collaborations(
        self, organization: OrganizationRef, *, offset: int | None = None, limit: int | None = None
    ) -> Page[Collaboration]:
        """The **active** links of one organization — neither the ones awaiting an answer, nor the revoked ones"""
        query = {"offset": values.optional_int(offset, "offset"), "limit": values.optional_int(limit, "limit")}
        answer = self._http.get(f"/organization/{_organization(organization)}/collaborations", query)
        return Page.from_dict(_cast.answer(answer), Collaboration.from_dict)

    def get(self, organization: OrganizationRef, collaboration: CollaborationRef) -> Collaboration:
        """One link, by uuid or by model. The rights are judged on the organization **of the link**, which the
        organization given is not compared to."""
        url = f"/organization/{_organization(organization)}/collaborations/{_collaboration(collaboration)}"
        return Collaboration.from_dict(_cast.answer(self._http.get(url)))

    def add(self, organization: OrganizationRef, collaborator: str, roles: Sequence[str]) -> Created:
        """Attaches a person to an organization. **The link is active at once, with nothing to accept**: invitations
        are opened by the creation of a customer on an account that already exists. On a link that already exists,
        exactly one role is accepted, and it is added to those in place."""
        body = {"collaborator": values.string(collaborator, "collaborator"), "roles": _roles(roles)}
        answer = self._http.post(f"/organization/{_organization(organization)}/collaborations", body)
        return Created.from_dict(_cast.answer(answer))

    def assign(
        self, organization: OrganizationRef, collaborator: str, *, role: str | None = None, manager: str | None = None
    ) -> Created:
        """Adds a role and names who is responsible, on a link that already exists — and brings back to life a link
        that was revoked. At least one of `role` and `manager` is needed."""
        body = _compact(
            {
                "collaborator": values.string(collaborator, "collaborator"),
                "role": values.optional_choice(role, CollaborationRole.VALUES, "role"),
                "manager": values.optional_string(manager, "manager"),
            }
        )
        answer = self._http.post(f"/organization/{_organization(organization)}/collaborations/assign", body)
        return Created.from_dict(_cast.answer(answer))

    def update(
        self,
        organization: OrganizationRef,
        collaboration: CollaborationRef,
        *,
        roles: Sequence[str] | None = None,
        manager: str | None = None,
    ) -> None:
        """Replaces the roles of a link, and who is responsible for it. At least one of the two is needed; `manager`
        takes the value `none` to detach whoever was."""
        body = _compact(
            {
                "roles": None if roles is None else _roles(roles),
                "manager": values.optional_string(manager, "manager"),
            }
        )
        url = f"/organization/{_organization(organization)}/collaborations/{_collaboration(collaboration)}"
        self._http.put(url, body)

    def remove(
        self, organization: OrganizationRef, collaboration: CollaborationRef, *, rebalanceTo: str | None = None
    ) -> None:
        """Revokes a link. When the person was responsible for others, `rebalanceTo` names who takes over."""
        url = f"/organization/{_organization(organization)}/collaborations/{_collaboration(collaboration)}"
        self._http.delete(url, _compact({"rebalanceTo": values.optional_string(rebalanceTo, "rebalanceTo")}))

    def removeRole(self, organization: OrganizationRef, collaboration: CollaborationRef, role: str) -> None:
        """Takes one role off the link. A role the link does not carry changes nothing, and **taking the last one
        revokes the link**."""
        segment = path.segment(values.ensure(role, CollaborationRole.VALUES, "role"), "role")
        link = f"/organization/{_organization(organization)}/collaborations/{_collaboration(collaboration)}"
        url = f"{link}/roles/{segment}"
        self._http.delete(url)

    @staticmethod
    def _filters(
        offset: int | None, limit: int | None, includeClosed: bool | None, strict: bool | None, manager: str | None
    ) -> Query:
        return {
            "offset": values.optional_int(offset, "offset"),
            "limit": values.optional_int(limit, "limit"),
            "includeClosed": values.optional_bool(includeClosed, "includeClosed"),
            "strict": values.optional_bool(strict, "strict"),
            "manager": values.optional_string(manager, "manager"),
        }


def _organization(organization: OrganizationRef) -> str:
    if isinstance(organization, str):
        uuid = organization
    elif isinstance(organization, Organization | OrganizationListItem | UserOrganization):
        uuid = organization.uuid
    else:
        raise TypeError(
            "organization must be a uuid string, or an Organization / OrganizationListItem / UserOrganization model"
        )
    if uuid.strip() == "":
        raise ValueError("organization must be a non-empty uuid, or a model with a non-empty uuid")
    return path.segment(uuid, "organization")


def _collaboration(collaboration: CollaborationRef) -> str:
    if isinstance(collaboration, str):
        uuid = collaboration
    elif isinstance(collaboration, Collaboration | CollaborationLink):
        uuid = collaboration.uuid
    else:
        raise TypeError("collaboration must be a uuid string, or a Collaboration / CollaborationLink model")
    if uuid.strip() == "":
        raise ValueError("collaboration must be a non-empty uuid, or a model with a non-empty uuid")
    return path.segment(uuid, "collaboration")


def _roles(roles: Sequence[str]) -> list[str]:
    """Every role given is one of the platform's, refused before any request otherwise"""
    if isinstance(roles, str) or not isinstance(roles, Sequence):
        raise TypeError("roles must be a sequence of strings")
    return [values.ensure(role, CollaborationRole.VALUES, "role") for role in roles]


def _compact(body: dict[str, object]) -> dict[str, object]:
    """The entries that were given: a `None` value — or an empty mapping — is not sent"""
    return {key: value for key, value in body.items() if value is not None and value != {}}
