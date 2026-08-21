# ARCHITECTURE.md — EscapeWatch 아키텍처

이 문서는 EscapeWatch의 기술 스택과 시스템 구조를 정의한다. "무엇을" 만들지는 `REQUIREMENTS.md`를 따르고,
이 문서는 "어떻게" 만들지를 정의한다. 실제 구현 코드는 이후 코드 Stage에서 작성한다.

---

## 1. 기술 스택 (Tech Stack)

### 1.1 Backend
- Python 3.12+
- FastAPI
- asyncio
- httpx (HTTP client)
- SQLAlchemy (ORM)
- SQLite (DB)
- Alembic (migration)
- pytest (테스트)

### 1.2 Frontend
- React
- TypeScript
- Vite

### 1.3 Browser/API Research
- Chrome 또는 Chromium
- Playwright
- Antigravity Browser 기능 (Source 조사 단계에서 활용)

### 1.4 Frontend ↔ Backend 통신
- REST API (조회/등록/설정 등 일반 CRUD)
- SSE 또는 WebSocket (Watch 상태/Availability 변경의 실시간 갱신)

### 1.5 배포 형태
- Production에서는 React build 결과물을 FastAPI가 static file로 서빙하여, 가능하면 **하나의 Windows
  서비스**로 실행한다.
- 서버 기본 binding은 `127.0.0.1`로 제한한다 (외부 네트워크 노출 금지).

---

## 2. 시스템 컴포넌트 개요

```
┌─────────────────────────────────────────────────────────────────┐
│                        Windows Local Service                     │
│                                                                   │
│  ┌───────────────┐   ┌───────────────────┐   ┌────────────────┐ │
│  │ React SPA      │   │ FastAPI App        │   │ SQLite DB       │ │
│  │ (static build) │◄─►│ - REST API          │◄─►│ (Watch/Episode/ │ │
│  │                │   │ - SSE/WebSocket     │   │  Source state)  │ │
│  └───────────────┘   └─────────┬──────────┘   └────────────────┘ │
│                                 │                                  │
│                       ┌─────────▼──────────┐                      │
│                       │ Monitoring Scheduler │                     │
│                       │ (asyncio, priority   │                     │
│                       │  + rate-limit aware) │                     │
│                       └─────────┬──────────┘                      │
│                                 │                                  │
│              ┌──────────────────┼──────────────────┐              │
│              ▼                  ▼                  ▼              │
│      ┌───────────────┐ ┌───────────────┐ ┌───────────────┐        │
│      │ CafeAdapter A  │ │ CafeAdapter B  │ │ CafeAdapter N  │       │
│      │ (격리 실행)     │ │ (격리 실행)     │ │ (격리 실행)     │       │
│      └───────────────┘ └───────────────┘ └───────────────┘        │
│                                 │                                  │
│                       ┌─────────▼──────────┐                      │
│                       │ Notification Layer   │                     │
│                       │ - Browser (SSE push)  │                    │
│                       │ - Sound (frontend)     │                    │
│                       │ - Discord Webhook       │                   │
│                       └────────────────────┘                      │
└─────────────────────────────────────────────────────────────────┘
```

핵심 원칙: **core monitoring 코드(Scheduler, Episode 판정 로직 등)에는 특정 사이트의 selector, endpoint,
파싱 규칙을 직접 넣지 않는다.** 사이트별 차이는 전부 Adapter 뒤로 감춘다.

---

## 3. Adapter 아키텍처

### 3.1 목적
예약 사이트별 구현은 **Adapter 방식**으로 완전히 분리한다. 새로운 카페/사이트를 추가하는 작업은 새로운
Adapter 구현으로 끝나야 하며, core monitoring 로직을 수정해서는 안 된다.

### 3.2 인터페이스: `CafeAdapter` (= `ProviderAdapter`)

구현 위치: `backend/app/adapters/base.py`. 모든 메서드는 `async`이며, 모든 Adapter가 아래를 구현한다.

