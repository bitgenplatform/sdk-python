"""The `invoice` resource against the fake transport: the page, the whole mapping of an invoice, the link to its PDF,
errors and refusals."""

from __future__ import annotations

import json
from dataclasses import asdict
from typing import Any

import pytest

from bitgen import BitgenError
from bitgen._http.auth import SessionCredentials
from bitgen._http.client import HttpClient
from bitgen.models import Invoice, InvoiceState
from bitgen.resources.invoice import InvoiceResource
from tests.fake_transport import FakeTransport

UUID = "8b2f4c6d-1e3a-4b5c-9d7e-0f1a2b3c4d5e"
TOKEN = "session-access-token"
LINK = "https://storage.example.com/invoices/invoice.pdf?signature=abc"

# A realistic `GET /invoice` item (contract § 11 duodecies), keys in the order the API sends them
INVOICE: dict[str, Any] = {
    "uuid": UUID,
    "updatedAt": 1777910170,
    "createdAt": 1777025970,
    "state": "PAID",
    "data": {
        "title": "Customer invoice",
        "emailTemplate": "Billing/Invoice/Business/Activation",
        "locale": "EN",
        "address": "1 rue de la Paix, 75002 Paris, France",
        "items": [
            {
                "label": "Subscription",
                "amount": 4200,
                "quantity": 1,
                "amountWithoutVat": 3500,
                "serviceCost": 0,
                "vat": 700,
            },
            {
                "label": "Service",
                "amount": 1174.8,
                "quantity": 2,
                "amountWithoutVat": 979,
                "serviceCost": 12.5,
                "vat": 0.63,
            },
        ],
        "invoice": {"date": "24/04/2026", "number": "BTGN-EXAMPLE0001", "payment": [{"mode": "sepa"}]},
        "customer": {"firstname": "Jane", "lastname": "Doe", "email": "jane@example.com"},
        "organization": {"name": "ACME", "number": "123456789", "vat": "FR00123456789"},
    },
    "amount": 6349.6,
    "somethingNew": True,
}


@pytest.fixture
def transport() -> FakeTransport:
    return FakeTransport()


@pytest.fixture
def invoices(transport: FakeTransport) -> InvoiceResource:
    return InvoiceResource(HttpClient(transport, "org-uuid", "k", "https://api.test", 1.0, "ua"))


def test_list_sends_the_page_and_maps_the_invoices_whole(invoices: InvoiceResource, transport: FakeTransport) -> None:
    transport.will_answer(200, json.dumps({"count": 3, "items": [INVOICE]}))
    page = invoices.list(offset=10, limit=50)
    assert (transport.last().method, transport.last().url) == ("GET", "https://api.test/invoice?offset=10&limit=50")
    assert page.count == 3
    invoice = page.items[0]
    assert isinstance(invoice, Invoice)
    assert invoice.state == InvoiceState.PAID
    assert asdict(invoice) == {
        "uuid": UUID,
        "state": "PAID",
        "amount": 6349.6,
        "data": {
            "title": "Customer invoice",
            "locale": "EN",
            "address": "1 rue de la Paix, 75002 Paris, France",
            "items": [
                {
                    "label": "Subscription",
                    "amount": 4200.0,
                    "quantity": 1,
                    "amountWithoutVat": 3500.0,
                    "serviceCost": 0.0,
                    "vat": 700.0,
                },
                {
                    "label": "Service",
                    "amount": 1174.8,
                    "quantity": 2,
                    "amountWithoutVat": 979.0,
                    "serviceCost": 12.5,
                    "vat": 0.63,
                },
            ],
            "invoice": {"date": "24/04/2026", "number": "BTGN-EXAMPLE0001", "payment": [{"mode": "sepa"}]},
            "customer": {"firstname": "Jane", "lastname": "Doe", "email": "jane@example.com"},
            "organization": {"name": "ACME", "number": "123456789", "vat": "FR00123456789"},
        },
        "createdAt": 1777025970,
        "updatedAt": 1777910170,
    }
    assert isinstance(invoice.data.items[0].amount, float)
    transport.will_answer(200, json.dumps({"count": 0, "items": []}))
    invoices.list()
    assert transport.last().url == "https://api.test/invoice"


def test_the_states_are_the_three_of_the_api() -> None:
    assert InvoiceState.VALUES == ("PENDING", "PAID", "CANCELLED")


def test_the_invoice_of_a_customer_has_no_organization(invoices: InvoiceResource, transport: FakeTransport) -> None:
    customer = json.loads(json.dumps(INVOICE))
    del customer["data"]["organization"]
    customer["state"] = "PENDING"
    transport.will_answer(200, json.dumps({"count": 1, "items": [customer]}))
    invoice = invoices.list().items[0]
    assert invoice.data.organization is None
    assert invoice.state == InvoiceState.PENDING
    assert invoice.data.customer.firstname == "Jane"


def test_download_answers_the_link_alone_with_a_key_or_a_session(
    invoices: InvoiceResource, transport: FakeTransport
) -> None:
    transport.will_answer(200, json.dumps({"url": LINK}))
    assert invoices.download(UUID) == LINK
    assert (transport.last().method, transport.last().url) == ("GET", f"https://api.test/invoice/{UUID}/download")
    transport.will_answer(200, json.dumps({"count": 1, "items": [INVOICE]}))
    invoice = invoices.list().items[0]
    credentials: Any = SessionCredentials(None, None, False, TOKEN)
    session = InvoiceResource(HttpClient(transport, "org-uuid", credentials, "https://api.test", 1.0, "ua"))
    transport.will_answer(200, json.dumps({"url": LINK}))
    assert session.download(invoice) == LINK
    assert transport.last().url == f"https://api.test/invoice/{UUID}/download"
    assert transport.last().headers["Authorization"] == f"Bearer {TOKEN}"
    transport.will_answer(200, json.dumps({"url": LINK}))
    invoices.download("a/b")
    assert transport.last().url == "https://api.test/invoice/a%2Fb/download"


@pytest.mark.parametrize(
    ("status", "code", "call"),
    [
        (404, "unknown_invoice", lambda invoices: invoices.download(UUID)),
        (403, "invalid_api_key", lambda invoices: invoices.download(UUID)),
        (403, "invoice_download_forbidden", lambda invoices: invoices.download(UUID)),
        (412, "invoice_pdf_not_compiled", lambda invoices: invoices.download(UUID)),
        (403, "forbidden_permission", lambda invoices: invoices.list()),
    ],
)
def test_api_errors_become_bitgen_errors(
    invoices: InvoiceResource, transport: FakeTransport, status: int, code: str, call: Any
) -> None:
    transport.will_answer(status, json.dumps({"error": True, "message": code, "code": status}))
    with pytest.raises(BitgenError) as caught:
        call(invoices)
    assert (caught.value.status, caught.value.code) == (status, code)


def test_invalid_arguments_are_refused_before_any_request(invoices: InvoiceResource, transport: FakeTransport) -> None:
    with pytest.raises(ValueError, match=r"^invoice must be a non-empty uuid, or a model with a non-empty uuid$"):
        invoices.download("  ")
    with pytest.raises(ValueError, match=r'^invoice must not be "\." or "\.\."$'):
        invoices.download("..")
    with pytest.raises(TypeError, match=r"^invoice must be a uuid string, or a Invoice model$"):
        invoices.download(42)  # type: ignore[arg-type]
    with pytest.raises(TypeError, match=r"^limit must be an integer$"):
        invoices.list(limit=True)
    with pytest.raises(TypeError, match=r"^offset must be an integer$"):
        invoices.list(offset="0")  # type: ignore[arg-type]
    assert transport.requests == []
