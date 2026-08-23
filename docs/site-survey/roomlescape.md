# 룸엘이스케이프 (`roomlescape`)

- 지역: 홍대
- 어댑터: `revmake`
- 조사일: 2026-08-23 (**문헌 조사** — 실사이트 접속 불가)

## 조사 결과

| 항목 | 값 |
|------|-----|
| 예약 현황 URL | `http://www.roomlescape.com/home.php?go=rev.make&themeSeq={테마}` |
| 날짜 파라미터 | rev_days 로 추정 (동일 계열 관행) — **실측 확인 필요** |
| 응답 형태 | 서버 렌더링 PHP (동일 계열) |
| 문자 인코딩 | EUC-KR 가능성 있음 → 자동 판별 |
| 테마 식별자 출처 | themeSeq 로 지정. 확인된 값은 5 하나뿐 → 목록 보강 필요 |
| 예약가능 판정 | li a 에 class='end' 가 **없는** 경우 |
| 마감 판정 | li a.end |
| 로그인 필요 | 불필요 |
| 하루치 요청 수 | themeSeq 당 1회 |
| 지점/테마 | themeSeq=5 (베니) 만 확인됨 |

## 근거

akns27/roomescape-insight `theme-data.jsx`

## 검증 상태

**미검증.** 이 세션은 대상 호스트에 접근할 수 없다(egress 정책 403).
위 내용은 공개된 제3자 크롤러 구현에서 확인한 것이며, 실사이트 응답으로 확인하지 않았다.

실측 방법:

```bash
python scripts/capture_fixture.py --site revmake --name roomlescape-live "<위 URL>"
```

캡처 후 기존 테스트를 실사이트 fixture 로 돌리면 차이가 곧바로 드러난다.
