"""The figures of a home screen (`client.dashboard`): the dashboard of an organization and the one of a customer."""

from __future__ import annotations

from collections.abc import Mapping
from dataclasses import dataclass
from typing import Any, Final

from bitgen._support.constants import ConstantsMeta
from bitgen.models import _cast
from bitgen.models.history import History
from bitgen.models.transaction import TransactionAlert


class DashboardAction(metaclass=ConstantsMeta):
    """What a line of the latest operations of a dashboard records — `DashboardOperation.action` is a string"""

    DEPOSIT: Final = "deposit"
    """A deposit, EUR or crypto"""
    WITHDRAWAL: Final = "withdrawal"
    """A withdrawal, EUR or crypto"""
    STAKE: Final = "stake"
    """Crypto put into staking"""
    UNSTAKE: Final = "unstake"
    """Crypto taken out of staking"""
    BUY: Final = "buy"
    """A purchase"""
    SELL: Final = "sell"
    """A sale"""
    CLAIM: Final = "claim"
    """Staking revenues claimed"""

    VALUES: Final[tuple[str, ...]] = (DEPOSIT, WITHDRAWAL, STAKE, UNSTAKE, BUY, SELL, CLAIM)
    """Every value, in the order of the contract"""


@dataclass(frozen=True, slots=True)
class DashboardShare:
    """The share of one asset in what a dashboard counts — the euro is an asset of its own"""

    label: str
    """The name of the asset, `Euro` for the EUR accounts"""
    value: float
    """Percent; the shares of a dashboard add up to exactly 100"""

    @classmethod
    def from_dict(cls, data: Mapping[str, Any]) -> DashboardShare:
        return cls(label=_cast.string(data, "label"), value=_cast.number(data, "value"))


@dataclass(frozen=True, slots=True)
class DashboardOperation:
    """One of the latest operations of the customers of an organization"""

    name: str
    """The customer who made it, `""` when unknown"""
    action: str
    """One of `DashboardAction.VALUES`"""
    asset: str
    """ISO code, `EUR` for a euro movement"""
    amount: float
    """In the asset of the line"""
    value: float | None
    """Its value in euros, `None` when no price is known"""
    date: int
    """Epoch seconds"""

    @classmethod
    def from_dict(cls, data: Mapping[str, Any]) -> DashboardOperation:
        return cls(
            name=_cast.string(data, "name"),
            action=_cast.string(data, "action"),
            asset=_cast.string(data, "asset"),
            amount=_cast.number(data, "amount"),
            value=_cast.nullable_number(data, "value"),
            date=_cast.integer(data, "date"),
        )


@dataclass(frozen=True, slots=True)
class DashboardAum:
    """Assets under management, in euros"""

    total: float
    month: float
    """Variation since the first of the month, in percent"""

    @classmethod
    def from_dict(cls, data: Mapping[str, Any]) -> DashboardAum:
        return cls(total=_cast.number(data, "total"), month=_cast.number(data, "month"))


@dataclass(frozen=True, slots=True)
class DashboardClients:
    """The customers a dashboard counts"""

    active: int
    new: int
    """Created this month"""

    @classmethod
    def from_dict(cls, data: Mapping[str, Any]) -> DashboardClients:
        return cls(active=_cast.integer(data, "active"), new=_cast.integer(data, "new"))


@dataclass(frozen=True, slots=True)
class DashboardPerformance:
    """Performance over 30 days, in percent"""

    value: float
    market: float
    """The one of the crypto market"""

    @classmethod
    def from_dict(cls, data: Mapping[str, Any]) -> DashboardPerformance:
        return cls(value=_cast.number(data, "value"), market=_cast.number(data, "market"))


@dataclass(frozen=True, slots=True)
class DashboardStaking:
    """Staking of the customers a dashboard counts"""

    revenues: float
    """Revenues, in euros"""
    apy: float
    """Average yield, in percent"""

    @classmethod
    def from_dict(cls, data: Mapping[str, Any]) -> DashboardStaking:
        return cls(revenues=_cast.number(data, "revenues"), apy=_cast.number(data, "apy"))


@dataclass(frozen=True, slots=True)
class DashboardAccounts:
    """The balances of a customer, in euros"""

    euro: float
    """The EUR account"""
    crypto: float
    """The crypto wallets"""
    staking: float
    """Staking, capital and revenues"""

    @classmethod
    def from_dict(cls, data: Mapping[str, Any]) -> DashboardAccounts:
        return cls(
            euro=_cast.number(data, "euro"), crypto=_cast.number(data, "crypto"), staking=_cast.number(data, "staking")
        )


@dataclass(frozen=True, slots=True)
class DashboardAlerts:
    """The active compliance alerts a dashboard counts"""

    count: int
    items: list[TransactionAlert]
    """The three latest"""

    @classmethod
    def from_dict(cls, data: Mapping[str, Any]) -> DashboardAlerts:
        return cls(count=_cast.integer(data, "count"), items=_cast.objects(data, "items", TransactionAlert.from_dict))


@dataclass(frozen=True, slots=True)
class CustomerDashboard:
    """The dashboard of one customer"""

    accounts: DashboardAccounts
    capital: History
    """The value of the accounts over time, in euros"""
    assets: list[DashboardShare]

    @classmethod
    def from_dict(cls, data: Mapping[str, Any]) -> CustomerDashboard:
        return cls(
            accounts=DashboardAccounts.from_dict(_cast.obj(data, "accounts")),
            capital=History.from_dict(_cast.obj(data, "capital")),
            assets=_cast.objects(data, "assets", DashboardShare.from_dict),
        )


@dataclass(frozen=True, slots=True)
class OrganizationDashboard:
    """The dashboard of an organization — of the customers the caller sees in it"""

    at: int
    """When the figures were computed, epoch seconds"""
    aum: DashboardAum
    clients: DashboardClients
    performance: DashboardPerformance
    staking: DashboardStaking
    capital: History
    """The value under management over time, in euros"""
    assets: list[DashboardShare]
    alerts: DashboardAlerts
    transactions: list[DashboardOperation]
    """The four latest operations, newest first"""

    @classmethod
    def from_dict(cls, data: Mapping[str, Any]) -> OrganizationDashboard:
        return cls(
            at=_cast.integer(data, "at"),
            aum=DashboardAum.from_dict(_cast.obj(data, "aum")),
            clients=DashboardClients.from_dict(_cast.obj(data, "clients")),
            performance=DashboardPerformance.from_dict(_cast.obj(data, "performance")),
            staking=DashboardStaking.from_dict(_cast.obj(data, "staking")),
            capital=History.from_dict(_cast.obj(data, "capital")),
            assets=_cast.objects(data, "assets", DashboardShare.from_dict),
            alerts=DashboardAlerts.from_dict(_cast.obj(data, "alerts")),
            transactions=_cast.objects(data, "transactions", DashboardOperation.from_dict),
        )
