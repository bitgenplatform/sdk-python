"""The HTTP layer against the fake transport: headers, URL, query, bodies, answers and errors."""

from __future__ import annotations

import json
import re
import time
from collections.abc import Callable

import pytest

from bitgen import VERSION, BitgenError
from bitgen._http.client import HttpClient
from bitgen._http.transport import TransportError
from tests.fake_transport import FakeTransport


@pytest.fixture
def transport() -> FakeTransport:
    return FakeTransport()


@pytest.fixture
def http(transport: FakeTransport) -> HttpClient:
    return HttpClient(
        transport, "org-uuid", "SECRET-KEY", "https://api.example.test", 30.0, f"bitgen-sdk-python/{VERSION}"
    )


def test_sends_the_exact_headers_and_url(http: HttpClient, transport: FakeTransport) -> None:
    transport.will_answer(200, '{"ok":true}')
    assert http.get("/asset") == {"ok": True}

    request = transport.last()
    assert request.method == "GET"
    assert request.url == "https://api.example.test/asset"
    assert request.headers == {
        "Content-Type": "application/json",
        "Accept": "application/json",
        "User-Agent": f"bitgen-sdk-python/{VERSION}",
        "BITGEN-Scope": "org-uuid",
        "Api-key": "SECRET-KEY",
    }
    assert request.body is None
    assert request.timeout == 30.0
    assert http.scope == "org-uuid"


def test_query_string_skips_nones_and_writes_booleans_as_words(http: HttpClient, transport: FakeTransport) -> None:
    http.get(
        "/customer", {"offset": 0, "limit": 50, "includeClosed": True, "strict": False, "manager": None, "q": "a b&c"}
    )
    assert (
        transport.last().url
        == "https://api.example.test/customer?offset=0&limit=50&includeClosed=true&strict=false&q=a%20b%26c"
    )

    http.get("/customer", {"manager": None})
    assert transport.last().url == "https://api.example.test/customer"

    http.get("/custody/u/portfolio", {"asset": "a/b"})
    assert transport.last().url == "https://api.example.test/custody/u/portfolio?asset=a%2Fb"


def test_bodies_are_compact_json_with_unicode_and_slashes_kept(http: HttpClient, transport: FakeTransport) -> None:
    transport.will_answer(201, '{"uuid":"u"}')
    assert http.post("/bank", {"amount": "100.00", "message": "BTGN/42 é", "user": None}) == {"uuid": "u"}
    assert transport.last().method == "POST"
    assert transport.last().body == '{"amount":"100.00","message":"BTGN/42 é","user":null}'.encode()

    http.put("/staking/p/rewards", {})
    assert transport.last().body == b"{}"

    http.patch("/webhook/security/o/regenerate")
    assert transport.last().method == "PATCH"
    assert transport.last().body is None

    http.delete("/webhooks/s")
    assert transport.last().method == "DELETE"
    assert transport.last().body is None


def test_empty_body_and_204_give_none(http: HttpClient, transport: FakeTransport) -> None:
    transport.will_answer(204, "ignored")
    assert http.post("/webhooks/s") is None
    transport.will_answer(200, "  ")
    assert http.get("/x") is None
    transport.will_answer(200, "[]")
    assert http.put("/account/u", {"action": {}}) == []


def test_json_error_body_becomes_a_bitgen_error(http: HttpClient, transport: FakeTransport) -> None:
    transport.will_answer(416, '{"error":true,"message":"requested_amount_error","code":416}')
    with pytest.raises(BitgenError) as caught:
        http.put("/bank/u", {"amount": "50"})
    error = caught.value
    assert error.status == 416
    assert error.code == "requested_amount_error"
    assert str(error) == "requested_amount_error (HTTP 416)"
    assert error.__cause__ is None


