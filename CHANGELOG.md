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
