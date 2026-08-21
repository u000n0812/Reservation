# TEST_GATES.md — EscapeWatch 테스트 전략 및 Stage Gate 기준

이 문서는 Stage별 테스트 전략과 Gate 통과 기준을 정의한다. Stage 진행 규칙(Gate FAIL 시 처리 절차,
보고 형식)은 `PROJECT_RULES.md`를 따른다.

---

## 1. 테스트 원칙

- 테스트를 실행하지 않고 "정상"이라고 판단하지 않는다.
- UI 기능을 변경하면 Browser를 직접 실행하여 확인한다.
- API/HTML parser를 변경하면 fixture 기반 테스트를 실행한다.
- 기존 기능을 변경한 경우 반드시 regression test를 실행한다.
- 자동 테스트로 검증 불가능한 항목(예: 실제 사이트에 대한 실사용 검증)은 "검증 불가" 사유를 명시하고,
  대체 검증 방법(수동 확인 등)을 Completion Report에 기록한다.

---

## 2. 테스트 종류

| 종류 | 대상 | 도구 |
|---|---|---|
| Unit Test | 상태 정규화, Episode 상태 머신, Priority/Rate-limit 계산, Notification 재시도 로직 등 순수 로직 | pytest |
| Fixture Test | Adapter의 parsing 로직 (저장된 실제 응답 fixture를 입력으로 정규화 상태 산출 검증) | pytest |
| Integration Test | FastAPI REST API, SSE/WebSocket 이벤트 흐름, DB 영속화/복원 | pytest + httpx test client |
| Regression Test | 이전 Stage에서 통과한 기존 테스트 전체 | pytest (전체 suite) |
| Browser 검증 | React UI 화면, 알림 클릭 동작, Browser Notification | 실제 Chrome/Edge 수동 실행 (필요 시 Playwright) |
| Manual Source 검증 | 실제 예약 사이트 대상 조회 동작 (남용 금지, 최소 빈도로 수행) | 수동 |

---

## 3. Fixture Test 원칙 (Adapter/Parser 전용)

- 각 Source Adapter는 실제 사이트 응답의 스냅샷(익명화/최소화된 JSON 또는 HTML)을 fixture로 저장한다.
- 최소한 아래 케이스에 대한 fixture를 확보한다.
  - `AVAILABLE`로 정규화되어야 하는 응답
  - `SOLD_OUT`으로 정규화되어야 하는 응답
  - `NOT_OPEN`으로 정규화되어야 하는 응답
  - `CLOSED`로 정규화되어야 하는 응답
  - 예상치 못한 형식이지만 오류는 아닌 응답 (`UNKNOWN`)
  - 깨진/불완전한 응답 (`ERROR`, **`SOLD_OUT`으로 잘못 분류되지 않아야 함을 반드시 검증**)
- fixture는 실제 개인정보/예약자 정보가 포함되지 않도록 정제한다.

---

## 4. Regression Test 정책

- 새 Stage에서 코드를 수정할 때마다, 이전 Stage까지 누적된 전체 자동 테스트 suite를 재실행한다.
- 다음 영역은 특히 회귀에 민감하므로 항상 포함한다.
  1. Episode 상태 머신 (§4.2 ARCHITECTURE.md) — 특히 `ERROR`/`UNKNOWN`이 Episode를 끊지 않는지
  2. `SOLD_OUT → AVAILABLE` 취소표 이벤트 발생 여부
  3. Repeat while available ON/OFF 동작
  4. 재시작 후 Watch/Episode 복원 및 오탐 방지
  5. Discord 429 Retry-After 처리
  6. Source 격리 (한 Source의 오류가 다른 Source를 중단시키지 않는지)

---

## 5. Stage별 Gate 기준

> 실제 Stage 번호/범위는 이 문서 작성 이후 확정되는 Stage 계획에 따라 채워진다. 아래는 문서 Stage(현재
> Stage)와 이후 Stage의 Gate 기준 템플릿이다.

### Stage 0 — 문서/설계 Stage (현재 Stage)
Gate 통과 기준:
- [ ] `PROJECT_RULES.md`, `REQUIREMENTS.md`, `ARCHITECTURE.md`, `TEST_GATES.md`, `SOURCE_CATALOG.md`,
      `SOURCE_ONBOARDING.md`, `UI_GUIDE.md`, `CHANGELOG.md` 8개 문서가 모두 작성됨
- [ ] 문서 간 상호 모순이 없음 (용어, 상태값, 인터페이스 시그니처, 금지 행위 등)
- [ ] 원본 요구사항 44개 항목이 `REQUIREMENTS.md`에 빠짐없이 매핑됨 (§14 추적표)
- [ ] 이 Stage에서 application source code가 작성되지 않았음
- 실패 시: 누락/모순된 부분을 재분석하여 해당 문서만 범위 내에서 수정 후 재검토

### Stage N (이후 Stage, 예시 — 코드 구현 Stage 공통 기준)
Gate 통과 기준(예시, 실제 Stage 계획에서 세부화):
- [ ] 해당 Stage 요구사항 범위의 기능이 구현됨 (범위 외 기능 미구현 확인)
- [ ] 관련 Unit/Fixture/Integration Test가 모두 통과
- [ ] 변경 사항이 UI에 영향을 준 경우, 실제 Browser 검증 완료
- [ ] 전체 Regression Test suite 통과
- [ ] Completion Report 8개 항목(§4.1 `PROJECT_RULES.md`) 작성 완료

---

## 6. Gate FAIL 시 재검증 절차 (요약)

`PROJECT_RULES.md` §3.3과 동일하며, 요약하면:
1. 실패 원인 재분석 → 2. Stage 범위 내 수정 → 3. 실패 테스트 재실행 → 4. Regression 재실행 →
5. 전체 통과 시에만 PASS 선언.