| 메서드 | 역할 |
|---|---|
| `list_programs() -> list[ProgramInfo]` | 해당 카페가 제공하는 프로그램(테마) 목록 조회 |
| `list_sessions(program_external_id, on_date) -> list[SessionInfo]` | 특정 프로그램의 특정 날짜에 대한 회차 목록 조회 (미운영 시 빈 리스트) |
| `get_availability(session) -> AvailabilityResult` | 회차의 예약 가능 상태를 정규화된 상태(`REQUIREMENTS.md` §3)로 반환 |
| `verify_bookable(session) -> bool` | 실제 예약 가능 여부 재검증 (목록 표시만으로 `AVAILABLE`을 확정하지 않기 위함) |
| `get_booking_url(session) -> str` | 알림 클릭 시 이동할 예약 페이지 URL 반환 |
| `health_check() -> HealthCheckResult` | Source가 정상 응답하는지 점검 (Source Health 화면에서 사용) |

추가 속성: `adapter_key`(= `Cafe.adapter_key`, `SOURCE_CATALOG.md`와 일치),
`min_poll_interval_seconds`(해당 Source의 하드 rate limit — Priority로 단축 불가).

**DTO는 ORM 모델이 아니다.** Adapter는 `ProgramInfo` / `SessionInfo` / `AvailabilityResult` /
`HealthCheckResult`(모두 frozen dataclass)만 반환하며 DB session을 알지 못한다. 저장 여부는 core가 결정한다.

#### 3.2.1 Isolation 계층 (`app/adapters/isolation.py`)
Adapter 구현 품질에 의존하지 않고 규칙을 강제하기 위해, core는 Adapter를 직접 호출하지 않고 아래 wrapper를 쓴다.

| 함수 | 보장 |
|---|---|
| `safe_get_availability` | 어떤 예외가 나도 `ERROR`로 변환. **절대 `SOLD_OUT`이 되지 않음** |
| `safe_verify_bookable` | 검증 실패 시 `None` 반환 (예외 전파 없음) |
| `resolve_availability` | `AVAILABLE`일 때만 `verify_bookable`을 호출하는 재검증 규칙 적용 |
| `safe_health_check` | 예외를 `healthy=False`로 변환 |
| `gather_availability` / `gather_health` | 여러 Source를 동시 실행하되 서로 격리 (호출 순서 보존) |

`resolve_availability`의 재검증 판정:
- `get_availability` → `AVAILABLE` + `verify_bookable` → `True` ⇒ **`AVAILABLE`**
- `get_availability` → `AVAILABLE` + `verify_bookable` → `False` ⇒ **`UNKNOWN`**
  (목록과 검증이 어긋난 것일 뿐 "매진"의 근거가 아니므로 `SOLD_OUT`으로 만들지 않는다. `UNKNOWN`은 진행 중인
  Episode를 종료시키지 않아 안전한 쪽으로 동작한다.)
- `get_availability` → `AVAILABLE` + 검증 호출 자체가 실패 ⇒ **`ERROR`**
- `AVAILABLE`이 아닌 상태 ⇒ 재검증을 호출하지 않고 그대로 반환

#### 3.2.2 Registry (`app/adapters/registry.py`)
`adapter_key → Adapter` 매핑을 **명시적 등록**으로만 관리한다. 자동 탐색(scan)은 하지 않으며, 미등록 key 조회 시
`SOURCE_CATALOG.md` 등록이 필요하다는 안내와 함께 `KeyError`를 낸다.

### 3.3 구현 우선순위
Adapter가 예약 정보를 획득하는 방식은 다음 우선순위를 따른다 (가능하면 상위 방식을 우선).

1. 공식적으로 제공되는 API
2. 일반 예약 페이지가 사용하는 JSON/XHR endpoint
3. HTML parsing
4. Playwright Browser Automation

동일 카페라도 기능별로 다른 방식을 혼용할 수 있다(예: 목록은 XHR, 재검증은 Playwright).

### 3.4 Source 격리
- 각 Adapter 호출은 다른 Source의 모니터링과 격리되어 실행된다 (예: 코루틴 단위 예외 격리,
  Source별 timeout/circuit-breaker).
