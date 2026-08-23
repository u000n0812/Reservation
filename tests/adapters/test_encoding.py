"""T4 — 인코딩 판별/디코딩."""

from __future__ import annotations

import pytest

from escape_alert.adapters.encoding import decode_html, normalize_encoding, sniff_encoding

CP949_PAGE = (
    '<html><head><meta http-equiv="Content-Type" content="text/html; charset=euc-kr">'
    "</head><body><h3>지하 실험실</h3></body></html>"
).encode("cp949")
UTF8_PAGE = (
    '<html><head><meta charset="utf-8"></head><body><h3>비밀의 방</h3></body></html>'
).encode()


@pytest.mark.parametrize(
    ("declared", "expected"),
    [
        ("EUC-KR", "cp949"),
        ("euc-kr", "cp949"),
        ("ks_c_5601-1987", "cp949"),
        ("MS949", "cp949"),
        ("utf8", "utf-8"),
        ("UTF-8", "utf-8"),
        (None, None),
        ("", None),
    ],
)
def test_normalize_encoding(declared: str | None, expected: str | None) -> None:
    assert normalize_encoding(declared) == expected


def test_sniff_reads_meta_charset() -> None:
    assert sniff_encoding(CP949_PAGE) == "cp949"
    assert sniff_encoding(UTF8_PAGE) == "utf-8"
    assert sniff_encoding(b"<html><body>no declaration</body></html>") is None


def test_decode_cp949_keeps_korean_intact() -> None:
    # 인코딩을 틀리면 테마명이 깨지고, 그러면 SlotKey 가 매번 달라져 감지가 통째로 망가진다.
    text, encoding = decode_html(CP949_PAGE)
    assert encoding == "cp949"
    assert "지하 실험실" in text


def test_decode_utf8() -> None:
    text, encoding = decode_html(UTF8_PAGE)
    assert encoding == "utf-8"
    assert "비밀의 방" in text


def test_header_declaration_is_used_when_body_has_none() -> None:
    raw = "<html><body>지구별</body></html>".encode("cp949")
    text, encoding = decode_html(raw, declared="EUC-KR")
    assert (encoding, "지구별" in text) == ("cp949", True)


def test_body_declaration_beats_wrong_header() -> None:
    text, encoding = decode_html(CP949_PAGE, declared="utf-8")
    assert encoding == "cp949"
    assert "지하 실험실" in text


def test_falls_back_when_declaration_is_wrong() -> None:
    raw = "<html><head><meta charset=utf-8></head><body>지구별</body></html>".encode("cp949")
    text, encoding = decode_html(raw)
    assert encoding == "cp949"
    assert "지구별" in text


def test_unknown_encoding_name_does_not_raise() -> None:
    raw = b'<html><head><meta charset="bogus-9999"></head><body>hello</body></html>'
    text, encoding = decode_html(raw)
    assert encoding == "utf-8"
    assert "hello" in text


def test_undecodable_bytes_degrade_instead_of_raising() -> None:
    text, encoding = decode_html(b"\xff\xfe\xff\xfe plain")
    assert encoding == "utf-8+replace"
    assert "plain" in text
