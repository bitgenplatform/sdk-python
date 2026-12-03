"""The journal of the fiat and crypto movements of the organization (`client.transaction`)."""

from __future__ import annotations

from bitgen._http.client import HttpClient
from bitgen._support import asset_id, path, reference, user_id, values
from bitgen.models import _cast
from bitgen.models.asset import Asset, AssetRef
from bitgen.models.customer import UserRef
from bitgen.models.transaction import Transaction, TransactionDirection, TransactionSource, TransactionState
from bitgen.page import Page


class TransactionResource:
    """The transactions of the organization: bank and custody deposits and withdrawals, the internal legs of sales and
    staking — read with an API key or a session, decided by the compliance of the organization with a session, with real
    effects. Every method raises a `BitgenError` when the API answers an error or no HTTP answer is received; an
    invalid argument raises a `ValueError` (or a `TypeError`) before any request."""

    def __init__(self, http: HttpClient) -> None:
        self._http = http

    def list(
        self,
        *,
        user: UserRef | None = None,
        status: str | None = None,
        source: str | None = None,
        direction: str | None = None,
        asset: str | Asset | AssetRef | None = None,
        offset: int | None = None,
        limit: int | None = None,
    ) -> Page[Transaction]:
        """The transactions of the organization, optionally filtered by customer (`user`, unknown → `404 unknown_user`),
        state (`status`, a `TransactionState` constant), `source` (`BANK` or `CUSTODY`), `direction` (`IN` or `OUT`)
        and asset (ISO code, uuid or model) — `limit` up to 100 on this list"""
        query = {
            "user": None if user is None else user_id.resolve(user),
            "status": values.optional_choice(status, TransactionState.VALUES, "status"),
            "source": values.optional_choice(source, TransactionSource.VALUES, "source"),
            "direction": values.optional_choice(direction, TransactionDirection.VALUES, "direction"),
            "asset": None if asset is None else asset_id.resolve(asset),
            "offset": values.optional_int(offset, "offset"),
            "limit": values.optional_int(limit, "limit"),
        }
        return Page.from_dict(_cast.answer(self._http.get("/transaction", query)), Transaction.from_dict)

    def get(self, transaction: str | Transaction) -> Transaction:
        """One transaction, by uuid, by reference, or by model"""
        segment = path.segment(reference.resolve(transaction, Transaction, "transaction"), "transaction")
        return Transaction.from_dict(_cast.answer(self._http.get(f"/transaction/{segment}")))

    def validate(self, transaction: str | Transaction) -> None:
        """Clears a transaction `PENDING` or `FROZEN`: the funds move — a deposit is credited, a withdrawal leaves
        (`TRANSFERING`) — and the open alert of the transaction is closed. A session of the compliance"""
        self._decide("validate", transaction, {})

    def complete(self, transaction: str | Transaction) -> None:
        """Ends a withdrawal `TRANSFERING`: `COMPLETED`. A session of the compliance"""
        self._decide("complete", transaction, {})

    def freeze(self, transaction: str | Transaction) -> None:
        """Holds a transaction `PENDING`: `FROZEN` — the compliance administrators of the organization are emailed. A
        session of the compliance"""
        self._decide("freeze", transaction, {})

    def fail(
        self,
        transaction: str | Transaction,
        *,
        iban: str | None = None,
        bic: str | None = None,
        bank: str | None = None,
    ) -> None:
        """Fails a transaction `PENDING` or `FROZEN`: `FAILED`, and the customer is refunded. For a bank deposit, the
        account given **replaces the bank details of the customer** before the refund is sent there. A session of the
        compliance"""
        refund = {
            "iban": values.optional_string(iban, "iban"),
            "bic": values.optional_string(bic, "bic"),
            "bank": values.optional_string(bank, "bank"),
        }
        self._decide("fail", transaction, {key: value for key, value in refund.items() if value is not None})

    def seize(
        self,
        transaction: str | Transaction,
        *,
        iban: str | None = None,
        beneficiary: str | None = None,
        reference: str | None = None,
        bic: str | None = None,
        bank: str | None = None,
        address: str | None = None,
        tag: str | None = None,
    ) -> None:
        """Seizes a transaction `FROZEN`: `SEIZED`, the funds go to the destination given — a bank account (`iban`,
        `beneficiary`, `reference`, and `bic`, `bank`) for a bank transaction, an address (`address`, and `tag`) for a
        crypto deposit, never both. A session of the compliance"""
        to_bank = any(value is not None for value in (iban, beneficiary, reference, bic, bank))
        if to_bank == (address is not None or tag is not None):
            raise ValueError(_BOTH)
        if to_bank:
            destination = {
                "iban": _text(iban, "iban"),
                "beneficiary": _text(beneficiary, "beneficiary"),
                "reference": _text(reference, "reference"),
                "bic": values.optional_string(bic, "bic"),
                "bank": values.optional_string(bank, "bank"),
            }
        else:
            destination = {"address": _text(address, "address"), "tag": values.optional_string(tag, "tag")}
        self._decide("seize", transaction, {key: value for key, value in destination.items() if value is not None})

    def escalate(self, transaction: str | Transaction) -> None:
        """Hands a transaction `PENDING` or `FROZEN` to a compliance administrator of the hierarchy — or the owner — who
        is emailed. A session of the compliance"""
        self._decide("escalate", transaction, {})

    def request(self, transaction: str | Transaction) -> None:
        """Asks the hierarchy — compliance administrator, administrator, or the owner — for its opinion, by email. A
        session of the compliance"""
        self._decide("request", transaction, {})

    def _decide(self, action: str, transaction: str | Transaction, body: dict[str, str]) -> None:
        self._http.require_session(f"client.transaction.{action}()")
        segment = path.segment(reference.resolve(transaction, Transaction, "transaction"), "transaction")
        self._http.patch(f"/transaction/{segment}", {"action": action, **body})


_BOTH = "a seizure goes to a bank account (iban, beneficiary, reference) or to an address, never both"


def _text(value: object, name: str) -> str:
    """A part of the destination of a seizure the API needs: a non-empty string"""
    if not isinstance(value, str):
        raise TypeError(f"{name} must be a non-empty string")
    if value.strip() == "":
        raise ValueError(f"{name} must be a non-empty string")
    return value
