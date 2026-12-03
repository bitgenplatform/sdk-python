# Identity

The identity file of a person (KYC) or of a business (KYB) is filled in two steps: a questionnaire, then documents — a passport or an identity card and a proof of address for a person; the registration extract, the articles of association, the proof of address of the registered office and the register of beneficial owners for a business. The compliance of your organization reviews each document; once every step is validated, the file is `IdentityState.VALIDATED` and the financial resources open ([Activation and identity](../concepts.md#activation-and-identity)). `client.identity` answers the questionnaire, sends the documents, renews a file — and, for the compliance, reads and reviews the documents.

**These calls have effects.** Every step sends emails: the compliance is told when a file awaits its review, the customer when a document is rejected or asked for again, and when the file is validated or renewed. Renewing a file with an API key empties it at once: the customer is not verified until it is validated anew. The progress of a file is read in the `identity` of a customer ([Customers › Identity](customer.md#identity)).

Examples use `client`, a `BitgenClient` configured with an API key or a session ([Configuration](../configuration.md#credentials)) — reading and reviewing a document need a session.

![The states of an identity file: the questionnaire, the documents, the review by your compliance, the provider, the expiry and the renewal](../media/identity-file.svg)

## Methods

| Method | What it does | Returns |
|---|---|---|
| `survey(identity, answers)` | Answers the questionnaire | `str \| None` |
| `upload(identity, document)` | Sends one document | `None` |
| `renew(user, mode)` | Renews a file | `str` |
| `document(identity, document)` | The files of a document — session | `list[str]` |
| `validate(identity, step, reason=None)` | Validates a step — session | `None` |
| `reject(identity, step, reason)` | Rejects a step, and the file with it — session | `None` |
| `request(identity, step, reason)` | Asks for a document again — session | `None` |

Models used by this resource, importable from `bitgen.models`: `IdentityRef`, `KycSurvey`, `KybSurvey`, `IdentityFile`, `IdentityStep`, `IdentityReview`, `UserRef` — and the constant classes `IdentityDocument`, `IdentityDocumentType`, `IdentityRenewal`, `IdentityMode`, `IdentityState`, `IncomeSource`, `NetIncome`, `CryptoExperience`, `BusinessActivity`.

**The file a method acts on** (`IdentityRef`) is a person — their uuid, a `Customer`, an `Account`… : their KYC file — or a file: its uuid or an `Identity` — a KYC file, or the KYB file of a business, `customer.business[0].identity`. With an API key, the person must belong to the organization of the key with an active account (`403 org_forbidden`). With a session, a person acts on their own file; acting on someone else's takes a compliance role in the organization of the scope (`403 not_compliance`).

## Survey

```
client.identity.survey(identity: IdentityRef, answers: KycSurvey | KybSurvey) -> str | None
```

For a file `CREATED` or `IN_PROGRESS` (`423 identity_blocked`); it can be sent again while the file is open, the answers replaced. Answers the page of the identity verification provider to send the person to — `None` when there is none. With an API key that page carries the whole verification of a person, with a session the selfie only; for a business, it is the provider the organization configured. When the page carries the whole verification, the file waits in `IdentityState.WAIT` and its documents are not sent with `upload()`.

```python
from bitgen.models import CryptoExperience, IncomeSource, NetIncome

url = client.identity.survey(
    "CUSTOMER_UUID",
    {
        "source_income": IncomeSource.SALARY,
        "net_income": NetIncome.FROM_25000_TO_40000,
        "experience": CryptoExperience.LESS_THAN_1_YEAR,
        "european_residency": True,
        "ppe": False,
        "ppp": False,
    },
)

if url is not None:
    print(url)  # the page to send the person to
```

| Answer | Description |
|---|---|
| `source_income` | `IncomeSource` — `400 invalid_source_income` outside the list |
| `net_income` | `NetIncome` — `400 invalid_net_income` |
| `experience` | `CryptoExperience`, the experience with crypto-assets — `400 invalid_experience` |
| `european_residency`, `ppe`, `ppp` | `true` or `false`, default `false`: European residency, politically exposed person, relative of one. Anything else raises a `TypeError` before the request — the API would read the string `'false'` as true |
| `activity` | KYB: `BusinessActivity`, `BusinessActivity.NONE` when none of its activities applies — `400 invalid_activity` |

## Upload

```
client.identity.upload(identity: IdentityRef, document: Mapping[str, Any]) -> None
```

One document per call: `mode` names it (`IdentityDocument`), a key of the same name carries its file — an identity proof carries `documentType`, then `passport`, or `recto` and `verso`. A file is `{"data": …, "extension": …}` (`IdentityFile`): its content in base64, without a `data:` prefix, and `png`, `jpg`, `jpeg` or `pdf` matching that content (`400 invalid_extension`, `400 invalid_file`). A file that is not such a mapping raises a `TypeError` before the request: the API would answer an error 500.

The step becomes `PENDING`; once every step is sent or validated, the file becomes `IdentityState.PENDING` and the compliance is told by email. A document sent again replaces the previous one. **Sending a document to a `VALIDATED` file sends it back to `PENDING`**: the customer is blocked until the compliance reviews it.

```python
import base64
from pathlib import Path

from bitgen.models import IdentityDocument, IdentityDocumentType, IdentityFile


def file(path: str) -> IdentityFile:
    return {"data": base64.b64encode(Path(path).read_bytes()).decode(), "extension": Path(path).suffix[1:]}


client.identity.upload(
    "CUSTOMER_UUID",
    {
        "mode": IdentityDocument.IDENTITY,
        "documentType": IdentityDocumentType.ID,
        "recto": file("recto.png"),
        "verso": file("verso.png"),
    },
)

client.identity.upload("CUSTOMER_UUID", {"mode": IdentityDocument.RESIDENCY, "residency": file("proof-of-address.pdf")})
```

A request carries 20 MB at most, base64 included — about 15 MB of files. A large file takes time to send: raise `timeout` in the configuration rather than retrying a call that ran out of time, which may have been received.

A file `WAIT`, `REJECTED`, `FROZEN`, `EXPIRED` or `CLOSED` answers `423 identity_blocked`; a KYC file whose verification the provider carries, `412 hosted_no_manual_upload` (a KYB file the provider carries waits `WAIT`, so `423`) — unless the compliance asked for the document again; a person who has not taken their selfie, `412 selfie_not_completed`.

## Renew

```
client.identity.renew(user: UserRef, mode: str) -> str
```

For a file `VALIDATED` or `EXPIRED` (`412 identity_not_renewable`); `mode` is `IdentityMode.KYC`, or `IdentityMode.KYB` for the file of the business of the person. Answers one of `IdentityRenewal.VALUES`.

- **With an API key, or by the compliance**, the file is emptied at once: questionnaire and steps start again, the file is `IN_PROGRESS`, and the customer is not verified until it is validated anew — `IdentityRenewal.RESET`.
- **By the person themselves**, the same happens in the 30 days before the file expires. Otherwise — the file far from expiring, or expired — the compliance is asked by email, once every 15 days at most: `IdentityRenewal.REQUESTED`.

```python
from bitgen.models import IdentityMode, IdentityRenewal

if client.identity.renew("CUSTOMER_UUID", IdentityMode.KYC) == IdentityRenewal.RESET:
    print("the customer answers the questionnaire and sends the documents again")
```

## Document

```
client.identity.document(identity: IdentityRef, document: str) -> list[str]
```

The files of a document in base64 — one, two for an identity card. Made with a session, by the compliance of the organization. The answer does not say their format: PNG, JPEG or PDF. A document never sent answers `404 document_not_found`.

```python
from bitgen.models import IdentityDocument

[proof] = client.identity.document("CUSTOMER_UUID", IdentityDocument.RESIDENCY)
```

## Validate

```
client.identity.validate(identity: IdentityRef, step: str, reason: str | None = None) -> None
```

Made with a session, by the compliance. The step must be `PENDING` (`425 step_not_submitted`). Once every step is validated, the file is `IdentityState.VALIDATED` for 12 months — 6 for a politically exposed person or a relative of one — and the customer is told by email.

```python
client.identity.validate("CUSTOMER_UUID", "residency")
```

## Reject

```
client.identity.reject(identity: IdentityRef, step: str, reason: str) -> None
```

Made with a session, by the compliance, with a reason shown to the customer. The step and **the whole file** become `REJECTED`: no document can be sent until the compliance asks for one again with `request()`.

```python
client.identity.reject("CUSTOMER_UUID", "identity", "The identity card has expired")
```

## Request

```
client.identity.request(identity: IdentityRef, step: str, reason: str) -> None
```

Made with a session, by the compliance, with a reason: the document is asked for again. The step and the file go back to `IN_PROGRESS`, whatever the state of the file — a validated file stops being so; a rejected file reopens, its other rejected steps cleared.

```python
client.identity.request("CUSTOMER_UUID", "residency", "The proof of address is older than three months")
```

Each decision is added to the `history` of the step: `action`, `reason`, `at` and `by`, who took it — how the customer reads why a document was refused ([Customers › Identity](customer.md#identity)). The same decision twice answers `425 same_state`, `request()` apart. A step is one of `data.steps`: KYC `info`, `selfie`, `identity`, `residency`; KYB `info`, `kbis`, `status`, `domiciliation`, `rbe` (`404 unknown_step`).

## Errors

In addition to the [common errors](../errors.md#common-errors):

| Status | Code | Meaning |
|---|---|---|
| `400` | `invalid_source_income`, `invalid_net_income`, `invalid_experience` | `survey`: a value of a person outside its list |
| `400` | `invalid_activity` | `survey`: the activity of a business outside its list |
| `400` | `invalid_mode_for_identity_type` | `upload`: a document the file does not take |
| `400` | `invalid_document_type` | `upload`: a proof of identity neither `passport` nor `id` |
| `400` | `invalid_extension` | `upload`: a file neither PNG, JPEG nor PDF |
| `400` | `invalid_file` | `upload`: a file that is not valid base64, or whose content does not match its extension |
| `400` | `invalid_identity_mode` | `renew`: a mode neither `KYC` nor `KYB` |
| `403` | `org_forbidden` | The person is not in the organization, or has not activated their account |
| `403` | `not_compliance` | The file of someone else, without a compliance role in the organization |
| `404` | `unknown_identity` | No such person or file |
| `404` | `unknown_user` | `renew`: no such person |
| `404` | `document_not_found` | `document`: no such document, or never sent |
| `404` | `unknown_step` | `validate`, `reject`, `request`: the file has no such step |
| `412` | `hosted_no_manual_upload` | `upload`: the provider carries the verification of this KYC file |
| `412` | `selfie_not_completed` | `upload`: the person has not taken their selfie |
| `412` | `identity_not_renewable` | `renew`: neither `VALIDATED` nor `EXPIRED` |
| `423` | `identity_blocked` | `survey`: the file is neither `CREATED` nor `IN_PROGRESS`; `upload`: it is `WAIT`, `REJECTED`, `FROZEN`, `EXPIRED` or `CLOSED` |
| `425` | `step_not_submitted` | `validate`: the step is not `PENDING` |
| `425` | `same_state` | `validate`, `reject`: the step already carries this decision |

## Related

- [Customers](customer.md#identity) — the identity file of a customer, and the progress of its steps
- [Activation and identity](../concepts.md#activation-and-identity) — what a validated identity opens
- [Webhooks](webhooks.md) — the events of a file: `user.identity.*`, `organization.identity.*`
- [Errors](../errors.md)