@pytest.mark.parametrize(
    ("status", "body", "reason", "expected"),
    [
        pytest.param(
            502, "<html>Bad gateway</html>\n", "Bad Gateway", "<html>Bad gateway</html>", id="html error page"
        ),
        pytest.param(404, "", "Not Found", "Not Found", id="empty body with a reason"),
        pytest.param(404, "", "", "404", id="empty body, no reason"),
        pytest.param(302, "", "Found", "Found", id="redirect, never followed"),
        pytest.param(500, '{"error":true}', "Internal Server Error", '{"error":true}', id="json without message"),
        pytest.param(
            500,
            '{"error":true,"message":123}',
            "Internal Server Error",
            '{"error":true,"message":123}',
            id="json with a non-string message",
        ),
        pytest.param(
            500,
            '{"error":true,"message":""}',
            "Internal Server Error",
            '{"error":true,"message":""}',
            id="json with an empty message",
        ),
        pytest.param(200, "not json at all", "OK", "not json at all", id="2xx that is not json"),
    ],
)
def test_non_json_empty_and_redirect_answers_keep_the_raw_text_or_the_reason(
    http: HttpClient, transport: FakeTransport, status: int, body: str, reason: str, expected: str
) -> None:
    transport.will_answer(status, body, reason)
    with pytest.raises(BitgenError) as caught:
        http.get("/x")
    assert caught.value.status == status
    assert caught.value.code == expected


def test_error_code_is_capped_at_200_characters(http: HttpClient, transport: FakeTransport) -> None:
    transport.will_answer(400, json.dumps({"error": True, "message": "x" * 250, "code": 400}))
    with pytest.raises(BitgenError) as caught:
        http.get("/x")
    assert len(caught.value.code) == 200
    transport.will_answer(502, "é" * 250)
    with pytest.raises(BitgenError) as caught:
        http.get("/x")
    assert caught.value.code == "é" * 200


def test_the_key_is_redacted_from_a_code_that_echoes_it(http: HttpClient, transport: FakeTransport) -> None:
    transport.will_answer(502, "proxy error: Api-key: SECRET-KEY, BITGEN-Scope: org-uuid")
    with pytest.raises(BitgenError) as caught:
        http.get("/x")
    assert caught.value.code == "proxy error: Api-key: [redacted], BITGEN-Scope: org-uuid"
    transport.will_answer(400, '{"error":true,"message":"bad SECRET-KEY","code":400}')
    with pytest.raises(BitgenError) as caught:
        http.get("/x")
    assert caught.value.code == "bad [redacted]"
    transport.will_answer(200, "SECRET-KEY is not json")
    with pytest.raises(BitgenError) as caught:
        http.get("/x")
    assert caught.value.code == "[redacted] is not json"
    # a placeholder key (shorter than any credential) is not redacted: the codes of the API stay readable
    short = HttpClient(transport, "org-uuid", "k", "https://api.example.test", 30.0, "ua")
    transport.will_answer(404, '{"error":true,"message":"unknown_asset","code":404}')
    with pytest.raises(BitgenError) as caught:
        short.get("/x")
    assert caught.value.code == "unknown_asset"
    transport.will_answer(502, "proxy error: Api-key: 1234567")
    with pytest.raises(BitgenError) as caught:
        HttpClient(transport, "o", "1234567", "https://api.example.test", 30.0, "ua").get("/x")
    assert caught.value.code == "proxy error: Api-key: 1234567"
    transport.will_answer(502, "proxy error: Api-key: 12345678")
    with pytest.raises(BitgenError) as caught:
        HttpClient(transport, "o", "12345678", "https://api.example.test", 30.0, "ua").get("/x")
    assert caught.value.code == "proxy error: Api-key: [redacted]"


def test_json_is_strict_both_ways(http: HttpClient, transport: FakeTransport) -> None:
    # NaN and Infinity are Python extensions, not JSON: an answer made of them is not an answer of the API
    transport.will_answer(200, "NaN")
    with pytest.raises(BitgenError) as caught:
        http.get("/x")
    assert (caught.value.status, caught.value.code) == (200, "NaN")
    transport.will_answer(500, '{"error":true,"message":Infinity}')
    with pytest.raises(BitgenError) as caught:
        http.get("/x")
    assert caught.value.code == '{"error":true,"message":Infinity}'
    # and they are never sent
    with pytest.raises(ValueError):
        http.post("/x", {"amount": float("nan")})
    assert len(transport.requests) == 2


def test_invalid_utf8_in_a_body_is_replaced_never_raised(http: HttpClient, transport: FakeTransport) -> None:
    transport.will_answer(502, b"\xff\xfe bad bytes")
    with pytest.raises(BitgenError) as caught:
        http.get("/x")
    assert caught.value.status == 502
    assert caught.value.code == "�� bad bytes"


