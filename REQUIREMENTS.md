# REQUIREMENTS.md — EscapeWatch 요구사항

이 문서는 EscapeWatch의 기능/비기능 요구사항을 고정한다. 구현은 이 문서에 정의된 범위를 벗어나지 않는다.
불변 원칙과 Stage 진행 규칙은 `PROJECT_RULES.md`를 따른다.

---

## 1. 프로젝트 목표

EscapeWatch는 서울 강남/홍대 지역의 지원 대상 방탈출 카페 예약 정보를 자동으로 조회하는 Windows 기반
로컬 서비스다. 사용자가 감시(Watch)를 등록하면, 매진된 회차에 취소가 발생해 실제 예약 가능한 상태가 되었을
때 알림을 보낸다. **자동 예약 프로그램이 아니다.**

---

## 2. 감시 구조 (Watch Hierarchy)

감시는 다음 계층 구조를 따른다.

```
지역(Area) → 카페(Cafe) → 프로그램(Program) → 날짜(Date) → 회차(Session)
```

- **지역(Area)**: 강남, 홍대 두 지역을 구분하여 관리한다.
- **카페(Cafe)**: 여러 방탈출 카페를 지원한다. 각 카페는 하나의 지역에 속한다.
- **프로그램(Program)**: 카페별로 여러 테마/프로그램을 지원한다.
- **날짜(Date)**: 사용자가 감시할 날짜를 선택한다. 여러 날짜를 동시에 감시 목록에 등록할 수 있다.
- **회차(Session)**: 프로그램별 여러 회차(시간대)를 동시에 감시할 수 있다.

하나의 Watch는 위 계층 중 특정 조합(카페 + 프로그램 + 하나 이상의 날짜 + 하나 이상의 회차)을 가리킨다.
사용자는 여러 개의 Watch를 동시에 등록할 수 있다.

---

## 3. 예약 가능 상태 (Availability Status)

모든 Source(카페 예약 사이트)로부터 얻은 원본 응답은 아래 정규화된 상태 중 하나로 매핑된다.

| 상태 | 의미 |
|---|---|
| `AVAILABLE` | 실제로 예약 가능(취소표 포함)함이 API 기반으로 재검증된 상태 |
| `SOLD_OUT` | 매진되어 예약 불가능한 상태 |
| `NOT_OPEN` | 아직 예약 오픈 전 상태 |
| `CLOSED` | 해당 회차/날짜가 운영되지 않음(휴무, 마감된 과거 날짜 등) |
| `UNKNOWN` | 상태를 판별할 수 없는 정상 응답(예: 예상치 못한 응답 형식이지만 오류는 아님) |
| `ERROR` | 조회 자체가 실패한 상태(네트워크 오류, parsing 오류, timeout 등) |

### 3.1 오류와 매진의 구분 (필수)
- 네트워크 오류 또는 parsing 오류는 **절대 `SOLD_OUT`으로 처리하지 않는다.** 반드시 `ERROR`로 분류한다.
- `ERROR`/`UNKNOWN`은 "확실히 예약 불가"를 의미하지 않으며, 단순히 "이번 조회에서 판단 불가"를 의미한다.

### 3.2 예약 가능 재검증
- 사이트가 목록/캘린더 화면에서 보여주는 상태만으로 `AVAILABLE`을 확정하지 않는다.
- 실제로 예약 가능한 프로그램인지 API(또는 Adapter의 `verify_bookable`)로 재검증한 이후에만 `AVAILABLE`로
  확정한다.

---

## 4. 취소표 감지와 Availability Episode

### 4.1 핵심 이벤트: 취소표 감지
- `SOLD_OUT → AVAILABLE` 상태 변화를 **핵심 취소표 이벤트**로 사용한다. 이 전이가 발생하면 알림을 발송한다.

### 4.2 Availability Episode 개념
- 하나의 회차(Session)에 대해 `AVAILABLE` 상태가 시작되어 끝날 때까지를 하나의
  **Availability Episode**로 정의한다.
- `AVAILABLE` 상태가 사라졌다가(=`SOLD_OUT` 등으로 전이) 다시 나타나면, 이는 **새로운 Episode**이며 다시
  알림을 보낸다. (`AVAILABLE → SOLD_OUT → AVAILABLE`)
- `ERROR` 또는 `UNKNOWN`이 일시적으로 발생했다고 해서 진행 중인 Availability Episode를 종료하지 않는다.
  `AVAILABLE → ERROR → AVAILABLE`은 **동일 Episode**로 취급하며, 이 경우 재알림을 새 취소표 이벤트로
  발송하지 않는다(단, §4.4의 Repeat 옵션에 따른 반복 알림은 별개로 계속될 수 있음).
- Episode의 종료 조건은 명시적으로 `SOLD_OUT`, `NOT_OPEN`, `CLOSED` 중 하나로 전이하는 경우로 한정한다.
  `ERROR`/`UNKNOWN`으로의 전이는 Episode를 종료시키지 않는다.

