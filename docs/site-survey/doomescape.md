# 둠이스케이프 (`doomescape`)

- 지역: 참고자료상 인천 (확인 필요)
- 어댑터: `revmake`
- 조사일: 2026-08-23 (**문헌 조사** — 실사이트 접속 불가)

## 조사 결과

| 항목 | 값 |
|------|-----|
| 예약 현황 URL | `https://doomescape.com/layout/res/home.php?go=rev.make&s_zizum={지점}&rev_days=YYYY-MM-DD` |
| 날짜 파라미터 | rev_days (YYYY-MM-DD) |
| 응답 형태 | 서버 렌더링 PHP (동일 계열 사이트에서 axios GET/POST 로 수집 확인) |
| 문자 인코딩 | EUC-KR 가능성 있음 → 자동 판별 |
| 테마 식별자 출처 | 응답 HTML 에서 h3 로 추출 |
| 예약가능 판정 | li a 에 class='end' 가 **없는** 경우 |
| 마감 판정 | li a.end |
| 로그인 필요 | 불필요 |
| 하루치 요청 수 | 지점 당 1회 (지점 2곳 → 하루 2요청) |
| 지점/테마 | s_zizum=1 (1호점), 2 (2호점) |

## 근거

xlxhollywood/scrd-crawling `PointNineCrawling.java` (동일 솔루션), boostcampwm2023/web03-LockFestival `goldenkey.crawler.ts` (교차검증)

## 검증 상태

**미검증.** 이 세션은 대상 호스트에 접근할 수 없다(egress 정책 403).
위 내용은 공개된 제3자 크롤러 구현에서 확인한 것이며, 실사이트 응답으로 확인하지 않았다.

실측 방법:

```bash
python scripts/capture_fixture.py --site revmake --name doomescape-live "<위 URL>"
```

캡처 후 기존 테스트를 실사이트 fixture 로 돌리면 차이가 곧바로 드러난다.
