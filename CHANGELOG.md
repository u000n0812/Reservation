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
