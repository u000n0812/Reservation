# 지구별방탈출 (`jigubyeol`)

- 지역: 홍대
- 어댑터: `earthstar`
- 조사일: 2026-08-23 (실사이트 접속)

## 조사 결과

| 항목 | 값 |
|------|-----|
| 예약 현황 URL | `https://www.xn--2e0b040a4xj.com/reservation?branch={지점}&theme=&date=YYYY-MM-DD` |
| 날짜 파라미터 | date (YYYY-MM-DD) |
| 응답 형태 | 정적 HTML. 평문 GET 으로 충분(JS 렌더링 불필요) |
| 문자 인코딩 | UTF-8 |
| 테마 식별자 출처 | `theme` 을 비우면 지점의 전 테마가 한 페이지에. 테마명은 `.res-item h2` |
| 예약가능 판정 | `.res-times-btn > button` 의 `label` 이 "예약가능" |
| 마감 판정 | 같은 `label` 이 "예약불가" |
| 로그인 필요 | 불필요 |
| 하루치 요청 수 | **지점당 1회** (홍대 2지점 → 하루 2요청) |
| robots.txt | `User-agent: * / Disallow:` — 전면 허용 |
| 지점/테마 | 2=홍대어드벤처점(테마 6), 4=홍대라스트시티점(테마 8) |

## 검증 상태

**검증 완료.** `scripts/verify_live.py` 로 실사이트 응답을 파싱해 확인했다.

2026-08-24 기준 2요청으로 143슬롯(예약가능 60 / 마감 83), 14테마 파싱
