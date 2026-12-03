"""The figures of a home screen (`client.dashboard`)."""

from __future__ import annotations

from bitgen._http.client import HttpClient
from bitgen._support import path, reference
from bitgen.models import _cast
from bitgen.models.customer import Account, Created, Customer, OrderUser, UserRef, UserSummary
from bitgen.models.dashboard import CustomerDashboard, OrganizationDashboard


class DashboardResource:
    """The dashboard of an organization and the one of a customer. Both take an API key or a session.

    Every method raises a `BitgenError` when the API answers an error or no HTTP answer is received; an invalid
    argument raises a `ValueError` (or a `TypeError`) before any request."""

    def __init__(self, http: HttpClient) -> None:
        self._http = http

    def organization(self) -> OrganizationDashboard | CustomerDashboard:
        """The dashboard of the organization of the scope — of the customers the caller sees in it. A signed-in customer
        — below the employee role — receives their own dashboard instead: a `CustomerDashboard`."""
        answer = _cast.answer(self._http.get("/crypto/overview"))
        if "accounts" in answer:
            return CustomerDashboard.from_dict(answer)
        return OrganizationDashboard.from_dict(answer)

    def customer(self, user: UserRef) -> CustomerDashboard:
        """The dashboard of one customer of the organization"""
        uuid = reference.resolve(user, (Created, Customer, Account, UserSummary, OrderUser), "user")
        return CustomerDashboard.from_dict(
            _cast.answer(self._http.get(f"/crypto/overview/{path.segment(uuid, 'user')}"))
        )
