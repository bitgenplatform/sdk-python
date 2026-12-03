"""The models of the `invoice` resource: the invoices of the organization."""

from __future__ import annotations

from collections.abc import Mapping
from dataclasses import dataclass
from typing import Any, Final

from bitgen._support.constants import ConstantsMeta
from bitgen.models import _cast


class InvoiceState(metaclass=ConstantsMeta):
    """The states of an invoice — `Invoice.state` is a string: `PENDING` until it is paid; `CANCELLED` by BITGEN"""

    PENDING: Final = "PENDING"
    PAID: Final = "PAID"
    CANCELLED: Final = "CANCELLED"

    VALUES: Final[tuple[str, ...]] = (PENDING, PAID, CANCELLED)
    """Every value, in the order of the contract"""


@dataclass(frozen=True, slots=True)
class InvoiceLine:
    """One line of an invoice — amounts in euros, for one unit: the total adds `amount` times `quantity`, or
    `amountWithoutVat` times `quantity` on a line with a service fee"""

    label: str
    amount: float
    """One unit: its price with VAT — or, on a line with a service fee, its price less the fee"""
    quantity: int
    amountWithoutVat: float
    serviceCost: float
    """The part that is a service fee, `0.0` when there is none"""
    vat: float

    @classmethod
    def from_dict(cls, data: Mapping[str, Any]) -> InvoiceLine:
        return cls(
            label=_cast.string(data, "label"),
            amount=_cast.number(data, "amount"),
            quantity=_cast.integer(data, "quantity"),
            amountWithoutVat=_cast.number(data, "amountWithoutVat"),
            serviceCost=_cast.number(data, "serviceCost"),
            vat=_cast.number(data, "vat"),
        )


@dataclass(frozen=True, slots=True)
class InvoicePayment:
    """A way an invoice is paid"""

    mode: str
    """`sepa`…"""

    @classmethod
    def from_dict(cls, data: Mapping[str, Any]) -> InvoicePayment:
        return cls(mode=_cast.string(data, "mode"))


@dataclass(frozen=True, slots=True)
class InvoiceDetails:
    """The date and the number an invoice is printed with"""

    date: str
    """`dd/mm/yyyy`"""
    number: str
    payment: list[InvoicePayment]

    @classmethod
    def from_dict(cls, data: Mapping[str, Any]) -> InvoiceDetails:
        return cls(
            date=_cast.string(data, "date"),
            number=_cast.string(data, "number"),
            payment=_cast.objects(data, "payment", InvoicePayment.from_dict),
        )


@dataclass(frozen=True, slots=True)
class InvoiceCustomer:
    """The person an invoice is addressed to — for an organization, its owner"""

    firstname: str
    lastname: str
    email: str

    @classmethod
    def from_dict(cls, data: Mapping[str, Any]) -> InvoiceCustomer:
        return cls(
            firstname=_cast.string(data, "firstname"),
            lastname=_cast.string(data, "lastname"),
            email=_cast.string(data, "email"),
        )


@dataclass(frozen=True, slots=True)
class InvoiceOrganization:
    """The organization an invoice is addressed to"""

    name: str
    number: str
    """Its registration number"""
    vat: str
    """Its VAT number"""

    @classmethod
    def from_dict(cls, data: Mapping[str, Any]) -> InvoiceOrganization:
        return cls(name=_cast.string(data, "name"), number=_cast.string(data, "number"), vat=_cast.string(data, "vat"))


@dataclass(frozen=True, slots=True)
class InvoiceData:
    """What an invoice is printed with"""

    title: str
    """The title of the document, in the language of the invoice"""
    locale: str
    """`FR` or `EN`"""
    address: str
    """The billing address, on one line"""
    items: list[InvoiceLine]
    invoice: InvoiceDetails
    customer: InvoiceCustomer
    organization: InvoiceOrganization | None
    """`None` on the invoice of a customer"""

    @classmethod
    def from_dict(cls, data: Mapping[str, Any]) -> InvoiceData:
        organization = _cast.nullable_obj(data, "organization")
        return cls(
            title=_cast.string(data, "title"),
            locale=_cast.string(data, "locale"),
            address=_cast.string(data, "address"),
            items=_cast.objects(data, "items", InvoiceLine.from_dict),
            invoice=InvoiceDetails.from_dict(_cast.obj(data, "invoice")),
            customer=InvoiceCustomer.from_dict(_cast.obj(data, "customer")),
            organization=None if organization is None else InvoiceOrganization.from_dict(organization),
        )


@dataclass(frozen=True, slots=True)
class Invoice:
    """An invoice of the organization (`client.invoice.list()`)"""

    uuid: str
    state: str
    """One of `InvoiceState.VALUES`"""
    amount: float
    """The total to pay, in euros"""
    data: InvoiceData
    createdAt: int
    """Epoch seconds"""
    updatedAt: int
    """Epoch seconds"""

    @classmethod
    def from_dict(cls, data: Mapping[str, Any]) -> Invoice:
        return cls(
            uuid=_cast.string(data, "uuid"),
            state=_cast.string(data, "state"),
            amount=_cast.number(data, "amount"),
            data=InvoiceData.from_dict(_cast.obj(data, "data")),
            createdAt=_cast.integer(data, "createdAt"),
            updatedAt=_cast.integer(data, "updatedAt"),
        )


InvoiceRef = str | Invoice
"""An invoice as accepted by every method expecting one: its uuid, or the model"""