### 4.3 최초 등록 시 이미 AVAILABLE인 경우
- Watch를 최초 등록하는 시점에 이미 `AVAILABLE` 상태인 회차가 있을 수 있다.
- 이 경우 사용자가 "최초 등록 시 이미 열려있는 상태에 대해 알림을 받을지 여부"를 Watch 생성 시 설정할 수
  있다. (기본값은 Stage 구현 시점에 UI_GUIDE/설계에서 확정)

### 4.4 Repeat while available
Watch별로 반복 알림 옵션을 설정할 수 있다.
- **OFF (기본)**: 하나의 Availability Episode 동안 알림은 한 번만 발송된다.
- **ON**: `AVAILABLE` 상태가 유지되는 동안, 사용자가 설정한 interval마다 반복하여 알림을 발송한다.
- `AVAILABLE` 상태가 사라지면(=Episode 종료) 반복 알림은 즉시 중단된다.
- `AVAILABLE`이 다시 등장하면 이는 새 Episode이므로 (Repeat 설정과 무관하게) 다시 최초 알림이 발송된다.

---

## 5. 우선순위와 Polling

- 사용자는 Watch별로 우선순위를 설정할 수 있다: `P1 (High)`, `P2 (Normal)`, `P3 (Low)`.
- Priority는 polling 순서/빈도에 영향을 줄 수 있다(P1을 더 자주/먼저 조회).
- **단, 어떤 경우에도 Priority가 site의 rate limit(각 Source의 최소 polling interval)을 무시하는 근거가
  되지 않는다.** rate limit은 Priority보다 항상 우선한다. (Source별 최소 interval은 `SOURCE_CATALOG.md`에서
  관리)

---

## 6. 알림 (Notification)

### 6.1 알림 채널
Watch별로 아래 알림 방식을 선택할 수 있으며, **여러 채널을 동시에 선택**할 수 있다.
- Browser Notification
- Sound (알림음)
- Discord Webhook

### 6.2 Browser Notification
- Windows의 Chrome/Edge 브라우저 알림(Web Notification API 등)을 사용한다.
- 알림을 클릭하면 해당 프로그램/회차 또는 예약 URL로 이동할 수 있어야 한다.

### 6.3 Sound
- 알림음 ON/OFF를 설정할 수 있다.
- 알림음 볼륨을 설정할 수 있다.
- Test Sound 기능(설정된 볼륨/사운드를 즉시 미리듣기)을 제공한다.

### 6.4 Discord Webhook
- Discord Webhook URL을 등록할 수 있다.
- Test Discord Notification 기능(테스트 메시지 전송)을 제공한다.
- Discord API가 `HTTP 429`를 반환하는 경우 `Retry-After` 헤더를 준수하여 재시도한다.
- Discord Webhook URL은 **어떤 로그에도 평문으로 출력하지 않는다.** (마스킹 처리)
- Discord 전송이 실패하더라도 이는 알림 전송 계층의 실패일 뿐이며, **예약 상태(Availability/Episode) 판단
  자체에는 영향을 주지 않는다.**

### 6.5 알림과 브라우저 실행 여부
- Backend monitoring은 브라우저가 닫혀 있어도 계속 동작한다.
- Discord 알림은 브라우저 실행 여부와 독립적으로 동작한다. (단, Browser Notification 채널 자체는 브라우저가
  실행 중이어야 도달 가능함)

---

## 7. 다중 Source 동시 실행

- 여러 카페(Source)가 동시에 모니터링되어야 한다.
- 특정 카페 Source에서 발생한 오류가 다른 Source의 모니터링을 중단시켜서는 안 된다. (Source 간 격리)
- 하나의 카페 내에서도 여러 날짜, 프로그램, 회차를 동시에 감시할 수 있어야 한다.

---

## 8. Watch 생명주기

- 사용자는 Watch를 Pause / Resume 할 수 있다.
- 서비스가 재시작되어도:
  - Watch 설정(등록된 지역/카페/프로그램/날짜/회차/우선순위/알림 설정 등)이 복원되어야 한다.
  - 진행 중이던 Availability Episode 상태가 복원되어야 한다.
  - **서비스 재시작 자체 때문에** 이미 진행 중이던 동일 `AVAILABLE` 상태를 새로운 취소표 이벤트로 잘못
    판단해서는 안 된다. (재시작 시점에 Episode가 이미 열려 있었다면, 재알림을 발생시키지 않는다)

---

## 9. 시간대(Timezone)

- 모든 시간 표시/판단은 `Asia/Seoul` 기준으로 한다.
- DB에는 timezone-aware datetime을 저장한다(naive datetime 저장 금지).

---

## 10. 실행 환경 (Windows Service)

