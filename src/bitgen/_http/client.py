"""The HTTP layer of the SDK: URL and query building, headers, JSON bodies, and the mapping of every answer to a decoded
value or a `BitgenError`. The wire itself is the Transport."""

from __future__ import annotations

import json
import re
from collections.abc import Callable, Mapping
from typing import Any
from urllib.parse import quote

from bitgen._http.auth import ApiKeyCredentials, Credentials, SessionCredentials
from bitgen._http.transport import Response, Transport, TransportError
from bitgen.errors import MAX_CODE_LENGTH, BitgenError

_REDACTABLE_KEY = 8
"""Shortest key that is redacted from an error — a real key is far longer, a shorter one is a placeholder"""

Query = Mapping[str, str | int | float | bool | None]
"""Query string entries — `None` entries are skipped, booleans travel as `true` / `false`"""


_NO_SCOPE = (
    "This call needs a scope: call client.useScope() with one of the organizations of the session, "
    "or give scope to the constructor"
)
"""A call of a session client made before an organization was chosen"""


class HttpClient:
    """`scope` is the organization uuid the requests carry — `None` for a session client until it is given one."""

    def __init__(
        self,
        transport: Transport,
        scope: str | None,
        credentials: str | Credentials,
        baseUrl: str,
        timeout: float,
        userAgent: str,
    ) -> None:
        self._transport = transport
        self._scope = scope
        self._credentials: Credentials = ApiKeyCredentials(credentials) if isinstance(credentials, str) else credentials
        self._credentials.attach(self)
        self._baseUrl = baseUrl
        self._timeout = timeout
        self._headers = {
            "Content-Type": "application/json",
            "Accept": "application/json",
            "User-Agent": userAgent,
        }
        if scope is not None:
            self._headers["BITGEN-Scope"] = scope

    @property
    def scope(self) -> str:
        """Organization uuid the requests carry — resources use it where the API expects the organization. Read
        without one, it refuses the call before any request."""
        if self._scope is None:
            raise ValueError(_NO_SCOPE)
        return self._scope

    def useScope(self, scope: str) -> None:
        """Work in another organization from now on, the credentials staying as they are"""
        self._scope = scope
        self._headers["BITGEN-Scope"] = scope

    def session(self) -> SessionCredentials:
        """The credentials of the session, when the client was configured for one"""
        if not isinstance(self._credentials, SessionCredentials):
            raise ValueError("client.auth needs a login and a password, or a token, in the configuration")
        return self._credentials

    def has_session(self) -> bool:
        """Whether the client signs in a person, rather than calling with an API key"""
        return isinstance(self._credentials, SessionCredentials)

    def require_session(self, call: str) -> None:
        """Refuses, before any request, a call only a signed-in person may make: the API would answer
        `400 missing_account_id` or refuse the whole call."""
        if not isinstance(self._credentials, SessionCredentials):
            raise ValueError(f"{call} needs a session: give a login and a password, or a token, in the configuration")

    def get(self, path: str, query: Query | None = None) -> Any:
        return self.request("GET", path, query)

    def post(self, path: str, body: object = None, secrets: tuple[str, ...] = ()) -> Any:
        return self.request("POST", path, None, body, secrets)

    def put(self, path: str, body: object = None, secrets: tuple[str, ...] = ()) -> Any:
        return self.request("PUT", path, None, body, secrets)

    def patch(self, path: str, body: object = None, secrets: tuple[str, ...] = ()) -> Any:
        return self.request("PATCH", path, None, body, secrets)

    def delete(self, path: str, body: object = None) -> Any:
        return self.request("DELETE", path, None, body)

    def request(
        self,
        method: str,
        path: str,
        query: Query | None = None,
        body: object = None,
        secrets: tuple[str, ...] = (),
        unscoped: bool = False,
    ) -> Any:
        """Authenticates the request and sends it, once more when the API refused the session it carried. Returns the
        decoded JSON answer — `None` on `204` or an empty body. Anything outside 2xx, a 2xx that is not JSON, or no
        HTTP answer at all → `BitgenError`. `secrets` are values this call carries that must never appear in an
        error — a password given as an argument. `unscoped` lets the call go without a scope — the API reads none
        for it."""
        # Refused before the session is opened: no request at all leaves without the organization the call needs
        if not unscoped and self._scope is None:
            raise ValueError(_NO_SCOPE)
        auth = self._credentials.headers()
        try:
            return self.send(method, path, query, body, auth, secrets)
        except BitgenError as error:
            if error.status != 401 or not self._credentials.renew(auth):
                raise
            return self.send(method, path, query, body, self._credentials.headers(), secrets)

    def send(
        self,
        method: str,
        path: str,
        query: Query | None = None,
        body: object = None,
        auth: Mapping[str, str] | None = None,
        secrets: tuple[str, ...] = (),
    ) -> Any:
        """One request on the wire, with the headers given: nothing is added to authenticate it, nothing is sent
        again."""
        url = self._baseUrl + path + _query_string(query)
        encoded = None if body is None else _encode(body)
        try:
            headers = self._headers if auth is None else {**self._headers, **auth}
            response = self._transport.send(method, url, headers, encoded, self._timeout)
        except TransportError as error:
            raise BitgenError(0, error.code) from error

        status = response.status
        # a byte order mark is dropped, as `fetch` drops it in the JS SDK
        text = "" if status == 204 else response.body.decode("utf-8", errors="replace").removeprefix("\ufeff")
        # v4 sends the real HTTP status: anything outside 2xx is an error, a redirect included
        if status < 200 or status > 299:
            code = _error_code(text)
            if code is not None:
                raise BitgenError(status, self._redact(code, secrets))
            raise BitgenError(status, _raw_body(text, response, lambda raw: self._redact(raw, secrets)))
        if text.strip(_SPACES) == "":
            return None
        try:
            return _decode(text)
        except ValueError as error:
            # A 2xx that is not JSON is not an answer of the API (proxy page…): report it as an error
            raise BitgenError(status, _raw_body(text, response, lambda raw: self._redact(raw, secrets))) from error

    def _redact(self, code: str, secrets: tuple[str, ...] = ()) -> str:
        """A raw body that echoes the request (a debugging proxy page…) must not put the key — or the token and the
        password of a session — in the error. A secret shorter than a credential can be (a placeholder of a test) is
        left alone: replacing its every occurrence would garble the codes of the API (`unknown_asset` with the key
        `k`)."""
        kept = [secret for secret in (*self._credentials.secrets(), *secrets) if len(secret) >= _REDACTABLE_KEY]
        return _redacted_head(code, kept)