def test_no_http_answer_becomes_status_zero_with_the_transport_error_as_cause(
    http: HttpClient, transport: FakeTransport
) -> None:
    transport.will_fail(TransportError("request_timeout", "TimeoutError: timed out"))
    with pytest.raises(BitgenError) as caught:
        http.get("/hang")
    error = caught.value
    assert error.status == 0
    assert error.code == "request_timeout"
    assert str(error) == "request_timeout (HTTP 0)"
    assert isinstance(error.__cause__, TransportError)

    transport.will_fail(TransportError("network_error", "gaierror: [Errno -2] Name or service not known"))
    with pytest.raises(BitgenError) as caught:
        http.get("/x")
    assert caught.value.code == "network_error"
    assert "SECRET-KEY" not in str(caught.value) + str(caught.value.__cause__)


PEM = (
    "-----BEGIN PRIVATE KEY-----\nMIIEvQIBADANBgkqhkiG9w0BAQEFAASC/+abcdEFGHijklMNOPqrstUVWXyz0123456789/+ABCD\n"
    "Zm9vYmFyYmF6cXV4LyszNDU2Nzg5MDEyMzQ1Njc4OTAxMjM0NTY3ODkwMTIz/+Q2Nzg5\n-----END PRIVATE KEY-----"
)


def test_a_body_broken_after_a_v4_error_answers_the_code_of_that_error(
    http: HttpClient, transport: FakeTransport
) -> None:
    transport.will_answer(
        423,
        '{"error":true,"message":"identity_not_renewable","code":423}'
        '{"error":true,"message":"EntityManager is closed"}<html>500</html>',
    )
    with pytest.raises(BitgenError) as caught:
        http.get("/x")
    assert (caught.value.status, caught.value.code) == (423, "identity_not_renewable")


def _u(char: str) -> str:
    units = char.encode("utf-16-be").hex()
    return "".join(f"\\u{units[i : i + 4]}" for i in range(0, len(units), 4))


def _json(text: str) -> str:
    return json.dumps(text, ensure_ascii=False)[1:-1]


def _php(text: str) -> str:
    return "".join(_u(char) if ord(char) > 0x7E else char for char in _json(text).replace("/", "\\/"))


def _upper(match: re.Match[str]) -> str:
    return "\\u" + match.group(1).upper()


ENCODERS: dict[str, Callable[[str], str]] = {
    "json": _json,
    "slashes": lambda text: _json(text).replace("/", "\\/"),
    "php": _php,
    "symfony": lambda text: "".join(
        _u(char) if char in "<>'&" else char for char in _php(text).replace('\\"', "\\u0022")
    ),
    "upper": lambda text: re.sub(r"\\u([0-9a-f]{4})", _upper, _php(text)),
    "twice": lambda text: _json(_php(text)),
    "eight": lambda text: _json(_json(_json(_json(_json(_json(_json(_php(text)))))))),
}
PASSWORD = "mot\"de\\passe-é😀/42<'&>fin"


@pytest.mark.parametrize("encoder", ENCODERS)
@pytest.mark.parametrize("secret", [PEM, PASSWORD, 'a-secret-that-ends-escaped/é"'])
def test_a_secret_echoed_escaped_whatever_the_encoder_and_however_many_times_is_redacted_whole(
    http: HttpClient, transport: FakeTransport, encoder: str, secret: str
) -> None:
    assert ENCODERS[encoder](secret) != secret
    transport.will_answer(400, f"refused {ENCODERS[encoder](secret)} end")
    with pytest.raises(BitgenError) as caught:
        http.post("/x", {"secret": secret}, secrets=(secret,))
    assert caught.value.code == "refused [redacted] end"


def test_a_secret_that_holds_another_one_is_redacted_whole(transport: FakeTransport) -> None:
    keyed = HttpClient(transport, "org-uuid", "Hunter2Hunter2", "https://api.example.test", 30.0, "ua")
    transport.will_answer(400, "refused Hunter2Hunter2-Secret-Suffix")
    with pytest.raises(BitgenError) as caught:
        keyed.post("/x", {}, secrets=("Hunter2Hunter2-Secret-Suffix",))
    assert caught.value.code == "refused [redacted]"