- 하나의 Adapter에서 발생한 예외/오류는 해당 Source의 상태만 `ERROR`로 표시하고, 다른 Source의 스케줄링에는
  영향을 주지 않는다.
- 이 요구사항은 `REQUIREMENTS.md` §7과 일치한다.

### 3.5 Source 상태와 카탈로그
- 지원 Source는 무작위 자동 탐색이 아니라 `SOURCE_CATALOG.md`에 명시적으로 등록된 것만 사용한다.
- 신규 Source를 추가하는 절차는 `SOURCE_ONBOARDING.md`를 따른다.

### 3.6 FakeCafeAdapter (테스트 전용)
`app/adapters/fake.py`의 `FakeCafeAdapter`는 네트워크에 접근하지 않는 in-memory 테스트 double이다.
6개 상태를 회차별로 임의 지정하고, 예외 발생/불건전 상태를 스크립팅할 수 있으며, 여러 프로그램 · 여러 날짜 ·
여러 회차를 갖는 fixture를 제공한다. **실제 `Cafe` row에 등록해서는 안 된다.**

### 3.7 Adapter Contract Test
`backend/tests/adapters/test_adapter_contract.py`는 특정 구현이 아니라 `CafeAdapter` 계약만을 대상으로
작성되어 있다. 신규 Adapter는 `tests/adapters/conftest.py`의 `ADAPTER_FACTORIES`에 추가하는 것만으로 동일한
계약 검증을 그대로 적용받는다.

---

## 4. 상태 판정 로직 (Status Normalization & Episode)

### 4.1 상태 정규화
Adapter는 사이트별 원본 응답(HTTP status, JSON 필드, HTML 텍스트 등)을 아래 매핑 규칙으로 정규화한다.

- 원본 응답이 명확히 "매진"을 의미 → `SOLD_OUT`
- 원본 응답이 명확히 "예약 오픈 전"을 의미 → `NOT_OPEN`
- 원본 응답이 명확히 "운영 안 함/마감"을 의미 → `CLOSED`
- 원본 응답이 정상적으로 왔으나 위 세 가지 중 무엇인지 판별 불가 → `UNKNOWN`
- HTTP 요청 실패, timeout, JSON/HTML parsing 실패 등 **조회 자체의 실패** → `ERROR`
- `verify_bookable()`까지 통과하여 실제 예약 가능이 확인됨 → `AVAILABLE`

이 매핑 규칙(원본 응답 → 정규화 상태)은 Adapter 내부에 위치하며, core monitoring 로직은 정규화된 6개
상태만 다룬다.

### 4.2 Episode 상태 머신 (개념)

```
                 SOLD_OUT / NOT_OPEN / CLOSED
                 확인됨 (verify 통과)
      ┌──────────────────────────────┐
      │                                │
      ▼                                │
 [No Episode] ──AVAILABLE 확인──► [Episode OPEN] ──► 취소표 알림 발송
      ▲                                │   ▲
      │                                │   │ ERROR / UNKNOWN
      │  SOLD_OUT/NOT_OPEN/CLOSED      │   │ (Episode 유지, 알림 판단 보류)
      └────────────────────────────────┘   │
                                            └── (Repeat ON이면 interval마다 재알림)
```

- Episode는 `get_availability()` + `verify_bookable()` 결과가 `AVAILABLE`일 때 열린다(OPEN).
- Episode가 열려 있는 동안 `ERROR`/`UNKNOWN`이 관측되어도 Episode는 닫히지 않는다. (판정 보류일 뿐)
- Episode는 `SOLD_OUT`/`NOT_OPEN`/`CLOSED`가 관측되었을 때만 닫힌다(CLOSED_EPISODE).
- Episode가 닫힌 이후 다시 `AVAILABLE`이 관측되면 새로운 Episode가 열리고, 새로운 취소표 이벤트로 처리된다.
- 이 상태 머신은 회차(Session) 단위로 독립적으로 관리된다.

### 4.2.1 구현 (Stage 5)
구현 위치: `backend/app/monitoring/episode.py`. `record_observation(db, session_id, result)`가 관측 1건을
적용하고 `EpisodeTransition`(무엇이 일어났는지)을 반환한다.