- Windows에서 background service로 동작을 지원한다.
- Windows 시작 시 자동 시작이 가능해야 한다.
- Backend monitoring은 브라우저 창이 닫혀 있어도 계속 동작한다.

---

## 11. Source 구현 우선순위

예약 정보 획득 방식은 아래 우선순위를 따른다. 가능하면 상위(API/XHR) 방식을 우선한다.

1. 공식적으로 제공되는 API
2. 일반 예약 페이지가 사용하는 JSON/XHR endpoint
3. HTML parsing
4. Playwright Browser Automation

세부 아키텍처(Adapter 인터페이스 등)는 `ARCHITECTURE.md`를 따른다.

---

## 12. 금지 행위 (Prohibited Behavior)

아래 기능/행위는 **절대로 구현하지 않는다.**

- CAPTCHA 우회
- 로그인 보안 우회
- anti-bot 우회
- rate-limit 우회
- proxy rotation
- IP rotation
- 사이트 인증 체계 우회
- 자동 예약
- 자동 결제
- 예약 선점
- 다른 사용자의 예약 변경 또는 취소

자동 조회가 명시적으로 허용되지 않거나 안정적으로 조회할 수 없는 Source는 구현하지 않으며,
`SOURCE_CATALOG.md`에서 `UNSUPPORTED` 상태로 명시적으로 관리한다.

---

## 13. 비기능 요구사항 요약

- 서버 기본 binding: `127.0.0.1` (외부 노출 금지)
- 다중 Source 격리 (Source 간 장애 전파 금지)
- 재시작 내구성 (Watch/Episode 상태 복원)
- Rate limit 준수 (Priority보다 우선)
- 민감정보(Webhook URL 등) 로그 미노출

---

## 14. 요구사항 추적 표 (원본 44개 항목 매핑)

아래 표는 이 문서가 원본 요구사항 44개 항목을 빠짐없이 반영했는지 추적하기 위한 표다.

| 원본 항목 | 반영 위치 |
|---|---|
| 1 강남/홍대 지역 구분 | §2 |
| 2 여러 카페 지원 | §2 |
| 3 카페별 여러 프로그램 | §2 |
| 4 날짜 선택 | §2 |
| 5 여러 날짜 동시 감시 | §2 |
| 6 프로그램별 여러 회차 동시 감시 | §2 |
| 7 지역→카페→프로그램→날짜→회차 구조 | §2 |
| 8 API 기반 재검증 | §3.2 |
| 9 상태 정규화 6종 | §3 |
| 10 오류를 SOLD_OUT으로 처리 금지 | §3.1 |
| 11 SOLD_OUT→AVAILABLE 취소표 이벤트 | §4.1 |
| 12 AVAILABLE 재등장 시 새 이벤트 | §4.2 |
| 13 ERROR/UNKNOWN이 Episode를 끊지 않음 | §4.2 |
| 14 Availability Episode 개념 | §4.2 |
| 15 최초 등록 시 이미 AVAILABLE인 경우 설정 | §4.3 |
| 16 Watch 우선순위 P1/P2/P3 | §5 |
| 17 Priority가 rate limit을 무시하지 않음 | §5 |
| 18 Watch별 알림 방식 선택 | §6.1 |
| 19 여러 채널 동시 선택 | §6.1 |
| 20 Repeat while available | §4.4 |
| 21 AVAILABLE 사라지면 반복 중단 | §4.4 |
| 22 AVAILABLE 재등장 시 새 Episode로 재알림 | §4.4 |
| 23 Windows Chrome/Edge Browser Notification | §6.2 |
| 24 알림 클릭 시 URL 이동 | §6.2 |
| 25 알림음 ON/OFF | §6.3 |
| 26 알림음 볼륨 설정 | §6.3 |
| 27 Test Sound | §6.3 |
| 28 Discord Webhook 등록 | §6.4 |
| 29 Test Discord Notification | §6.4 |
| 30 Discord 429 Retry-After 처리 | §6.4 |
| 31 Webhook URL 로그 미출력 | §6.4 |
| 32 Discord 실패가 예약 상태에 영향 없음 | §6.4 |
| 33 여러 Source 동시 실행 | §7 |
| 34 특정 Source 오류가 타 Source 중단시키지 않음 | §7 |
| 35 여러 날짜/프로그램/회차 동시 감시 | §7 |
| 36 Watch Pause/Resume | §8 |
| 37 재시작 후 Watch 설정 복원 | §8 |
| 38 재시작 후 Episode 복원 | §8 |
| 39 재시작 자체로 인한 오탐 방지 | §8 |
| 40 Asia/Seoul timezone | §9 |
| 41 DB timezone-aware datetime | §9 |
| 42 Windows background service | §10 |
| 43 Windows 자동 시작 | §10 |
| 44 브라우저 닫혀도 backend 동작 | §10 |
| 45 Discord는 브라우저 실행과 무관 | §6.5 |