@pytest.mark.parametrize(
    ("echo", "secrets", "code"),
    [
        ("AAAAbbbbCCCCddddEEEE", ("AAAAbbbbCCCC", "CCCCddddEEEE"), "refused [redacted]"),
        ("abcabcabcabcabcabc", ("abcabcabcabc",), "refused [redacted]"),
        ("x Tr0ub4dor&3   after", ("Tr0ub4dor&3  ",), "refused x [redacted] after"),
    ],
)
def test_overlapping_secrets_and_a_secret_ending_with_spaces_are_redacted_whole(
    http: HttpClient, transport: FakeTransport, echo: str, secrets: tuple[str, ...], code: str
) -> None:
    transport.will_answer(400, f"refused {echo}")
    with pytest.raises(BitgenError) as caught:
        http.post("/x", {}, secrets=secrets)
    assert caught.value.code == code
    transport.will_answer(200, f"refused {echo}")  # a 2xx that is not JSON: redacted before it is trimmed too
    with pytest.raises(BitgenError) as caught:
        http.post("/x", {}, secrets=secrets)
    assert caught.value.code == code


def test_redacting_stays_linear(http: HttpClient, transport: FakeTransport) -> None:
    started = time.monotonic()
    transport.will_answer(400, "Old" + "\\" * 40000)
    with pytest.raises(BitgenError) as caught:
        http.post("/x", {}, secrets=('Old\\"Passw0rd!', "\\\\abcdefgh"))
    assert caught.value.code == ("Old" + "\\" * 40000)[:200]
    secret = "é/" * 3000 + "a" * 200000
    transport.will_answer(400, f"refused x{secret}")
    with pytest.raises(BitgenError) as caught:
        http.post("/x", {}, secrets=(secret,))
    assert caught.value.code == "refused x[redacted]"
    assert time.monotonic() - started < 10


def test_a_body_too_deep_to_read_is_a_bitgen_error(
    http: HttpClient, transport: FakeTransport, monkeypatch: pytest.MonkeyPatch
) -> None:
    # how deep Python reads depends on its version and on the stack of the machine: the limit is forced here
    def too_deep(*_args: object, **_kwargs: object) -> object:
        raise RecursionError

    monkeypatch.setattr(json, "loads", too_deep)
    for status in (400, 200):
        transport.will_answer(status, "[[]]")
        with pytest.raises(BitgenError) as caught:
            http.get("/x")
        assert caught.value.status == status


def test_an_error_nested_very_deep_is_a_bitgen_error(http: HttpClient, transport: FakeTransport) -> None:
    transport.will_answer(400, "[" * 100000 + "]" * 100000)
    with pytest.raises(BitgenError) as caught:
        http.get("/x")
    assert caught.value.status == 400


def test_a_byte_order_mark_is_dropped_from_a_raw_body(http: HttpClient, transport: FakeTransport) -> None:
    transport.will_answer(502, "\ufeffproxy page")
    with pytest.raises(BitgenError) as caught:
        http.get("/x")
    assert caught.value.code == "proxy page"


@pytest.mark.parametrize(
    ("body", "code"),
    [
        ("Hunter2Hunter2" * 6000 + " end", "[redacted] end"),
        (" " * 70000 + "Hunter2Hunter2 end", "[redacted] end"),
    ],
)
def test_a_body_that_the_redaction_shortens_is_read_further_never_cut_inside_a_secret(
    http: HttpClient, transport: FakeTransport, body: str, code: str
) -> None:
    transport.will_answer(400, body)
    with pytest.raises(BitgenError) as caught:
        http.post("/x", {}, secrets=("Hunter2Hunter2",))
    assert caught.value.code == code


def test_a_page_of_several_megabytes_full_of_backslashes_is_read_in_its_head_only(
    http: HttpClient, transport: FakeTransport
) -> None:
    started = time.monotonic()
    transport.will_answer(502, "<p>C:\\Users\\x</p>" * 250000)
    with pytest.raises(BitgenError) as caught:
        http.post("/x", {}, secrets=("C:\\Users\\secret",))
    assert caught.value.code == ("<p>C:\\Users\\x</p>" * 20)[:200]
    assert time.monotonic() - started < 3


