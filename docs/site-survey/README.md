# 사이트 실측 조사 기록

각 대상 사이트의 예약 페이지 구조를 조사한 결과를 사이트별 파일로 남긴다.
파서를 쓰기 전에 반드시 이 문서를 먼저 채운다.

| 사이트 | 어댑터 | 실측 검증 |
|--------|--------|-----------|
| [지구별방탈출](./jigubyeol.md) | `earthstar` | **완료** |
| [둠이스케이프](./doomescape.md) | `revmake` | **완료** |
| [룸엘이스케이프](./roomlescape.md) | `revmake` | 미완 (JS 챌린지) |

## 네트워크

클라우드 환경의 network access 를 `Custom` 으로 바꾸고 세 도메인을 추가해 접근이 열렸다.
설정 방법은 [`../../README.md`](../../README.md) 의 "네트워크 차단 — 원인과 해소 방법" 참고.

주의: 허용 목록은 **HTTPS 기준**이다. `http://` 로 요청하면 같은 호스트라도
`Host not in allowlist` 403 이 돌아온다. `cafes.yaml` 의 `base_url` 은 반드시 `https://` 로 둔다.

## 실측 방법

```bash
python scripts/verify_live.py --save-fixtures          # 전체
python scripts/verify_live.py --cafe doomescape        # 한 곳만
python scripts/verify_live.py --date 2026-09-01        # 다른 날짜
```
