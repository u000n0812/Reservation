# CHANGELOG.md — EscapeWatch 변경 이력

이 문서는 Stage/버전 단위의 주요 변경 사항을 기록한다. 형식은 [Keep a Changelog](https://keepachangelog.com/)
스타일을 단순화하여 사용한다.

형식:
```
## [Stage N] - YYYY-MM-DD
### Added / Changed / Fixed / Docs
- 항목
```

---

## [Stage 5] - 2026-08-21

### Added
- Availability Episode 상태 머신(`app/monitoring/episode.py`) — 취소표 감지 핵심 로직.
  사이트 지식 없이 정규화된 6개 상태만 소비한다.
  - `SOLD_OUT → AVAILABLE`을 취소표 이벤트로 판정 (`is_cancellation`).
  - `ERROR`/`UNKNOWN`은 Episode를 열지도 닫지도 않으며, **마지막 확정 상태를 덮어쓰지 않는다** —
    따라서 `SOLD_OUT → ERROR → AVAILABLE`도 취소표로 인식된다.
  - `SOLD_OUT`/`NOT_OPEN`/`CLOSED`만 Episode를 종료한다.
  - 종료 후 재등장은 새 Episode이자 새 이벤트.
  - DB에 열린 Episode가 있으면 재개(resume)하므로 재시작이 취소표로 오인되지 않는다.
- `AvailabilityState.last_observed_status` 컬럼 추가 (migration `0002_last_observed_status`).
  `status`는 **마지막 확정 상태**(Episode 판정용), `last_observed_status`는 ERROR 포함 원본 관측값(표시용).
- 테스트 37건: 상태 머신 28건, 재시작 안전성 5건, Adapter 연동 end-to-end 4건.

### Fixed
- 첫 관측 시 방금 생성한 state 행에서 `previous_status`를 읽어 슬롯이 자기 자신의 이전 상태가 되던 결함.
  최초 `AVAILABLE`이 취소표로 잘못 분류될 수 있었다.

### Notes
- Scheduler와 알림 전송 계층은 이번 Stage 범위가 아니다. 상태 머신은 무엇이 일어났는지만 보고하며,
  누구에게 몇 번 알릴지는 알림 계층이 Watch 설정을 적용해 결정한다.

---

## [Stage 4] - 2026-08-21 — 보류 (BLOCKED)

### Added
- 필수 Source 3개를 `SOURCE_CATALOG.md` §4.2에 `RESEARCH` 상태로 등록 (URL만 확정, 나머지 `TBD`):
  - S-01 지구별 — `https://www.xn--2e0b040a4xj.com/`
  - S-02 doomescape — `https://doomescape.com/layout/res/home.php?go=main`
  - S-03 roomlescape — `https://www.roomlescape.com/`
- 이 3개 외에도 다양한 카페를 지원해야 한다는 요구사항을 카탈로그에 명시.

### Notes
- Source Research(Network/API 확인)는 **미수행**. 개발 세션의 조직 egress 정책이 세 호스트를 모두 차단한다
  (`403 CONNECT`, 브라우저에서는 `ERR_TUNNEL_CONNECTION_FAILED`). curl과 Chromium 양쪽에서 확인했다.
  우회는 프로젝트 규칙(rate limit·인증 우회 금지)과 프록시 지침(정책 거부는 재시도·우회 금지) 모두에
  위배되므로 시도하지 않았다.
- 카페 공식 상호, Area(강남/홍대), Provider, endpoint 등 검증되지 않은 값은 추정해 기록하지 않았다.

### Changed
- `SOURCE_CATALOG.md`: 조사 결과를 담을 스키마를 확장 (Endpoint, HTTP method, Required parameters,
  Program/Session ID format, Date format, Availability field, Booking enabled field, Remaining capacity,
  Booking URL format, Robots/ToS check 등) 및 `Verification level`(FULL/LISTING_ONLY/NONE) 정의 추가.
  민감정보(Cookie/Token/Password) 기록 금지를 문서 상단에 명시.
- `SOURCE_ONBOARDING.md` §3.1~3.2: 조사 방법(정상 사용자 동작만 재현)과 캡처할 값 체크리스트 추가.

---

## [Stage 3] - 2026-08-21

### Added
- `CafeAdapter`(= `ProviderAdapter`) 인터페이스: `list_programs`, `list_sessions`,
  `get_availability`, `verify_bookable`, `get_booking_url`, `health_check` (전부 async).
- Adapter 전용 DTO(`ProgramInfo`, `SessionInfo`, `AvailabilityResult`, `HealthCheckResult`) —
  frozen dataclass이며 ORM/DB session에 의존하지 않음.
- `SourceError` 계층(`SourceUnavailableError`, `SourceParseError`, `SourceRateLimitedError`).
- Isolation 계층(`app/adapters/isolation.py`): 어떤 예외도 `ERROR`로 변환하여 **`SOLD_OUT`으로는 절대
  변환하지 않으며**, `gather_availability`/`gather_health`로 Source 간 장애 전파를 차단.
- `resolve_availability`: `AVAILABLE`일 때만 `verify_bookable`을 호출하는 재검증 규칙 구현.
  검증이 부정되면 `UNKNOWN`, 검증 자체가 실패하면 `ERROR`로 판정.
- 명시적 `AdapterRegistry` — 자동 탐색 없이 등록된 Source만 사용.
- `FakeCafeAdapter` 및 fixture 빌더: 6개 상태 스크립팅, 예외 주입, 여러 프로그램/날짜/회차 지원.
- Adapter Contract Test 34건(구현 비의존), Fake source 21건, Failure isolation 8건, Registry 6건.

### Changed
- `ARCHITECTURE.md` §3을 구현된 Adapter 계층에 맞게 갱신 (§3.2.1 Isolation, §3.2.2 Registry,
  §3.6 Fake, §3.7 Contract Test 추가).

### Notes
- 이번 Stage에서 실제 방탈출 예약 사이트에는 접근하지 않았다. Adapter 계층에 HTTP client와
  Playwright 사용처가 전혀 없으며, URL은 `example.com` placeholder만 사용한다.
- 전역 registry는 비어 있다 — `SOURCE_CATALOG.md`에 `ACTIVE` Source가 아직 없기 때문.

---

## [Stage 2] - 2026-08-21

### Added
- Domain model 10종 구현: `Area`, `Cafe`, `Program`, `Session`, `WatchRule`, `WatchTarget`,
  `AvailabilityState`, `AvailabilityEpisode`, `NotificationEvent`, `SourceHealth`.
- `WatchRule` + `WatchTarget` 구조로 하나의 감시 규칙이 여러 날짜·여러 회차를 동시에 관리하도록 구성.
- `app/core/time.py` (Asia/Seoul 정책 helper)와 `app/db/types.py`의 `TZDateTime` TypeDecorator 추가 —
  naive datetime을 저장 단계에서 거부하고 round-trip 시 항상 timezone-aware 값을 반환.
- `availability_episode`에 `closed_at IS NULL` 부분 unique index를 추가하여 Session당 열린 Episode를
  최대 1개로 강제 (재시작 후 동일 AVAILABLE의 중복 Episode 생성 차단).
- Alembic 설정 및 초기 migration(`0001_initial_schema`). 접속 문자열은 커밋하지 않고 런타임 주입.
- SQLite connection마다 `PRAGMA foreign_keys=ON`을 적용하여 ON DELETE CASCADE가 실제로 동작하도록 함.
- Backend 테스트 50건 추가 (CRUD, 복수 날짜/회차, priority, 알림 설정, Episode, 재시작 persistence,
  timezone 변환, 빈 DB로부터의 migration).

### Changed
- `ARCHITECTURE.md` §7을 구현된 스키마에 맞게 갱신 (개념 모델 → 실제 테이블/설계 근거).
  기존 개념상의 `Watch`는 `WatchRule`/`WatchTarget`으로, `NotificationLog`는 `NotificationEvent`로 확정.
- ruff 대상에서 Alembic 자동생성 디렉터리(`migrations/versions`)를 제외.

### Notes
- 이번 Stage 범위에 따라 예약 사이트 연동(Adapter)과 Scheduler는 구현하지 않음.

---

## [Stage 1] - 2026-08-21

### Added
- Backend skeleton: FastAPI 앱과 `GET /health` 엔드포인트.
- Frontend skeleton: React + TypeScript + Vite, "EscapeWatch" 제목과 Backend 연결 상태 표시.
- 프로젝트 구성: backend/frontend dependency 관리, pytest, vitest, ruff/oxlint, prettier,
  `.env.example`(backend/frontend), 루트 `.gitignore`.

---

## [Stage 0] - 2026-08-21

### Docs
- 프로젝트 이름을 EscapeWatch로 확정하고 프로젝트 목표를 문서화.
- `PROJECT_RULES.md`: Stage-Gate 규칙, 개발 순서, 보고 형식, 핵심 불변 원칙을 EscapeWatch 기준으로 갱신.
- `REQUIREMENTS.md` 신규 작성: 원본 요구사항 44개 항목(강남/홍대 구조, Availability 상태 정규화,
  Availability Episode, Repeat while available, Priority/Rate-limit, 알림 채널, 다중 Source, Watch 생명주기,
  timezone, Windows 서비스, 금지 행위 등) 문서화 및 추적표 작성.
- `ARCHITECTURE.md` 신규 작성: 기술 스택(FastAPI/React/SQLite 등), 시스템 컴포넌트 구조, `CafeAdapter`
  인터페이스, 상태 정규화 및 Episode 상태 머신, 스케줄링/Rate-limit 원칙, 알림 계층, 데이터 모델 개요.
- `TEST_GATES.md` 신규 작성: 테스트 종류, Fixture Test 원칙, Regression 정책, Stage별 Gate 기준 템플릿.
- `SOURCE_CATALOG.md` 신규 작성: Source 관리 스키마와 상태값 정의. 실제 카페 조사가 아직 수행되지 않아
  강남/홍대 항목은 TBD 상태로 남김.
- `SOURCE_ONBOARDING.md` 신규 작성: 신규 Source 조사 → 허용 여부 판단 → Adapter 구현 → 활성화까지의
  8단계 절차 정의.
- `UI_GUIDE.md` 신규 작성: Minimal Desktop Dashboard 원칙, 색상 규칙, 금지 스타일, 화면 구성(기본 Table,
  Filter, Watch 생성, Watch List/Source Health/Settings/Notification Test).
- 이번 Stage에서는 application source code를 작성하지 않음.

### GATE
- Stage 0 GATE RESULT: 본문 하단 Completion Report 참고.