_ALPHABET = "Zq7Xw2Lp0123456789abcdefghijklmnopqrstuvwxyzABCDEFGHIJKLMNOPQRSTUVWXYZ"
KEY = "".join(_ALPHABET[(i * 7) % 62] for i in range(1000))
LONG = KEY * 5
PASTED = (KEY * 4)[:3900]
QUOTED = "tok_Zq7Xw2Lp" + '"' * 700


def _times(text: str, times: int) -> str:
    for _ in range(times):
        text = json.dumps(text, ensure_ascii=False)
    return text


def _accents() -> str:
    encoded = _php("é" * 100)
    for _ in range(6):
        encoded = _json(encoded)
    return encoded


@pytest.mark.parametrize(
    ("body", "secrets", "code"),
    [
        (" " * (65536 + 12000 - 400) + KEY + " tail", [KEY], "[redacted] tail"),
        (" " * (65536 + 12000 - 400) + "x" * 198 + KEY + " tail", [KEY], ("x" * 198 + "[redacted] tail")[:200]),
        (KEY * 100, [KEY], "[redacted]"),
        (json.dumps({"error": True, "message": KEY * 100}), [KEY], "[redacted]"),
        (" " * 70000 + LONG + " tail", [LONG], "[redacted] tail"),
        (PASTED + "😀" * 150 + "b" * 10000, [PASTED], "[redacted]" + "😀" * 150 + "b" * 40),
        ("a" * 8_000_000, ["aaaaaaaa"], "[redacted]"),
        ("a" * 2_000_000 + " end", ["aaaaaaaa"], "[redacted]"),  # past the widest window, nothing is read
        ("a" * 262150 + " Hunter2Hunter2 " + "x" * 1000, ["aaaaaaaa", "Hunter2Hunter2", "z" * 100], "[redacted]"),
        (" " * 2_000_000 + "\\x", ["Hunter2Hunter2"], "\\x"),
    ],
)
def test_a_secret_at_the_edge_of_the_window_read_is_redacted_whole_and_the_window_is_bounded(
    http: HttpClient, transport: FakeTransport, body: str, secrets: list[str], code: str
) -> None:
    started = time.monotonic()
    transport.will_answer(400, body)
    with pytest.raises(BitgenError) as caught:
        http.post("/x", {}, secrets=tuple(secrets))
    assert caught.value.code == code
    assert time.monotonic() - started < 5


@pytest.mark.parametrize(
    ("body", "secret", "leak"),
    [
        (" " * 65304 + _times('Hunter2!""""""', 6), 'Hunter2!""""""', "Hunter2!"),
        (_times(QUOTED, 7), QUOTED, "tok_Zq7Xw2Lp"),
        (json.dumps({"error": True, "message": _times(QUOTED, 6)}), QUOTED, "tok_Zq7Xw2Lp"),
        (" " * 70000 + _accents() + " tail", "é" * 100, "u00e9"),
    ],
)
def test_a_secret_escaped_up_to_8_times_at_the_edge_of_the_window_never_shows(
    http: HttpClient, transport: FakeTransport, body: str, secret: str, leak: str
) -> None:
    transport.will_answer(400, body)
    with pytest.raises(BitgenError) as caught:
        http.post("/x", {}, secrets=(secret,))
    assert "[redacted]" in caught.value.code
    assert leak not in caught.value.code, caught.value.code


def _hex_quot(text: str) -> str:
    """Escaped once more, `"` as `\\u0022`, as Symfony does"""
    return "".join("\\u0022" if char == '"' else _json(char) for char in text)


def _longest_echo(secret: str, first: Callable[[str], str]) -> str:
    """An echo as long as a secret can be written: escaped 7 times, then once more the Symfony way"""
    encoded = first(secret)
    for _ in range(6):
        encoded = _json(encoded)
    return _hex_quot(encoded)


@pytest.mark.parametrize(("secret", "first"), [("abcdefghij" + '"' * 16, _json), ("ab" + "é" * 30 + '"', _php)])
def test_an_echo_that_starts_just_before_the_margin_of_the_window_and_ends_in_it_is_redacted_whole(
    http: HttpClient, transport: FakeTransport, secret: str, first: Callable[[str], str]
) -> None:
    transport.will_answer(400, " " * 3896 + "x" * 199 + _longest_echo(secret, first) + "z" * 20000)
    with pytest.raises(BitgenError) as caught:
        http.post("/x", {}, secrets=(secret,))
    assert caught.value.code == "x" * 199 + "["


