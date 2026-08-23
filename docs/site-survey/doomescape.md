# 둠이스케이프 (`doomescape`)

- 지역: 인천 (실측 확인)
- 어댑터: `revmake`
- 조사일: 2026-08-23 (실사이트 접속)

## 조사 결과

| 항목 | 값 |
|------|-----|
| 예약 현황 URL | `https://doomescape.com/layout/res/home.php?go=rev.make&s_zizum={지점}&rev_days=YYYY-MM-DD` |
| 날짜 파라미터 | rev_days (YYYY-MM-DD) |
| 응답 형태 | 서버 렌더링 PHP. 평문 GET 으로 충분 |
| 문자 인코딩 | UTF-8 (구형 EUC-KR 아님) |
| 테마 식별자 출처 | `div.info_box` 하나가 테마 하나. 테마명은 `.tit .name` |
| 예약가능 판정 | `.time li` 안의 `span.txt` 가 "예약가능" (예약 링크 `a[href]` 동반) |
| 마감 판정 | 같은 `span.txt` 가 "예약마감" (링크 없음) |
| 로그인 필요 | 불필요 |
| 하루치 요청 수 | **지점당 1회** (2지점 → 하루 2요청) |
| robots.txt | `User-agent:* / Allow:/` — 전면 허용 |
| 지점/테마 | s_zizum=1 (1호점, 테마 4), 2 (2호점, 테마 4). DTH점(부평)은 미반영 |

## 검증 상태

**검증 완료.** `scripts/verify_live.py` 로 실사이트 응답을 파싱해 확인했다.

2026-08-24 기준 2요청으로 68슬롯(예약가능 45 / 마감 23), 8테마 파싱
