# SOURCE_ONBOARDING.md — 신규 Source 추가 절차

이 문서는 새로운 방탈출 카페(Source)를 EscapeWatch에 추가하는 절차를 정의한다. 모든 신규 Source는
아래 절차를 순서대로 거쳐야 하며, 임의로 건너뛰지 않는다.

---

## 1. 절차 개요

```
1. 후보 등록 (SOURCE_CATALOG.md에 RESEARCH로 추가)
        ↓
2. 조사 (Reservation Provider, URL, 인증 여부, robots.txt/약관 확인)
        ↓
3. 획득 방식 결정 (API > JSON/XHR > HTML parsing > Playwright, ARCHITECTURE.md §3.3 우선순위 준수)
        ↓
4. 허용 여부 판단 (금지 행위 해당 여부 검토)
        ↓
5. 상태 갱신 (API_CONFIRMED / DOM_ONLY / UNSUPPORTED)
        ↓
6. (지원 가능한 경우) Adapter 구현 + Fixture Test
        ↓
7. Rate Limit 결정 및 SOURCE_CATALOG.md 갱신
        ↓
8. 상태를 ACTIVE로 전환, CHANGELOG.md에 기록
```

---

## 2. Step 1 — 후보 등록

- 강남 또는 홍대 지역의 방탈출 카페를 후보로 식별하면, 우선 `SOURCE_CATALOG.md`에 `RESEARCH` 상태로
  행(row)을 추가한다. 이 시점에는 URL/Provider 정도만 채워도 된다.

## 3. Step 2 — 조사

다음 항목을 조사하여 `SOURCE_CATALOG.md`의 해당 필드를 채운다.
- 예약을 처리하는 실제 Provider(자체 시스템 / 제3자 예약 플랫폼)
- 예약 페이지가 브라우저에서 호출하는 네트워크 요청(JSON/XHR endpoint 존재 여부)
- 공식 API 문서 제공 여부
- 조회에 로그인/인증이 필요한지 여부
- 해당 사이트의 robots.txt, 이용약관에서 자동화된 조회를 명시적으로 금지하는지 여부

### 3.1 조사 방법
**일반 사용자의 정상적인 예약 조회 과정만 재현한다.** 예약 페이지를 브라우저로 열고, 날짜와 프로그램을
선택하는 평범한 동작을 하면서 개발자도구 Network 탭에서 어떤 요청이 오가는지 관찰한다. 조사 목적이라도
요청 빈도를 높이지 않으며, 로그인·CAPTCHA·anti-bot·rate limit을 우회하지 않는다. 예약 생성, 결제,
예약 변경은 어떤 경우에도 수행하지 않는다(`REQUIREMENTS.md` §12).

### 3.2 캡처할 값 (조사 산출물)
아래 값이 각각 **어디서 오는지**(어떤 요청의 어떤 필드인지)를 기록한다.

| 값 | 확인할 내용 |
|---|---|
| Program list | 프로그램 목록이 담긴 응답과 필드 |
| Program ID | 식별자 형식(숫자/slug/UUID)과 위치 |
| Date | 날짜 파라미터 형식과 전달 위치(query/body/path) |
| Session time | 회차 시간이 담긴 필드 |
| Session ID | 회차 고유 ID 존재 여부와 형식 (없으면 "없음"으로 기록) |
| Availability | 예약 가능 여부를 나타내는 필드와 값의 의미 |
| Remaining capacity | 잔여 인원 제공 여부와 필드 |
| Booking enabled | 예약 버튼 활성 여부를 나타내는 별도 필드 존재 여부 |
| Booking URL | 예약 페이지 URL 구성 규칙 |

특히 **"목록에 보이는 상태"와 "실제 예약 가능"이 다를 수 있으므로**, 목록 응답과 독립적인 재검증 수단이
있는지 반드시 확인하고 `Verification level`(`SOURCE_CATALOG.md` §3)로 분류한다.

