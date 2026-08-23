# 테스트 fixture 출처

| 폴더 / 파일 | 출처 | 실사이트 캡처 |
|-------------|------|---------------|
| `earthstar/jigubyeol-2-live.html`, `jigubyeol-4-live.html` | 지구별방탈출 예약 페이지 (2026-08-24 기준) | **예** |
| `revmake/doomescape-1-live.html`, `doomescape-2-live.html` | 둠이스케이프 예약 페이지 (2026-08-24 기준) | **예** |
| `revmake/layout-theme-box*.html`, `h3-*.html`, `layout-class-only.html` | 같은 솔루션의 **다른 배포본** 마크업 재구성 | 아니오 |
| `earthstar/malformed.html`, `no-times.html`, `no-sections.html`, `revmake/empty.html` | 엣지 케이스용 최소 재구성 | 아니오 |
| `fake_grid/` | 계약 스위트 검증용 테스트 더블 (실제 사이트 아님) | 해당 없음 |

## 실사이트 fixture

지구별·둠이스케이프의 주 fixture 는 `scripts/verify_live.py --save-fixtures` 로 받은 원문
그대로다. 파서는 이 원문으로 검증되며, 같은 어댑터가 다른 날짜의 실제 응답에서도
동일하게 동작하는 것을 확인했다.

`.meta.json` 에 요청 URL·상태 코드·인코딩·캡처 시각이 남아 있다.

## 재구성 fixture 가 남아 있는 이유

`revmake` 어댑터는 여러 카페가 공유하는 예약 솔루션을 다루는데, **배포 시점에 따라
마크업이 다르다.** 실측한 둠이스케이프는 `info_box` 레이아웃이지만, 같은 솔루션의
구형 배포본(포인트나인·황금열쇠 계열)은 `theme_box` 나 `h3` 구획을 쓴다.
그 경로와 EUC-KR 처리를 지키기 위해 재구성 fixture 를 남겨 둔다.
이 fixture 들은 "다른 배포본에서도 깨지지 않는다"를 지킬 뿐,
"그 카페들이 실제로 그렇게 생겼다"를 증명하지는 않는다.

## 룸엘이스케이프 fixture 가 없는 이유

`www.roomlescape.com` 은 모든 경로(`robots.txt` 포함)에 JS 쿠키 챌린지(CUPID)를 걸어 두어,
평문 HTTP 요청으로는 본문 대신 챌린지 스크립트만 돌아온다. 실제 브라우저로 렌더해야 하며,
이 세션의 Chromium 은 egress 프록시를 통한 HTTPS 연결이 되지 않아(모든 호스트에서
`ERR_CONNECTION_RESET`) 캡처하지 못했다. `cafes.yaml` 에 `requires_js: "true"` 로 표시해 두었고,
Stage 2 수집기가 브라우저 렌더링 경로로 처리한다.

## fixture 갱신

```bash
python scripts/verify_live.py --save-fixtures
```

교체 후 테스트가 깨지면 **그 차이가 곧 사이트 변경분**이다. 파서를 실제 구조에 맞춘다.