`AvailabilityState`는 두 개의 상태를 구분해 보관한다.
- `status` — 마지막 **확정** 상태(AVAILABLE/SOLD_OUT/NOT_OPEN/CLOSED). Episode 판정은 이 값만 읽는다.
  `ERROR`/`UNKNOWN`은 이 값을 덮어쓰지 않으므로 `SOLD_OUT → ERROR → AVAILABLE`도 취소표로 인식된다.
- `last_observed_status` — ERROR 포함 원본 최근 관측값. 표시·진단 전용이며 판정에 사용하지 않는다.

`EpisodeTransition`이 제공하는 판정:
| 속성 | 의미 |
|---|---|
| `is_cancellation` | 직전 확정 상태가 `SOLD_OUT`인데 Episode가 열림 = 취소표 |
| `is_initial_available` | 확정 상태가 없던 최초 관측이 곧바로 `AVAILABLE` |
| `is_newly_available` | 사유 불문 Episode가 새로 열림 (`NOT_OPEN → AVAILABLE` 포함) |
| `episode_continued` | 기존 Episode 유지 (재시작 후 재개, ERROR 중 유지 포함) |
| `inconclusive` | `ERROR`/`UNKNOWN` — 판정 보류 |

**누구에게 몇 번 알릴지는 이 모듈이 결정하지 않는다.** Episode에 무슨 일이 있었는지만 보고하며,
Watch별 설정(`alert_on_initial_available`, `repeat_while_available`)의 적용은 알림 계층의 책임이다.

### 4.3 재시작 내구성
- Episode의 현재 상태(OPEN/CLOSED, 마지막 관측 상태, 마지막 알림 발송 시각)는 DB에 영속화한다.
- 서비스 재시작 시 DB에 저장된 Episode 상태를 그대로 복원하며, 재시작 이후 첫 polling 결과가 재시작 이전과
  동일한 `AVAILABLE`이더라도 이를 새 Episode로 오판하지 않는다(기존 OPEN Episode를 이어간다).

---

## 5. 스케줄링과 Rate Limit

- Monitoring Scheduler는 asyncio 기반으로 여러 Source를 동시에(concurrently) polling한다.
- Watch의 Priority(P1/P2/P3)는 동일 Source 내에서 polling 순서/빈도에 영향을 줄 수 있다.
- 각 Source는 `SOURCE_CATALOG.md`에 정의된 **Polling minimum interval**을 가지며, Scheduler는 이 최소
  interval을 절대 위반하지 않는다. Priority는 이 제약 내에서만 순서를 조정하는 역할을 한다.
- Source별 rate limit 관리 상태(마지막 요청 시각, 다음 요청 가능 시각)는 Source 단위로 독립적으로 추적한다.

---

## 6. 알림 계층 (Notification Layer)

- Episode가 새로 열릴 때(취소표 이벤트) 또는 Repeat interval 조건이 충족될 때, Notification Layer가
  Watch에 설정된 채널(Browser / Sound / Discord)로 알림을 발송한다.
- 채널은 서로 독립적으로 동작하며, 한 채널의 실패가 다른 채널이나 Availability 판정에 영향을 주지 않는다.
- Discord Webhook 전송은 별도의 재시도 정책(HTTP 429 → `Retry-After` 대기 후 재시도)을 가지며, 이 재시도는
  알림 전송 계층 내부에서만 처리되고 core monitoring 로직에 영향을 주지 않는다.
- Discord Webhook URL은 DB에는 저장하되, 로그/에러 메시지에는 마스킹 처리하여 노출하지 않는다.
- Browser Notification은 FastAPI ↔ Frontend 간 SSE/WebSocket을 통해 실시간으로 전달되며, 실제 브라우저
  알림 발송(Web Notification API 호출)은 Frontend(React)에서 수행한다.

---

## 7. 데이터 모델 (Stage 2에서 구현됨)

구현 위치: `backend/app/models/`, 마이그레이션: `backend/migrations/versions/0001_initial_schema.py`.

