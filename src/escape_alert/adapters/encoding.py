"""HTML 바이트 → 문자열 디코딩.

대상 사이트 중 구형 PHP 사이트는 본문이 EUC-KR/CP949 일 수 있다.
잘못 디코딩하면 테마명이 깨져 SlotKey 가 매 수집마다 달라지고,
그 결과 취소 감지가 통째로 오작동한다. 그래서 인코딩 판별을 명시적으로 다룬다.
"""

from __future__ import annotations

import re

_META_CHARSET = re.compile(rb"""<meta[^>]+charset\s*=\s*["']?\s*([\w\-]+)""", re.IGNORECASE)
_XML_DECL = re.compile(rb"""<\?xml[^>]+encoding\s*=\s*["']([\w\-]+)["']""", re.IGNORECASE)

# 한국 사이트가 흔히 쓰는 별칭. cp949 는 euc-kr 의 상위집합이라 항상 cp949 로 승격한다.
_ALIASES = {
    "euc-kr": "cp949",
    "euckr": "cp949",
    "ks_c_5601-1987": "cp949",
    "ksc5601": "cp949",
    "ms949": "cp949",
    "utf8": "utf-8",
}
_FALLBACK_ORDER = ("utf-8", "cp949")


def normalize_encoding(name: str | None) -> str | None:
    if not name:
        return None
    key = name.strip().strip("\"'").lower()
    return _ALIASES.get(key, key or None)


def sniff_encoding(raw: bytes) -> str | None:
    """본문의 meta/xml 선언에서 인코딩을 읽는다. 선언이 없으면 None."""
    head = raw[:4096]
    for pattern in (_META_CHARSET, _XML_DECL):
        m = pattern.search(head)
        if m:
            return normalize_encoding(m.group(1).decode("ascii", "ignore"))
    return None


def decode_html(raw: bytes, declared: str | None = None) -> tuple[str, str]:
    """(디코딩된 문자열, 실제 사용한 인코딩) 을 돌려준다.

    우선순위: 본문 meta 선언 > HTTP 헤더 선언 > utf-8 > cp949.
    모두 실패하면 utf-8 로 손실 복구(replace)하되 그 사실을 인코딩 이름에 남긴다.
    """
    candidates: list[str] = []
    for name in (sniff_encoding(raw), normalize_encoding(declared)):
        if name and name not in candidates:
            candidates.append(name)
    for name in _FALLBACK_ORDER:
        if name not in candidates:
            candidates.append(name)

    for name in candidates:
        try:
            return raw.decode(name), name
        except (UnicodeDecodeError, LookupError):
            continue
    return raw.decode("utf-8", errors="replace"), "utf-8+replace"
