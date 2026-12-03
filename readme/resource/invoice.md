# Invoices

The invoices of your organization — those BITGEN addresses to it, for its subscription and its extensions. `client.invoice` lists them and gives the link to their PDF. Amounts are in euros. Issuing an invoice, settling it or sending it again is done by BITGEN.

Examples use `client`, a `BitgenClient` configured with an API key or a session ([Configuration](../configuration.md#credentials)): both methods take either.

## Methods

| Method | What it does | Returns |
|---|---|---|
| `list(...)` | Lists the invoices of the organization | `Page[Invoice]` |
| `download(invoice)` | A link to the PDF of an invoice | `str` |

Models of this resource, under `bitgen.models`: `Invoice`, `InvoiceData`, `InvoiceLine`, `InvoiceDetails`, `InvoicePayment`, `InvoiceCustomer`, `InvoiceOrganization`, `InvoiceRef` — and the constant class `InvoiceState`.

## List

```
client.invoice.list(*, offset: int | None = None, limit: int | None = None) -> Page[Invoice]
```

With an API key, every invoice of the organization. With a session, by role in the organization of the scope: the owner, the administrators and the compliance administrators — and the administrators of its hub — see them all; from employee to compliance officer, those addressed to a customer; a customer, their own. The list follows no set order ([Pagination](../concepts.md#pagination)).

```python
from bitgen.models import InvoiceState

page = client.invoice.list(limit=50)

for invoice in page.items:
    if invoice.state == InvoiceState.PENDING:
        print(invoice.data.invoice.number, invoice.amount)  # BTGN-4F7K2M9QX1ZD 420.0
```

### Invoice

| Field | Type | Description |
|---|---|---|
| `uuid` | `str` | The invoice — what [download](#download) takes |
| `state` | `str` | `PENDING` until it is paid, then `PAID`; `CANCELLED` by BITGEN — compare with `InvoiceState` |
| `amount` | `float` | The total to pay, in euros |
| `data` | `InvoiceData` | What the invoice is printed with ([below](#invoicedata)) |
| `createdAt`, `updatedAt` | `int` | Epoch seconds |

### InvoiceData

| Field | Type | Description |
|---|---|---|
| `title`, `locale` | `str` | The title of the document, in its language (`FR` or `EN`) |
| `address` | `str` | The billing address, on one line |
| `items` | `list[InvoiceLine]` | The lines: `label`, `amount` (one unit: its price with VAT — or, on a line with a service fee, its price less the fee), `quantity` (the units), `amountWithoutVat` (the price of one unit — before VAT, or, on a line with a service fee, the price the fee is taken from), `serviceCost` (the part that is a service fee, `0` when there is none), `vat` (the VAT of one unit). The total adds `amount × quantity`, or `amountWithoutVat × quantity` on a line with a service fee |
| `invoice` | `InvoiceDetails` | `date` (`dd/mm/yyyy`), `number`, and `payment` — the ways it is paid, each a `mode` |
| `customer` | `InvoiceCustomer` | The person invoiced — for an organization, its owner: `firstname`, `lastname`, `email` |
| `organization` | `InvoiceOrganization | None` | The organization invoiced: `name`, `number` (its registration number), `vat` (its VAT number) — `None` on the invoice of a customer |

## Download

```
client.invoice.download(invoice: InvoiceRef) -> str
```

A link to the PDF of the invoice, **valid 150 seconds**: open it at once — never store it, never write it to a log. With an API key, an invoice of the organization or of one of its customers; with a session, an invoice of an organization the person belongs to, whatever the scope — and the invoice of a customer: their own, or one of a customer they manage. `invoice` is the uuid of the invoice, or an `Invoice`. An empty one is refused before any request (`ValueError`).

```python
link = client.invoice.download("INVOICE_UUID")

print(link)  # open it at once: it expires after 150 seconds
```

An invoice whose PDF is not produced yet answers `412 invoice_pdf_not_compiled`: try again a little later.

## Errors

In addition to the [common errors](../errors.md#common-errors):

| Status | `code` | Meaning |
|---|---|---|
| `403` | `forbidden_role` | `download`, with a session: the invoice of a customer the person does not manage |
| `403` | `identity_not_verified` | With a session: the organization asks for a validated identity file and the person has none |
| `403` | `invalid_api_key` | `download`, with an API key: the invoice of another organization |
| `403` | `invoice_download_forbidden` | `download`: the invoice is addressed to no one |
| `404` | `unknown_invoice` | `download`: no such invoice |
| `404` | `unknown_organization` | `list`, with a session: the scope names no organization |
| `404` | `unknown_user` | `download`, with an API key: the invoice of a customer outside the organization |
| `410` | `organization_closed` | With a session: the organization is closed |
| `412` | `invoice_pdf_not_compiled` | `download`: the PDF is not produced yet |

## Related

- [Extensions](extension.md) — asking for a paid extension, or taking one up again, issues an invoice
- [API keys › Rights](apikeys.md#rights) — the right a key needs for these methods
- [Errors](../errors.md)