| Entity | 테이블 | 역할 |
|---|---|---|
| **Area** | `area` | 강남 / 홍대 (`AreaCode` enum, unique) |
| **Cafe** | `cafe` | Area에 속함. `adapter_key`로 Source Adapter에 매핑 |
| **Program** | `program` | Cafe에 속한 테마/프로그램 |
| **Session** | `session` | Program + 날짜(`session_date`) + 회차 시간(`start_time`). Asia/Seoul 벽시계 기준 |
| **WatchRule** | `watch_rule` | 사용자가 등록한 감시 단위. Priority, ACTIVE/PAUSED, 알림 채널 3종, Repeat 설정, `alert_on_initial_available`, `last_checked_at` / `last_successful_check_at` / `last_notification_at` 보유 |
| **WatchTarget** | `watch_target` | (WatchRule, Session) 쌍. **하나의 WatchRule이 여러 날짜·여러 회차를 감시하는 수단**이며 실제 polling 단위 |
| **AvailabilityState** | `availability_state` | Session별 최신 관측 상태 (1 Session : 1 row) |
| **AvailabilityEpisode** | `availability_episode` | Session별 AVAILABLE 구간. `closed_at IS NULL`에 걸린 **부분 unique index**로 Session당 열린 Episode를 최대 1개로 강제 |
| **NotificationEvent** | `notification_event` | (WatchRule, Episode, Channel)별 발송 이력과 성공/실패 사유. Webhook URL 등 민감정보 컬럼 없음 |
| **SourceHealth** | `source_health` | Cafe별 최근 상태/마지막 성공·실패 시각 (1 Cafe : 1 row) |

설계 근거:
- **WatchRule / WatchTarget 분리**: 설정은 Rule에, 감시 대상(날짜×회차)은 Target에 둠으로써 하나의 Rule이
  여러 날짜와 여러 회차를 동시에 관리한다 (`REQUIREMENTS.md` §2).
- **Availability는 Session 단위**: §4.2의 Episode 상태 머신이 회차 단위로 독립 관리되므로, 여러 WatchRule이
  같은 Session을 감시해도 Episode는 하나만 존재한다. 알림 중복 여부는 `NotificationEvent`가
  (WatchRule × Episode) 단위로 판단한다.
- **열린 Episode 유일성**: 부분 unique index가 재시작 후 동일 `AVAILABLE`을 새 Episode로 잘못 여는 것을
  DB 레벨에서 차단한다 (`REQUIREMENTS.md` §8).

### 7.1 Timezone 구현
- `app/core/time.py`가 `APP_TIMEZONE = Asia/Seoul`과 `now_utc/now_kst/to_utc/to_kst/ensure_aware`를 제공한다.
- 모든 datetime 컬럼은 `app/db/types.py`의 `TZDateTime` TypeDecorator를 사용한다. 저장 시 UTC로 정규화하고
  조회 시 UTC tzinfo를 다시 부착하므로, **naive datetime은 저장 단계에서 거부**되며 round-trip 결과도 항상
  timezone-aware다. (SQLite는 offset을 보존하지 못하므로 이 계층이 필수다)

---

## 8. Windows 서비스 실행

- Backend(FastAPI + Scheduler)는 Windows에서 background service로 등록 가능해야 한다.
- Windows 로그온/부팅 시 자동 시작이 가능해야 한다.
- 브라우저가 닫혀 있어도 Backend monitoring과 Discord 알림은 계속 동작해야 한다. (Browser Notification만
  브라우저 실행에 의존)

---

## 9. REQUIREMENTS.md와의 정합성 메모

- §4(Episode 상태 머신)는 `REQUIREMENTS.md` §4와 1:1로 대응한다.
- §5(Rate Limit)는 `REQUIREMENTS.md` §5와 1:1로 대응하며, "Priority가 rate limit을 무시하지 않는다"는
  제약이 Scheduler 설계에 그대로 반영되어 있다.
- §6(Notification Layer)은 `REQUIREMENTS.md` §6과 1:1로 대응한다.