def test_a_broken_v4_error_with_a_message_of_millions_of_characters_is_read(
    http: HttpClient, transport: FakeTransport
) -> None:
    started = time.monotonic()
    transport.will_answer(400, '{"error":true,"message":"' + "a" * 12_000_000 + '"} trailing')
    with pytest.raises(BitgenError) as caught:
        http.get("/x")
    assert caught.value.code == "a" * 200
    assert time.monotonic() - started < 1
    # the code of a v4 error is not trimmed: its spaces stay, as the API wrote them
    transport.will_answer(400, json.dumps({"error": True, "message": " " * 300 + "x"}))
    with pytest.raises(BitgenError) as caught:
        http.get("/x")
    assert caught.value.code == " " * 200
    transport.will_answer(400, json.dumps({"error": True, "message": "\t" * 1100 + "x"}))
    with pytest.raises(BitgenError) as caught:
        http.post("/x", {}, secrets=("\t" * 8,))  # a secret made of blanks only, in the blanks that lead
    assert caught.value.code == "[redacted]x"
    transport.will_answer(400, json.dumps({"error": True, "message": "\n" * 30 + "invalid_amount"}))
    with pytest.raises(BitgenError) as caught:
        http.get("/x")
    assert caught.value.code == "\n" * 30 + "invalid_amount"


def test_the_reason_phrase_of_a_status_is_redacted_too(transport: FakeTransport) -> None:
    keyed = HttpClient(transport, "org-uuid", "sk_live_0123456789abcdef", "https://api.example.test", 30.0, "ua")
    transport.will_answer(502, "", reason="Bad sk_live_0123456789abcdef")
    with pytest.raises(BitgenError) as caught:
        keyed.get("/x")
    assert caught.value.code == "Bad [redacted]"


def test_only_the_spaces_of_json_are_trimmed(http: HttpClient, transport: FakeTransport) -> None:
    for status in (400, 200):
        transport.will_answer(status, "\u00a0abc\u00a0" if status == 400 else "\u00a0")
        with pytest.raises(BitgenError) as caught:
            http.get("/x")
        assert caught.value.code == ("\u00a0abc\u00a0" if status == 400 else "\u00a0")


def test_a_secret_shorter_than_8_characters_is_left_alone(http: HttpClient, transport: FakeTransport) -> None:
    transport.will_answer(400, "refused 😀😀😀😀")
    with pytest.raises(BitgenError) as caught:
        http.post("/x", {}, secrets=("😀😀😀😀",))
    assert caught.value.code == "refused 😀😀😀😀"


@pytest.mark.parametrize(
    ("body", "code"),
    [
        (
            '{"error":true,"message":"required_index_missing::oldPassword","code":400}<br/>Warning',
            "required_index_missing::oldPassword",
        ),
        ('\ufeff{"error":true,"message":"invalid_amount","code":416}', "invalid_amount"),
        ('{"message":"foo"}', '{"message":"foo"}'),
        ('{"error":true,"message":"say \\"hi\\"","code":400}junk', 'say "hi"'),
        ('{"error":true,"message":"","code":400}', '{"error":true,"message":"","code":400}'),
        ('{"error":true,"message":"bad\\x","code":400}<br/>', '{"error":true,"message":"bad\\x","code":400}<br/>'),
    ],
)
def test_the_code_of_a_v4_error_is_read_whatever_its_letters_anything_else_stays_raw_text(
    http: HttpClient, transport: FakeTransport, body: str, code: str
) -> None:
    transport.will_answer(400, body)
    with pytest.raises(BitgenError) as caught:
        http.get("/x")
    assert caught.value.code == code


def test_a_secret_echoed_as_sent_is_redacted_whole(http: HttpClient, transport: FakeTransport) -> None:
    password = "motdepaésse-hors-du-secret/42<'&>suite-du-secret"
    transport.will_answer(400, f"refused {password}")
    with pytest.raises(BitgenError) as caught:
        http.post("/x", {"password": password}, secrets=(password,))
    assert caught.value.code == "refused [redacted]"
