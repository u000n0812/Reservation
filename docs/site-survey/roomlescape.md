# 룸엘이스케이프 (`roomlescape`) — **대상 제외**

- 지역: 홍대
- 어댑터: `revmake`
- 상태: **대상에서 제외** (2026-08-23, 사용자 결정)
- 조사일: 2026-08-23 (실사이트 접속)

## 조사 결과

| 항목 | 값 |
|------|-----|
| 예약 현황 URL | `https://www.roomlescape.com/home.php?go=rev.make&themeSeq={테마}` |
| 날짜 파라미터 | rev_days 로 추정 — **미확인** |
| 응답 형태 | **JS 쿠키 챌린지(CUPID)**. 실제 브라우저 렌더링 필요 |
| 문자 인코딩 | 미확인 |
| 테마 식별자 출처 | themeSeq 로 지정. 확인된 값은 5(베니) 하나뿐 |
| 예약가능 판정 | 미확인 |
| 마감 판정 | 미확인 |
| 로그인 필요 | 불필요(단 챌린지 통과 필요) |
| 하루치 요청 수 | themeSeq 당 1회 |
| robots.txt | robots.txt 자체가 챌린지 뒤에 있어 조회 불가 |
| 지점/테마 | themeSeq=5 만 확인 |

## 검증 상태

**미검증.** 아래 '남은 과제' 참고.

**미검증.** 평문 요청은 챌린지 스크립트(798B)만 반환

## 남은 과제

모든 경로에 JS 쿠키 챌린지가 걸려 있어 평문 요청으로는 본문을 받을 수 없다.
실제 브라우저(Playwright + Chromium)로 렌더하면 일반 방문자와 동일하게 통과한다.

이 세션에서는 캡처하지 못했다. Chromium 이 egress 프록시를 통한 HTTPS 연결에
모든 호스트에서 실패한다(`ERR_CONNECTION_RESET`, 허용 도메인인 pypi.org 포함).
프록시가 없는 사용자 환경에서는 문제가 되지 않는다.

`cafes.yaml` 에 `requires_js: "true"` 로 표시해 두었고, Stage 2 수집기가
이 표시를 보고 브라우저 렌더링 경로로 가져온다. 원문을 확보하면
`themeSeq` 목록과 날짜 파라미터를 채우고 파서를 실제 구조에 맞춘다.


## 다시 넣으려면

챌린지를 통과한 원문만 있으면 된다.

1. 브라우저로 예약 페이지를 열어 "다른 이름으로 저장" (원문 그대로, 디코딩 금지)
2. `tests/fixtures/revmake/roomlescape-live.html` 에 배치
3. `config/cafes.yaml` 에 항목 복원 (`requires_js: "true"` 포함)

```yaml
  - id: roomlescape
    name: 룸엘이스케이프
    region: hongdae
    base_url: "https://www.roomlescape.com/"
    adapter_id: revmake
    enabled: true
    options:
      reservation_path: /home.php
      branch_param: themeSeq
      date_param: rev_days
      branches: ["5"]
      requires_js: "true"
```

구조가 `revmake` 와 다르면 `declarative` 어댑터로 셀렉터만 적어도 된다.
[`../ADDING_A_CAFE.md`](../ADDING_A_CAFE.md) 참고.
