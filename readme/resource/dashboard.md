# Dashboard

The figures of a home screen. `client.dashboard` reads the dashboard of your organization — assets under management, customers, performance, staking, the curve of the capital, the share of each asset, the active compliance alerts and the latest operations — and the dashboard of one customer. Amounts are in euros.

Examples use `client`, a `BitgenClient` configured with an API key or a session ([Configuration](../configuration.md#credentials)): both methods take either.

## Methods

| Method | What it does | Returns |
|---|---|---|
| `organization()` | The dashboard of the organization of the scope | `OrganizationDashboard \| CustomerDashboard` |
| `customer(user)` | The dashboard of one customer | `CustomerDashboard` |

Models used by this resource, importable from `bitgen.models`: `OrganizationDashboard`, `CustomerDashboard`, `DashboardAum`, `DashboardClients`, `DashboardPerformance`, `DashboardStaking`, `DashboardAlerts`, `DashboardAccounts`, `DashboardShare`, `DashboardOperation`, `TransactionAlert`, `History`, `UserRef` — and the constant class `DashboardAction`.

## Organization

```
client.dashboard.organization() -> OrganizationDashboard | CustomerDashboard
```

The dashboard of the organization of the scope, over the customers the caller sees in it. An API key sees the whole organization. With a session, a compliance administrator, an administrator and an owner see the whole organization; a lower role sees the customers they manage, and a manager without any sees an empty dashboard — only the market performance is given. **A signed-in customer — below the employee role — receives their own dashboard instead**, a `CustomerDashboard`: tell the two apart with `isinstance`. A person without an active link to the organization, an invitation not yet accepted included, gets `404 unknown_overview`; a scope that names no organization, `404 unknown_organization`.

```python
from bitgen.models import OrganizationDashboard

dashboard = client.dashboard.organization()

if isinstance(dashboard, OrganizationDashboard):
    print(dashboard.aum.total, dashboard.clients.active)  # 48210.37 12
    for operation in dashboard.transactions:
        print(
            operation.name,
            operation.action,
            operation.amount,
            operation.asset,
            "no price" if operation.value is None else operation.value,
        )
```

### OrganizationDashboard

| Field | Type | Description |
|---|---|---|
| `at` | `int` | When the figures were computed, epoch seconds — those of the whole organization by BITGEN at regular intervals, the alerts and the latest operations excepted, always read on the call; those of the customers of a manager all on the call |
| `aum` | `DashboardAum` | Assets under management — the EUR accounts, the crypto wallets and staking of the customers —, and their variation since the first of the month in percent |
| `clients` | `DashboardClients` | The customers, and those created this month |
| `performance` | `DashboardPerformance` | The performance over 30 days, and the one of the crypto market, in percent |
| `staking` | `DashboardStaking` | The staking revenues in euros, and the average yield in percent |
| `capital` | `History` | The value under management over time ([Timestamps and histories](../concepts.md#timestamps-and-histories)) |
| `assets` | `list[DashboardShare]` | `label`, `value`: the share of each asset in percent, largest first, adding up to exactly 100 — the EUR accounts count as `Euro` |
| `alerts` | `DashboardAlerts` | The active compliance alerts, and the three latest — each a `TransactionAlert`, the customer and their identity file included ([Transactions](transaction.md)) |
| `transactions` | `list[DashboardOperation]` | The four latest operations, newest first |

### DashboardOperation

| Field | Type | Description |
|---|---|---|
| `name` | `str` | The customer, `""` when unknown |
| `action` | `str` | One of `DashboardAction.VALUES`: `DEPOSIT`, `WITHDRAWAL`, `STAKE`, `UNSTAKE`, `BUY`, `SELL` or `CLAIM` — staking revenues claimed |
| `asset` | `str` | ISO code, `EUR` for the euro |
| `amount` | `float` | In that asset |
| `value` | `float \| None` | In euros, `None` when no price is known |
| `date` | `int` | Epoch seconds |

The claimed staking revenues are read from a search index: when it is unavailable, the whole dashboard answers `424 crypto_overview_unavailable`.

## Customer

```
client.dashboard.customer(user: UserRef) -> CustomerDashboard
```

The dashboard of one customer, by uuid or by model. With an API key, any customer of the organization whose account is activated — another one answers `404 unknown_overview`; with a session, the person themselves, or a role of employee or above who manages them. The EUR account, the wallets and the staking positions count when they belong to the organization. An unknown customer, or one outside the organization, answers `404 unknown_overview`; a uuid that is not in lowercase, `404 not_found`.

```python
dashboard = client.dashboard.customer("CUSTOMER_UUID")

print(dashboard.accounts.euro, dashboard.accounts.crypto, dashboard.accounts.staking)  # 126.15 1120.18 1017.38
print(dashboard.assets[0])  # DashboardShare(label='Ethereum', value=67.38)
```

### CustomerDashboard

| Field | Type | Description |
|---|---|---|
| `accounts` | `DashboardAccounts` | `euro`, `crypto`, `staking`: the balance of the EUR account, the value of the crypto wallets, and of staking — capital and revenues |
| `capital` | `History` | The value of the accounts over time |
| `assets` | `list[DashboardShare]` | The share of each asset in percent, as above — empty when the customer holds nothing |

## Errors

In addition to the [common errors](../errors.md#common-errors):

| Status | Code | Meaning |
|---|---|---|
| `403` | `forbidden_role` | `customer`, with a session: the customer is not one the person manages |
| `403` | `identity_not_verified` | With a session: the organization asks for a validated identity file and the person has none — on their own dashboard too |
| `404` | `unknown_organization` | `organization`, with a session: the scope names no organization |
| `404` | `unknown_overview` | `customer`: no such customer, or outside the organization — `organization`, with a session: the person has no active link to the organization |
| `410` | `organization_closed` | `organization`, with a session: the organization is closed |
| `424` | `crypto_overview_unavailable` | `organization`: the claimed staking revenues cannot be read |

## Related

- [Transactions](transaction.md) — the operations behind the latest ones, and the shape of an alert
- [Customers](customer.md) — the customers a dashboard counts
- [Staking](staking.md) — the positions behind the staking figures
- [Errors](../errors.md)
