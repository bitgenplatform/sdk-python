"""The invoices of the organization (`client.invoice`)."""

from __future__ import annotations

from bitgen._http.client import HttpClient
from bitgen._support import path, reference, values
from bitgen.models import _cast
from bitgen.models.invoice import Invoice, InvoiceRef
from bitgen.page import Page


class InvoiceResource:
    """The invoices of the organization, with an API key or a session — creating, settling or sending one again is
    for BITGEN only. Every method raises a `BitgenError` when the API answers an error or no HTTP answer is received;
    an invalid argument raises a `ValueError` (or a `TypeError`) before any request."""

    def __init__(self, http: HttpClient) -> None:
        self._http = http

    def list(self, *, offset: int | None = None, limit: int | None = None) -> Page[Invoice]:
        """The invoices of the organization of the scope. With a session, what the person sees depends on their role:
        all of them from compliance administrator up, those of the customers below, their own for a customer."""
        query = {"offset": values.optional_int(offset, "offset"), "limit": values.optional_int(limit, "limit")}
        return Page.from_dict(_cast.answer(self._http.get("/invoice", query)), Invoice.from_dict)

    def download(self, invoice: InvoiceRef) -> str:
        """A link to the PDF of an invoice, valid 150 seconds: open it at once, never store it"""
        segment = path.segment(reference.resolve(invoice, Invoice, "invoice"), "invoice")
        return _cast.string(_cast.answer(self._http.get(f"/invoice/{segment}/download")), "url")
