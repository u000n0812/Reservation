# 지구별방탈출 (`jigubyeol`)

- 지역: 홍대
- 어댑터: `earthstar`
- 조사일: 2026-08-23 (**문헌 조사** — 실사이트 접속 불가)

## 조사 결과

| 항목 | 값 |
|------|-----|
| 예약 현황 URL | `https://www.xn--2e0b040a4xj.com/reservation?branch={지점}&theme={테마}&date=YYYY-MM-DD` |
| 날짜 파라미터 | date (YYYY-MM-DD) |
| 응답 형태 | 정적 HTML (일반 fetch 로 충분, JS 렌더링 불필요) |
| 문자 인코딩 | UTF-8 (추정) |
| 테마 식별자 출처 | 요청 파라미터 theme 로 지정. 응답에 테마명 없음 → 설정에 목록 보유 |
| 예약가능 판정 | div.res-times-btn > button 안의 label 텍스트 = '예약가능' |
| 마감 판정 | 같은 label 이 '예약가능' 이 아닌 값 |
| 로그인 필요 | 불필요 |
| 하루치 요청 수 | 지점×테마 당 1회 |
| 지점/테마 | 2=홍대어드벤처점, 4=홍대라스트시티점, 1=대구점(대상 외) |

## 근거

boostcampwm2023/web03-LockFestival `earthstar.crawler.ts`, f-lab-edu/escape `escape-data.json`

## 검증 상태

**미검증.** 이 세션은 대상 호스트에 접근할 수 없다(egress 정책 403).
위 내용은 공개된 제3자 크롤러 구현에서 확인한 것이며, 실사이트 응답으로 확인하지 않았다.

실측 방법:

```bash
python scripts/capture_fixture.py --site earthstar --name jigubyeol-live "<위 URL>"
```

캡처 후 기존 테스트를 실사이트 fixture 로 돌리면 차이가 곧바로 드러난다.