_ESCAPES = {'"': '"', "\\": "\\", "/": "/", "'": "'", "b": "\b", "f": "\f", "n": "\n", "r": "\r", "t": "\t"}
"""What a JSON escape `\\x` stands for"""

_HEAD = 4096
"""The first window read for a code — widened, by doubling, until the code comes out of it whole"""

_MAX_WINDOW = 262144
"""The widest window read for a code: past it, what was read — redacted — is the code, shorter"""

_SPACES = " \t\n\r"
"""The spaces a code is trimmed of, as the three SDKs trim them"""


def _escaped_length(secret: str) -> int:
    """The longest a secret can be written, escaped as many times as is read: `\\"` doubles its backslashes at each
    level — and the last level may write the quote `\\u0022` —, `\\uXXXX` adds one at each level, a pair of them
    beyond the basic plane"""
    length = 0
    for char in secret:
        if " " <= char <= "~" and char not in "\"\\/'<>&":
            length += 1
        elif char in '"\\/':
            length += 2**_MAX_ESCAPE_LEVELS + 4
        else:
            length += (2 if ord(char) > 0xFFFF else 1) * (2 ** (_MAX_ESCAPE_LEVELS - 1) + 5)
    return length


def _redacted_head(text: str, secrets: list[str]) -> str:
    """The head of a text redacted, as long as the code needs. A window of the text is redacted, and only what lies a
    margin before its end is kept — the longest a secret can be written —: an occurrence that starts there ends inside
    the window, and is found whole. The window doubles until 200 characters come out after the spaces that lead; at
    its widest, what was kept is the code"""
    margin = max((_escaped_length(secret) for secret in secrets), default=0)
    lead = len(text) - len(text.lstrip(_SPACES))
    # a secret made of blanks only can lie in the blanks that lead: the window then starts with them
    start = 0 if any(secret.strip(_SPACES) == "" for secret in secrets) else max(0, lead - margin)
    size = _HEAD
    while True:
        window = text[start : start + size + margin]
        whole = start + size + margin >= len(text)
        kept = len(window) if whole else max(0, len(window) - margin)
        spans = [span for span in _spans_of(window, secrets) if span[0] < kept]
        read = _replaced(window[:kept], spans)
        if whole or size >= _MAX_WINDOW or len(read) - (lead - start) >= MAX_CODE_LENGTH:
            # the spaces before the window, as written: no more than a code can show
            return text[start - min(start, MAX_CODE_LENGTH) : start] + read
        size *= 2


_MAX_ESCAPE_LEVELS = 8
"""The deepest JSON encoding read: a request echoed inside a JSON text echoed in turn…"""

_HEX4 = re.compile(r"[0-9a-fA-F]{4}")


def _spans_of(text: str, secrets: list[str]) -> list[list[int]]:
    """The spans of every occurrence of a secret — as sent, or escaped by JSON encoders once or more (`\\"`, `\\/`,
    `\\n`, `\\uXXXX`…): the text is read as is, then unescaped level by level, each character keeping the span it
    comes from, and every occurrence of every secret is found, overlapping ones included"""
    spans: list[list[int]] = []
    # the body as is: each character its own span, no table needed
    view, starts, ends = text, None, None
    for _ in range(_MAX_ESCAPE_LEVELS + 1):
        for secret in secrets:
            # found in order: an occurrence that overlaps the one before extends it
            run: list[int] | None = None
            at = view.find(secret)
            while at != -1:
                last = at + len(secret) - 1
                span = [at if starts is None else starts[at], last + 1 if ends is None else ends[last]]
                if run is not None and span[0] <= run[1]:
                    run[1] = span[1]
                else:
                    run = span
                    spans.append(run)
                at = view.find(secret, at + 1)
        if "\\" not in view:
            break
        view, starts, ends = _unescaped(view, starts, ends)
    return spans


