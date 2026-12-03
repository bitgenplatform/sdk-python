# Errors

The API answers with real HTTP status codes and, on failure, a JSON body `{ error: true, message: '<code>', code: <status> }` where `message` is a stable snake_case code (`invalid_amount`, `unknown_asset`…), never a sentence. The SDK turns every non-2xx answer — and every request that gets no HTTP answer at all — into a `BitgenError`.

## BitgenError

`bitgen.BitgenError` extends `Exception`:

| Member | Type | Description |
|---|---|---|
| `status` | `int` | The HTTP status (`416`…), or `0` when no HTTP response was received |
| `code` | `str` | The stable code of the API (`requested_amount_error`), or the raw response text when the body is not the API's JSON error |
| `str(error)` | `str` | `"<code> (HTTP <status>)"` |
| `__cause__` | `BaseException \| None` | The transport error, for `request_timeout` and `network_error` — `None` otherwise |

```python
from bitgen import BitgenError

try:
    ...  # any call of the SDK
except BitgenError as error:
    error.status  # 416
    error.code  # "requested_amount_error"
    str(error)  # "requested_amount_error (HTTP 416)"
```

Nothing in the exception ever contains a credential — your API key, the token of a session or the password that opened it: not the message, not the cause, and a raw response that echoes one back has it replaced by `[redacted]` — as sent, or escaped by a JSON encoder, once or more; a value shorter than 8 characters is left alone, so that the codes of the API stay readable.

## No HTTP response

| Status | `code` | Meaning |
|---|---|---|
| `0` | `request_timeout` | No response within the configured `timeout` — 30 seconds by default ([Timeout](configuration.md#timeout)) |
| `0` | `network_error` | The request never got an HTTP answer: DNS, connection refused, TLS… `__cause__` holds the transport error |
| `0` | `tfa_required` | A call was made while a sign-in awaits its second factor ([Sign in › Tfa](resource/auth.md#tfa)) |

## Webhook verification

`client.webhooks.verify()` checks a delivery received by your endpoint locally, without any request: a delivery that fails the verification raises a `BitgenError` with `status` `0` and one of these codes ([Webhooks › verify](resource/webhooks.md#verify)):

| Status | `code` | Meaning |
|---|---|---|
| `0` | `missing_signature` | No `X-BITGEN-Signature` header |
| `0` | `invalid_signature` | The signature does not match the body and the secret |
| `0` | `missing_timestamp` | No `X-BITGEN-Timestamp` header, or not a number |
| `0` | `timestamp_expired` | The timestamp of the delivery is more than `tolerance` seconds away from now (300 by default) |
| `0` | `invalid_payload` | The body is not the JSON envelope `{ delivery_id, timestamp, event, data }` |

## Unexpected answers

When the body is not the API's JSON error payload (proxy error page, unexpected `500`…), `code` holds the raw response text, truncated to 200 characters — read in its first 256 KiB at most, the spaces that lead it apart —, but a body that starts as the API's error and carries more after it gives the code of that error; the same goes for a 2xx answer that is not JSON. A `500` whose body is not the API's payload did not come from the API: with a custom `host`, check that the request reaches it unchanged. Redirects are never followed: a `3xx` answer is reported as a `BitgenError`, and a credential is never replayed to another host. A 2xx answer that is JSON but not the shape the SDK expects (not an object, not a list of objects where the API promises one, a page whose `items` is not a list…) raises a `bitgen.UnexpectedAnswerError`: not an error of the API, a contract violation to report to BITGEN. A value the SDK enumerates (a `state`, a `mode`…) is never checked: the API may add one, the models keep it as a string.

## Invalid arguments

An invalid argument — an empty `scope` or `apiKey`, a `host` with a scheme, a negative `timeout`, a value outside a constant list ([Constants](concepts.md#constants)), an empty asset… — raises a `ValueError` **before any request is sent**, from the constructor or from the method that receives it; an argument of the wrong type (a `port` given as a string) raises a `TypeError` the same way ([Validation](configuration.md#validation)).

## Common errors

The errors any call can answer.

| Status | `code` | Meaning |
|---|---|---|
| `401` | `auth_missing` | No credentials reached the API |
| `401` | `api_key_missmatch` | The key is unknown, revoked or expired, or `scope` is not the key's organization |
| `401` | `token_missmatch` | With a session: it is unknown, has run out, or the account was frozen — one code, whatever the cause ([Sign in › Errors](resource/auth.md#errors)) |
| `403` | `unknown_organization` | The organization of the key is unknown |
| `403` | `organization_not_enabled` | The organization is not enabled |
| `403` | `api_disabled` | API access is not enabled for the organization |
| `403` | `invalid_api_key` | The key is invalid |
| `403` | `expired_api_key` | The key has expired |
| `403` | `forbidden_permission` | The key does not carry the right this call needs — [API keys › Rights](resource/apikeys.md#rights) says which one, and who can give it. With a session: the user does not carry the right this call requires in this organization |
| `400` | `required_index_missing::<field>` | A mandatory field is missing or empty |
| `404` | `unknown_<resource>` | The target does not exist **or is outside your organization** — `unknown_user`, `unknown_asset`, `unknown_bank`… The two cases are deliberately indistinguishable, including when you search a customer by email |
| `422` | `invalid_<param>` | A boolean filter (`includeClosed`, `includeRevoked`, `includeArchived`) is not a boolean value |
| `423` | `blocked_by_alert` | The customer is under an active compliance alert |

Signing in has its own codes: [Sign in › Errors](resource/auth.md#errors).