> 응답 본문을 fixture로 저장할 때는 예약자 이름·연락처 등 개인정보와 인증 토큰을 제거한 뒤 저장한다.

## 4. Step 3 — 획득 방식 결정

`ARCHITECTURE.md` §3.3의 우선순위를 따른다.
1. 공식 API가 있으면 최우선으로 사용한다.
2. 공식 API가 없으면, 예약 페이지가 실제로 사용하는 JSON/XHR endpoint 사용을 검토한다.
3. 위 두 가지가 불가능하면 HTML parsing을 검토한다.
4. 위 방식으로 안정적인 조회가 불가능한 경우에만 Playwright Browser Automation을 검토한다.

## 5. Step 4 — 허용 여부 판단 (필수 게이트)

아래 중 하나라도 해당되면 해당 Source는 `UNSUPPORTED`로 분류하고 구현하지 않는다.
(`PROJECT_RULES.md` §5, `REQUIREMENTS.md` §12 참고)

- 자동화된 조회를 명시적으로 금지하고 있음 (robots.txt, 이용약관 등)
- 조회를 위해 CAPTCHA, anti-bot, 로그인 보안, 인증 체계를 우회해야만 함
- 조회를 위해 rate-limit 우회, proxy/IP rotation이 필요함
- 안정적으로 조회할 수 있는 방법이 존재하지 않음 (매 요청마다 구조가 바뀌는 등)

판단 근거는 `SOURCE_CATALOG.md` §4 비고에 기록한다.

## 6. Step 5 — 상태 갱신

조사 결과에 따라 `SOURCE_CATALOG.md`의 Implementation status를 갱신한다.
- API 또는 안정적 XHR endpoint 확인 → `API_CONFIRMED`
- HTML parsing 또는 Playwright로만 가능 → `DOM_ONLY`
- Step 4에서 금지 사유 해당 → `UNSUPPORTED`

## 7. Step 6 — Adapter 구현 (코드 Stage에서 수행)

- `ARCHITECTURE.md` §3.2의 `CafeAdapter` 인터페이스(`list_programs`, `list_sessions`,
  `get_availability`, `verify_bookable`, `get_booking_url`, `health_check`)를 구현한다.
- 실제 응답을 기반으로 fixture를 만들고, `TEST_GATES.md` §3의 Fixture Test 케이스
  (`AVAILABLE`/`SOLD_OUT`/`NOT_OPEN`/`CLOSED`/`UNKNOWN`/`ERROR`)를 모두 작성한다.
- 특히 네트워크 오류/parsing 오류가 `ERROR`로 분류되고 `SOLD_OUT`으로 분류되지 않는지 반드시 검증한다.

## 8. Step 7 — Rate Limit 결정

- 사이트에 명시된 rate limit이 있으면 그대로 따른다.
- 명시되지 않은 경우, 보수적인 최소 interval을 정하여 `SOURCE_CATALOG.md`에 기록한다. (사이트에 부담을
  주지 않는 것을 우선한다)
- 이 값은 Scheduler의 하드 제약이며 Priority로 무시할 수 없다 (`REQUIREMENTS.md` §5).

## 9. Step 8 — 활성화

- Adapter 구현 + Fixture Test 통과 + Rate limit 확정 후, `SOURCE_CATALOG.md` 상태를 `ACTIVE`로 변경한다.
- `CHANGELOG.md`에 신규 Source 추가를 기록한다.

---

## 10. Source 상태 악화 시 (ACTIVE → ERROR)

- 운영 중 특정 Source가 지속적으로 `ERROR`를 반환하면 `SOURCE_CATALOG.md` 상태를 `ERROR`로 변경하고,
  원인 재조사를 진행한다 (사이트 구조 변경, 정책 변경 등).
- 재조사 결과 더 이상 안정적으로 조회할 수 없다고 판단되면 `UNSUPPORTED`로 전환한다.
- 이 과정에서도 다른 Source의 모니터링은 계속 정상 동작해야 한다 (`ARCHITECTURE.md` §3.4).
