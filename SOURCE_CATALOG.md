# SOURCE_CATALOG.md — EscapeWatch 지원 Source 카탈로그

지원 사이트를 자동으로 무작위 탐색하는 구조는 사용하지 않는다. 지원 대상 Source(방탈출 카페 예약 사이트)는
반드시 이 문서에 **명시적으로** 등록하고 관리한다. Adapter 구현 여부와 무관하게, 조사/검토 대상이 되는 순간
이 문서에 항목을 추가한다.

신규 Source 조사·추가 절차는 `SOURCE_ONBOARDING.md`를 따른다.

> **민감정보 금지**: Cookie, Session token, API key, 비밀번호, 개인정보는 이 문서에 절대 기록하지 않는다.
> 인증이 필요한 경우 "필요함 / 종류"만 적고 값은 적지 않는다.

---

## 1. Source 기록 항목 (Schema)

각 Source는 아래 항목을 채워 §4에 하나의 블록으로 기록한다. 조사 전 항목은 `TBD`로 둔다.

| 필드 | 설명 |
|---|---|
| Cafe | 카페명 |
| Area | 강남 / 홍대 |
| Reservation URL | 사용자가 실제 예약하는 페이지 URL |
| Reservation Provider | 예약을 처리하는 플랫폼/솔루션 (자체 시스템 또는 제3자 예약 플랫폼명) |
| Endpoint | 예약 정보를 반환하는 API / XHR endpoint 경로 |
| HTTP method | 해당 endpoint의 메서드 (GET / POST 등) |
| Required parameters | 조회에 필요한 파라미터 목록 (예: 프로그램 ID, 날짜) |
| Program ID format | 프로그램 식별자 형식 (숫자 / slug / UUID 등) |
| Session ID format | 회차 식별자 형식. 별도 ID가 없으면 그 사실을 기록 |
| Date format | 날짜 파라미터 형식 (예: `YYYY-MM-DD`, `YYYYMMDD`) |
| Availability field | 응답에서 예약 가능 여부를 나타내는 필드와 값 |
| Booking enabled field | 실제 예약 버튼 활성 여부를 나타내는 필드 (있는 경우) |
| Remaining capacity | 잔여 인원 정보 제공 여부 및 필드 |
| Authentication requirement | 조회에 인증이 필요한지 (None / Public XHR / Login 필요 등). **값은 기록하지 않음** |
| Recommended polling minimum | Scheduler가 반드시 지켜야 하는 최소 polling 간격 |
| Booking URL format | 알림 클릭 시 이동할 예약 URL의 구성 방식 |
| Verification level | §3 참고 |
| Implementation status | §2 참고 |
| Robots/ToS check | robots.txt 및 이용약관상 자동 조회 허용 여부 확인 결과 |
| Researched at | 조사 수행 일자 |

---

## 2. Implementation Status 정의

| 상태 | 의미 |
|---|---|
| `RESEARCH` | 조사 대상으로 등록만 됨. 아직 API/구조 확인 전 |
| `API_CONFIRMED` | 일반적인 API/XHR 요청으로 **실제 예약 선택 가능 여부까지 검증 가능**함을 확인 |
| `DOM_ONLY` | API 검증은 어렵지만, 정상적인 페이지 DOM을 통해 조회 가능 |
| `ACTIVE` | Adapter 구현이 완료되어 실제로 모니터링 중 |
| `ERROR` | 이전에 `ACTIVE`였으나 현재 지속적으로 오류가 발생하여 조사가 필요한 상태 |
| `UNSUPPORTED` | 안전하고 안정적인 자동 조회 방법을 확인하지 못했거나, 자동 조회가 허용되지 않는 Source |

`UNSUPPORTED` 분류 근거(robots.txt 금지, 이용약관상 자동화 조회 금지, 안정적 조회 불가 등)는 반드시
해당 Source 블록의 `Robots/ToS check`와 비고에 기록한다.

---

## 3. Verification Level 정의

`REQUIREMENTS.md` §3.2는 목록 표시만으로 `AVAILABLE`을 확정하지 않도록 요구한다. Source가 재검증을 어디까지
지원하는지를 아래로 구분한다.

| 레벨 | 의미 | Adapter의 `verify_bookable` 구현 |
|---|---|---|
| `FULL` | 목록 조회와 **독립적인** 예약 가능 재검증 수단이 있음 | 별도 endpoint로 실제 재검증 |
| `LISTING_ONLY` | 목록/캘린더 응답 외에 재검증 수단이 없음 | 동일 응답 재확인 수준에 그침 — 한계를 명시 |
| `NONE` | 예약 가능 여부를 신뢰할 수 있게 판별할 수단이 없음 | `UNSUPPORTED` 후보 |

---

## 4. Source 목록

> **조사 상태: 미수행 (BLOCKED).**
>
> 필수 Source 3개의 URL은 확정되어 §4.2에 `RESEARCH` 상태로 등록했다. 다만 Stage 4의 실제 조사
> (Network/API 확인)는 **수행하지 못했다** — 개발 세션의 조직 egress 정책이 해당 호스트 3개를 모두 차단한다
> (`403 CONNECT`, 브라우저에서는 `ERR_TUNNEL_CONNECTION_FAILED`). 정책 우회는 프로젝트 규칙
> (rate limit·인증 우회 금지)에 위배되므로 시도하지 않았다.
>
> 따라서 §4.2의 `TBD` 항목은 **추정해서 채우지 않는다.** 조사가 가능해지면 `SOURCE_ONBOARDING.md`
> §3.1~3.2 절차로 값을 확인한 뒤 채운다.

