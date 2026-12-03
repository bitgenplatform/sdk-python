"""People, hubs and organizations found from a few characters typed (`client.search`)."""

from __future__ import annotations

from collections.abc import Callable, Mapping
from typing import Any, TypeVar

from bitgen._http.client import HttpClient
from bitgen._support import path, values
from bitgen.models import _cast
from bitgen.models.collaboration import Person
from bitgen.models.organization import Organization, OrganizationHubBrief
from bitgen.models.search import CollaborationMatch, CustomerMatch, SearchMatch

T = TypeVar("T")


class SearchResource:
    """Each domain answers twice: suggestions (`SearchMatch`, a uuid and the text that names it), and the same search
    in detail. A search of a single character answers an empty list; at most five matches come per criterion, in no
    set order.

    Only the organization searches and `collaboratorsDetailed()` take an API key: the other methods need a session,
    and refuse a key before any request.

    Every method raises a `BitgenError` when the API answers an error or no HTTP answer is received; an invalid
    argument raises a `ValueError` (or a `TypeError`) before any request."""

    def __init__(self, http: HttpClient) -> None:
        self._http = http

    def customers(self, query: str) -> list[SearchMatch]:
        """Customers whose email holds the text"""
        self._http.require_session("client.search.customers()")
        return self._list("/bff/search/customer", query, SearchMatch.from_dict)

    def customersDetailed(self, query: str) -> list[CustomerMatch]:
        """Customers whose email or uuid holds the text, read in full"""
        self._http.require_session("client.search.customersDetailed()")
        return self._list("/bff/search/customer/grid", query, CustomerMatch.from_dict)

    def collaborators(self, query: str) -> list[SearchMatch]:
        """Collaborators whose email holds the text — one suggestion per person"""
        self._http.require_session("client.search.collaborators()")
        return self._list("/bff/search/collaborator", query, SearchMatch.from_dict)

    def collaboratorsDetailed(self, query: str) -> list[CollaborationMatch]:
        """The active links of the people whose email or uuid holds the text — one match per link, with an API key
        too"""
        return self._list("/bff/search/collaborator/grid", query, CollaborationMatch.from_dict)

    def accounts(self, query: str) -> list[SearchMatch]:
        """Every person whose email holds the text, customers and collaborators alike"""
        self._http.require_session("client.search.accounts()")
        return self._list("/bff/search/accounts", query, SearchMatch.from_dict)

    def accountsDetailed(self, query: str) -> list[Person]:
        """Every person whose email or uuid holds the text, read in full with the links they hold"""
        self._http.require_session("client.search.accountsDetailed()")
        return self._list("/bff/search/accounts/grid", query, Person.from_dict)

    def hubs(self, query: str) -> list[SearchMatch]:
        """The hubs of the caller whose name holds the text"""
        self._http.require_session("client.search.hubs()")
        return self._list("/bff/search/hub", query, SearchMatch.from_dict)

    def hubsDetailed(self, query: str) -> list[OrganizationHubBrief]:
        """The hubs of the caller whose name or uuid holds the text, read in full"""
        self._http.require_session("client.search.hubsDetailed()")
        return self._list("/bff/search/hub/grid", query, OrganizationHubBrief.from_dict)

    def organizations(self, query: str) -> list[SearchMatch]:
        """The organizations of the caller whose name holds the text — with an API key, its own organization only"""
        return self._list("/bff/search/organization", query, SearchMatch.from_dict)

    def organizationsDetailed(self, query: str) -> list[Organization]:
        """The organizations of the caller whose name, uuid, registration number or VAT number holds the text, read
        in full"""
        return self._list("/bff/search/organization/grid", query, Organization.from_dict)

    def findCustomer(self, value: str, by: str = "uuid") -> SearchMatch | None:
        """The customer whose uuid — or, with `by="login"`, whose email — is the value given; `None` when none is"""
        self._http.require_session("client.search.findCustomer()")
        return self._find("customer", value, by)

    def findCollaborator(self, value: str, by: str = "uuid") -> SearchMatch | None:
        """The collaborator whose uuid — or, with `by="login"`, whose email — is the value given; `None` when none
        is"""
        self._http.require_session("client.search.findCollaborator()")
        return self._find("collaborator", value, by)

    def findHub(self, value: str, by: str = "uuid") -> SearchMatch | None:
        """The hub of the caller whose uuid — or, with `by="name"`, whose name — is the value given; `None` when none
        is"""
        self._http.require_session("client.search.findHub()")
        return self._find("hub", value, by)

    def findOrganization(self, value: str, by: str = "uuid") -> SearchMatch | None:
        """The organization of the caller whose uuid, name, registration number or VAT number is the value given —
        `by` is one of `uuid`, `name`, `registrationNumber`, `vat`; `None` when none is"""
        return self._find("organization", value, by)

    def _list(self, url: str, query: str, item: Callable[[Mapping[str, Any]], T]) -> list[T]:
        answer = self._http.get(url, {"search": values.string(query, "query")})
        return [item(entry) for entry in _cast.answer_list(answer)]

    def _find(self, domain: str, value: str, by: str) -> SearchMatch | None:
        url = f"/bff/loadby/{domain}/{path.segment(value, 'value')}/{path.segment(by, 'by')}"
        answer = self._http.get(url)
        # the API answers an empty list, not an object, when nothing is found
        if answer == []:
            return None
        return SearchMatch.from_dict(_cast.answer(answer))