def _unescaped(text: str, starts: list[int] | None, ends: list[int] | None) -> tuple[str, list[int], list[int]]:
    """The text with one level of JSON escapes read — a pair of `\\u` escapes beyond the basic plane read as one
    character —, each character with the span of the body it comes from (`None`: the body as is)"""
    chars: list[str] = []
    next_starts: list[int] = []
    next_ends: list[int] = []
    i = 0
    while i < len(text):
        value, length = text[i], 1
        if value == "\\" and text[i + 1 : i + 2] == "u" and _HEX4.fullmatch(text[i + 2 : i + 6]):
            value, length = _code_point(text, i)
        elif value == "\\" and text[i + 1 : i + 2] in _ESCAPES:
            value, length = _ESCAPES[text[i + 1]], 2
        chars.append(value)
        next_starts.append(i if starts is None else starts[i])
        next_ends.append(i + length if ends is None else ends[i + length - 1])
        i += length
    return "".join(chars), next_starts, next_ends


def _code_point(text: str, i: int) -> tuple[str, int]:
    """The character a `\\uXXXX` escape at `i` stands for, with the escape that follows when they make a pair"""
    code = int(text[i + 2 : i + 6], 16)
    low = text[i + 8 : i + 12]
    if (
        0xD800 <= code <= 0xDBFF
        and text[i + 6 : i + 8] == "\\u"
        and _HEX4.fullmatch(low)
        and 0xDC00 <= int(low, 16) <= 0xDFFF
    ):
        return chr(0x10000 + ((code - 0xD800) << 10) + (int(low, 16) - 0xDC00)), 12
    return chr(code), 6


def _replaced(text: str, spans: list[list[int]]) -> str:
    """The text with the union of the spans replaced by `[redacted]`"""
    merged: list[list[int]] = []
    for start, end in sorted(spans):
        if merged and start <= merged[-1][1]:
            merged[-1][1] = max(merged[-1][1], end)
        else:
            merged.append([start, end])
    parts: list[str] = []
    cursor = 0
    for start, end in merged:
        parts.append(text[cursor:start] + "[redacted]")
        cursor = end
    return "".join(parts) + text[cursor:]


def _query_string(query: Query | None) -> str:
    if not query:
        return ""
    pairs: list[str] = []
    for key, value in query.items():
        if value is None:
            continue
        text = ("true" if value else "false") if isinstance(value, bool) else str(value)
        pairs.append(f"{quote(key, safe='')}={quote(text, safe='')}")
    return "?" + "&".join(pairs) if pairs else ""


def _encode(body: object) -> bytes:
    """Compact JSON, unicode and slashes kept as they are; `NaN` / `Infinity` are not JSON and are refused"""
    return json.dumps(body, ensure_ascii=False, separators=(",", ":"), allow_nan=False).encode("utf-8")


def _decode(text: str) -> Any:
    """Strict JSON: `NaN` / `Infinity`, which Python would accept, are not JSON — nor is a nesting too deep to read"""
    try:
        return json.loads(text, parse_constant=_not_json)
    except RecursionError as error:
        raise ValueError("JSON nested too deep") from error


def _not_json(constant: str) -> Any:
    raise ValueError(f"{constant} is not JSON")


def _error_head(text: str) -> dict[str, object] | None:
    """The error a broken body starts with, or `None`: its `message`, a JSON string read to its closing quote"""
    head = _ERROR_HEAD.match(text)
    if head is None:
        return None
    try:
        message, _ = json.JSONDecoder().raw_decode(text, head.end() - 1)
    except ValueError:
        return None
    return {"error": True, "message": message}


_SPACE = r"[ \t\n\r]*"
_ERROR_HEAD = re.compile(
    rf'{_SPACE}\{{{_SPACE}"error"{_SPACE}:{_SPACE}true{_SPACE},{_SPACE}"message"{_SPACE}:{_SPACE}"'
)
"""The start of a v4 error the API can follow with more — a second JSON, a page: its `message` is the code that
counts"""


def _error_code(text: str) -> str | None:
    """The stable `message` of an API error body `{ error: true, message, code }` — or of one the API followed with
    more —; `None` when the body is not one, or carries an empty `message`"""
    try:
        decoded = _decode(text)
    except ValueError:
        decoded = _error_head(text)
    if not isinstance(decoded, dict) or decoded.get("error") is not True:
        return None
    message = decoded.get("message")
    if not isinstance(message, str) or message == "":
        return None
    return message


def _raw_body(text: str, response: Response, redact: Callable[[str], str]) -> str:
    """Raw body, or the reason phrase, or the status as text — never empty, redacted before it is trimmed"""
    trimmed = redact(text).strip(_SPACES)
    if trimmed != "":
        return trimmed
    return redact(response.reason) if response.reason != "" else str(response.status)
