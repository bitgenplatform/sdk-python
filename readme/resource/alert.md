# Compliance alerts

BITGEN analyses the operations of your customers and raises a compliance alert when one looks suspicious. While an alert is active — `OPEN`, `DECLARATED` or `CONFIRMED` — the customer is blocked: their operations answer `423 blocked_by_alert`. `client.alert` lists the alerts of the organization and, for its compliance, inspects one and acts on it.

Examples use `client`, a `BitgenClient` configured with a login and a password ([Configuration](../configuration.md#session)): listing takes an API key too, everything else needs a session — a client built on an API key is refused before any request (`ValueError`), the API refusing a key anyway — `403 forbidden_permission` without the right, `403 not_compliance` with it.

- **Acting has real effects**: closing an alert unblocks the customer once no other alert of theirs is active, an escalation or a request emails the person who takes it over, a report files a declaration to TRACFIN. `reason` is kept in the `history` of the alert.
- **Who, with a session**: every role from employee up lists the alerts — those of its branch below compliance administrator. The administrators and the compliance administrators inspect, act and report; a compliance officer inspects and acts on the alerts of the customers of its branch, without reporting; the owner inspects, without acting. An administrator of a hub who holds no role in the organization lists no alert of it, yet inspects and acts like an administrator.

## Methods

| Method | What it does | Returns |
|---|---|---|
| `list(...)` | Lists the alerts of the organization | `Page[Alert]` |
| `inspect(alert)` | The alert, the customer and the context — session | `AlertInspection` |
| `proceed(alert, reason=None)` | Closes an active alert — session | `None` |
| `ignore(alert, reason=None)` | Dismisses an alert still `OPEN` — session | `None` |
| `escalate(alert, reason=None)` | Hands the alert to a compliance administrator above the customer in the hierarchy — session | `None` |
| `request(alert, reason=None)` | Asks for the opinion of a compliance administrator above the customer — session | `None` |
| `report(alert, reason=None)` | **Files a declaration to TRACFIN** — session | `None` |
| `confirmDeclaration(alert, tracfinRef)` | Records the reference TRACFIN gave — session | `None` |

Models of this resource, under `bitgen.models`: `Alert`, `AlertInspection`, `AlertContext`, `AlertRef`, `TransactionAlert` — and the constant classes `AlertState`, `AlertSeverity`, `AlertType`.

## List

```
client.alert.list(*, status: str | None = None, severity: str | None = None, type: str | None = None, user: UserRef | None = None, offset: int | None = None, limit: int | None = None) -> Page[Alert]
```

The alerts of the organization of the scope, the newest first — those of the bots left out, unless `user` names one. Filters: `status` (one of `AlertState.VALUES`; `OPEN` answers every active alert), `severity` (`AlertSeverity.VALUES`), `type` (`AlertType.VALUES`), `user` (a customer, by uuid or by model), `offset`, `limit` (up to 50) — a value outside its list is refused before any request.

```python
from bitgen.models import AlertState

page = client.alert.list(status=AlertState.OPEN, limit=50)

for alert in page.items:
    print(alert.severity, alert.type, alert.description)  # WARNING SUSPICIOUS_ACTIVITY Two on-chain withdrawals…
```

Each alert carries `uuid`, `state`, `severity`, `type`, `description`, `confidence` (0 to 100), `recommendation`, `factors` and `sources` (what the analysis weighed and observed), `history` (the actions taken: `action`, `by`, `at`, `reason`…), `incidentKey`, `createdAt`, `updatedAt`, `user` — the customer, their identity file included —, `assignee`, `organization`, and `risk_profile` — `{ score, behavior }`, the risk score of the customer in the organization and what it weighed, `null` when none was computed. An unknown `user` answers `404 unknown_user`.

## Inspect

```
client.alert.inspect(alert: AlertRef) -> AlertInspection
```

What a compliance officer reads before acting: `alert` (a `TransactionAlert`), `user` — the customer, their identity file included, with `identity_state`, `age` (days since their account was created) and `risk_profile` — and `context`: `events_count`, `related_alerts_count` (this alert included) and `last_event_at`, **an ISO 8601 date, not epoch seconds**, or `null`. `alert` is the uuid of the alert, or the model.

```python
inspection = client.alert.inspect("ALERT_UUID")

print(inspection.user["identity_state"], inspection.context.related_alerts_count)  # VALIDATED 2
```

## Proceed

```
client.alert.proceed(alert: AlertRef, reason: str | None = None) -> None
```

Closes an active alert — `OPEN`, `DECLARATED` or `CONFIRMED` — which becomes `RESOLVED`: **the customer is unblocked** once no other alert of theirs is active. Another state answers `422 invalid_transition`.

```python
client.alert.proceed("ALERT_UUID", "The customer documented the destination of the funds")
```

## Ignore

```
client.alert.ignore(alert: AlertRef, reason: str | None = None) -> None
```

Dismisses an alert still `OPEN`, which becomes `DISMISSED`: **the customer is unblocked** once no other alert of theirs is active. Another state answers `422 invalid_transition`.

## Escalate

```
client.alert.escalate(alert: AlertRef, reason: str | None = None) -> None
```

Hands the alert to a compliance administrator above the customer in the hierarchy — the owner when there is none —, **who is emailed**. An alert already with a compliance administrator, an administrator or the owner answers `409 alert_already_escalated`; nobody to take it, `422 alert_no_compliance_admin_available`. The state of the alert is not checked: a closed alert is handed over, and its new assignee emailed, all the same.

## Request

```
client.alert.request(alert: AlertRef, reason: str | None = None) -> None
```

Asks for the opinion of a compliance administrator above the customer, an administrator, or the owner, **who is emailed** — the same refusals as `escalate`, and a closed alert is not refused either.

## Report

```
client.alert.report(alert: AlertRef, reason: str | None = None) -> None
```

**Files a declaration to TRACFIN**: the alert becomes `DECLARATED`, its document is produced and emailed to the person who reports. An administrator or a compliance administrator only; an alert already reported answers `409 alert_already_declared`. **The state of the alert is not checked**: reporting a closed alert makes it `DECLARATED` — active again, the customer blocked again.

## ConfirmDeclaration

```
client.alert.confirmDeclaration(alert: AlertRef, tracfinRef: str) -> None
```

Records the reference TRACFIN gave the declaration of a reported alert, which becomes `CONFIRMED`. An administrator or a compliance administrator only. The reference is a non-empty string of at most 100 characters, refused before any request otherwise — `"0"` passes, and the API answers `400 required_index_missing::tracfinRef`, reading it as empty; an alert never reported answers `404 unknown_declaration`.

```python
client.alert.confirmDeclaration("ALERT_UUID", "TRACFIN_REFERENCE")
```

## Errors

In addition to the [common errors](../errors.md#common-errors):

| Status | `code` | Meaning |
|---|---|---|
| `400` | `invalid_alert_state` | `list`: `status` is not one of the five |
| `403` | `not_compliance` | `inspect`, an action, `confirmDeclaration`: the person is not the compliance of the organization of the alert — a key holding the right too |
| `403` | `identity_not_verified` | With a session: the organization asks for a validated identity file and the person has none |
| `404` | `unknown_alert` | No such alert |
| `404` | `unknown_declaration` | `confirmDeclaration`: the alert was never reported |
| `404` | `unknown_user` | `list`: `user` names no customer |
| `409` | `alert_already_escalated` | `escalate`, `request`: the alert is already with a compliance administrator, an administrator or the owner |
| `409` | `alert_already_declared` | `report`: the alert was already reported |
| `410` | `organization_closed` | With a session: the organization is closed |
| `422` | `alert_no_compliance_admin_available` | `escalate`, `request`: nobody can take the alert over |
| `422` | `invalid_transition` | `proceed`, `ignore`: the alert is not in a state that allows it |

## Related

- [Transactions](transaction.md) — a transaction held by an alert carries it in `alert`
- [Dashboard](dashboard.md) — the count of the active alerts, and the three latest
- [Webhooks](webhooks.md) — `alert.opened` when an alert opens, `alert.status` when it is closed, dismissed or reported
- [API keys › Rights](apikeys.md#rights) — the right a key needs to list the alerts
- [Errors](../errors.md)