### 4.1 기록 템플릿

```markdown
### <카페명> (<강남|홍대>)

| 필드 | 값 |
|---|---|
| Cafe | |
| Area | |
| Reservation URL | |
| Reservation Provider | |
| Endpoint | |
| HTTP method | |
| Required parameters | |
| Program ID format | |
| Session ID format | |
| Date format | |
| Availability field | |
| Booking enabled field | |
| Remaining capacity | |
| Authentication requirement | |
| Recommended polling minimum | |
| Booking URL format | |
| Verification level | |
| Implementation status | |
| Robots/ToS check | |
| Researched at | |

비고:
```

### 4.2 조사 대기 Source (`RESEARCH`)

아래 3개는 **반드시 지원해야 하는 필수 Source**로 지정되었다. 현재는 URL만 확정되었고 나머지는 미검증이다.
`SOURCE_ONBOARDING.md` Step 1(후보 등록)까지 완료된 상태이며, Step 2(조사)는 아직 수행되지 않았다.

> 프로젝트 요구사항상 이 3개 외에도 다양한 방탈출 카페를 지원해야 한다. 추가 Source는 동일하게
> `SOURCE_ONBOARDING.md` 절차를 거쳐 이 문서에 등록한다.

#### S-01 지구별 (Area 미확인)

| 필드 | 값 |
|---|---|
| Cafe | 지구별 (도메인 `지구별.com`의 punycode `xn--2e0b040a4xj` 디코딩 결과. 공식 상호는 **미확인**) |
| Area | **TBD** — 강남/홍대 여부 미확인 |
| Reservation URL | `https://www.xn--2e0b040a4xj.com/` |
| Reservation Provider | TBD |
| Endpoint | TBD |
| HTTP method | TBD |
| Required parameters | TBD |
| Program ID format | TBD |
| Session ID format | TBD |
| Date format | TBD |
| Availability field | TBD |
| Booking enabled field | TBD |
| Remaining capacity | TBD |
| Authentication requirement | TBD |
| Recommended polling minimum | TBD |
| Booking URL format | TBD |
| Verification level | TBD |
| Implementation status | `RESEARCH` |
| Robots/ToS check | **미수행** |
| Researched at | — |

비고: 제공된 URL은 사이트 루트다. 실제 예약 페이지 경로는 조사 시 확인 필요.

#### S-02 doomescape (Area 미확인)

| 필드 | 값 |
|---|---|
| Cafe | TBD (도메인 `doomescape.com`. 공식 상호 **미확인**) |
| Area | **TBD** — 강남/홍대 여부 미확인 |
| Reservation URL | `https://doomescape.com/layout/res/home.php?go=main` |
| Reservation Provider | TBD |
| Endpoint | TBD |
| HTTP method | TBD |
| Required parameters | TBD |
| Program ID format | TBD |
| Session ID format | TBD |
| Date format | TBD |
| Availability field | TBD |
| Booking enabled field | TBD |
| Remaining capacity | TBD |
| Authentication requirement | TBD |
| Recommended polling minimum | TBD |
| Booking URL format | TBD |
| Verification level | TBD |
| Implementation status | `RESEARCH` |
| Robots/ToS check | **미수행** |
| Researched at | — |

비고: URL 문자열상 PHP 기반이며 `go=` 쿼리 파라미터로 화면을 라우팅하는 구조로 **보인다**. 이는 URL 형태에서
얻은 가설일 뿐 검증된 사실이 아니므로, 조사 시 실제 요청을 확인해야 한다.

#### S-03 roomlescape (Area 미확인)

| 필드 | 값 |
|---|---|
| Cafe | TBD (도메인 `roomlescape.com`. 공식 상호 **미확인**) |
| Area | **TBD** — 강남/홍대 여부 미확인 |
| Reservation URL | `https://www.roomlescape.com/` |
| Reservation Provider | TBD |
| Endpoint | TBD |
| HTTP method | TBD |
| Required parameters | TBD |
| Program ID format | TBD |
| Session ID format | TBD |
| Date format | TBD |
| Availability field | TBD |
| Booking enabled field | TBD |
| Remaining capacity | TBD |
| Authentication requirement | TBD |
| Recommended polling minimum | TBD |
| Booking URL format | TBD |
| Verification level | TBD |
| Implementation status | `RESEARCH` |
| Robots/ToS check | **미수행** |
| Researched at | — |

비고: 제공된 URL은 사이트 루트다. 실제 예약 페이지 경로는 조사 시 확인 필요.

### 4.3 강남 (Gangnam) — 조사 완료 Source

_(없음 — 조사 미수행)_

### 4.4 홍대 (Hongdae) — 조사 완료 Source

_(없음 — 조사 미수행)_

---

## 5. 비고 / UNSUPPORTED 사유 기록

| Cafe | 사유 |
|---|---|
| _(없음)_ | |

---

## 6. 유지 규칙

- 이 문서에 없는 Source는 구현 대상이 아니다.
- 상태 전이(`RESEARCH → API_CONFIRMED → ACTIVE` 등)가 발생할 때마다 이 문서를 갱신하고,
  `CHANGELOG.md`에 변경 사실을 기록한다.
- `Recommended polling minimum`은 Scheduler가 반드시 지키는 하드 제약이며, Watch Priority로 단축할 수 없다
  (`ARCHITECTURE.md` §5, `REQUIREMENTS.md` §5).
- Adapter의 `min_poll_interval_seconds`는 이 값과 일치해야 한다.
