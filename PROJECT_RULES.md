# PROJECT_RULES.md — EscapeWatch 공통 규칙

## 1. 프로젝트 개요

**EscapeWatch**는 서울 강남과 홍대에 위치한 지원 대상 방탈출 카페의 예약 정보를 자동으로 조회하는
**Windows 기반 로컬 서비스**다.

사용자가 특정 지역 → 카페 → 프로그램 → 날짜 → 회차를 선택해 감시(Watch)를 등록하면,
매진된 회차에서 취소가 발생해 실제 예약 가능한 상태가 되었을 때 알림을 보낸다.

> **EscapeWatch는 자동 예약 프로그램이 아니다.** 예약 가능 여부를 감지하고 알리는 것까지가 범위이며,
> 예약/결제 행위 자체는 절대 수행하지 않는다. (자세한 금지 항목은 `REQUIREMENTS.md`의 Prohibited Behavior 참조)

이 문서(`PROJECT_RULES.md`)는 프로젝트 전 기간에 걸쳐 항상 참고해야 하는 **최상위 공통 규칙**이다.
기능 요구사항, 아키텍처, 테스트 기준 등 세부 내용은 아래 문서 체계를 따른다.

---

## 2. 문서 체계 (Project Documents)

| 문서 | 내용 |
|---|---|
| `PROJECT_RULES.md` | (본 문서) Stage-Gate 규칙, 개발 순서, 보고 형식, 문서 체계 |
| `REQUIREMENTS.md` | 기능/비기능 요구사항, Availability Episode 정의, 금지 행위 |
| `ARCHITECTURE.md` | 기술 스택, 시스템 구조, Adapter 인터페이스, 데이터 흐름, 복원 전략 |
| `TEST_GATES.md` | Stage별 테스트 전략과 Gate 통과 기준 |
| `SOURCE_CATALOG.md` | 지원 Source(카페/사이트) 명시적 목록과 상태 관리 |
| `SOURCE_ONBOARDING.md` | 신규 Source를 조사하고 추가하는 절차 |
| `UI_GUIDE.md` | UI 디자인 원칙, 색상, 화면 구성 |
| `CHANGELOG.md` | Stage/버전별 변경 이력 |

문서 간 내용이 겹치는 경우, 아래 우선순위를 따른다 (더 구체적인 문서가 우선):
`REQUIREMENTS.md`(무엇을) > `ARCHITECTURE.md`(어떻게) > `PROJECT_RULES.md`(어떤 순서/규율로).

---

## 3. Stage-Gate 규칙

### 3.1 기본 원칙
- 프로젝트는 여러 Stage로 나누어 순차적으로 진행한다.
- 각 Stage는 완료 조건(Gate)을 통과해야만 다음 Stage로 진행할 수 있다.
- 현재 Stage의 Gate가 **FAIL**이면 절대 다음 Stage로 넘어가지 않는다.
- Gate가 **PASS**가 되더라도 다음 Stage는 **자동으로 시작하지 않는다**. 반드시 사용자의 확인/지시를 받은
  뒤에 다음 Stage를 시작한다.
- 현재 Stage의 요구사항 범위를 벗어난 기능(미래 Stage 기능)을 미리 구현하지 않는다.

### 3.2 개발 순서 (Development Order)

모든 개발(코드가 작성되는 Stage부터)은 반드시 다음 순서를 따른다.

```
요구사항 확인 → 구현 → 자동 테스트 → 실제 또는 Browser 검증
→ Regression Test → Completion Report → Gate PASS → 다음 Stage
```

세부 규칙:
- 현재 Stage가 PASS되기 전에는 다음 Stage 구현을 시작하지 않는다.
- 테스트를 실행하지 않고 "정상"이라고 판단하지 않는다.
- UI 기능을 변경하면 Browser를 직접 실행하여 확인한다.
- API/HTML parser를 변경하면 fixture 기반 테스트를 실행한다.
- 기존 기능을 변경한 경우 반드시 regression test를 실행한다.

### 3.3 Gate가 FAIL인 경우 처리 절차
1. 실패한 테스트와 실패 원인을 다시 분석한다.
2. 현재 Stage의 요구사항 범위 안에서만 문제를 수정한다. (범위를 벗어난 리팩토링/기능 추가 금지)
3. 실패했던 테스트를 다시 실행한다.
4. 수정으로 인해 기존 기능이 영향을 받았을 가능성이 있으므로, 기존 regression test도 다시 실행한다.
5. 모든 테스트(신규 + regression)가 통과하기 전까지는 PASS로 판단하지 않는다.

### 3.4 문서 전용 Stage (본 Stage 포함)
코드가 아닌 문서를 작성하는 Stage(예: 본 Stage)에서는:
- application source code를 작성하지 않는다.
- "테스트"는 문서 간 상호 모순 검토, 요구사항 누락 검토로 대체한다.
- Gate 통과 기준은 `TEST_GATES.md`에 Stage별로 명시한다.

---

## 4. 완료 보고 형식 (Completion Report)

작업 완료 후에는 아래 형식으로 보고한다. Stage의 성격에 따라 다음 두 형식 중 해당하는 것을 사용한다.

### 4.1 코드 구현 Stage 보고 형식
1. 실패 원인
2. 수정 내용
3. 변경 파일
4. 실행한 테스트
5. 테스트 결과
6. Regression 결과
7. 남아 있는 문제
8. GATE RESULT: PASS 또는 FAIL

### 4.2 문서/설계 Stage 보고 형식
1. Created Documents
2. Requirements Summary
3. Architecture Decisions
4. Test Strategy
5. Unresolved Issues
6. Files Created
7. GATE RESULT: PASS 또는 FAIL

> 두 형식 모두, PASS가 되어도 다음 Stage를 자동으로 시작하지 말고 반드시 멈춰서 다음 지시를 기다린다.

---

## 5. 핵심 불변 원칙 (Non-negotiable Principles)

- EscapeWatch는 조회/감지/알림만 수행한다. 예약, 결제, 예약 선점, 타 사용자 예약 변경/취소는 절대 하지 않는다.
- CAPTCHA 우회, 로그인 보안 우회, anti-bot 우회, rate-limit 우회, proxy/IP rotation, 인증 체계 우회를
  구현하지 않는다. (전체 목록은 `REQUIREMENTS.md` Prohibited Behavior 참조)
- 지원 사이트는 자동 무작위 탐색이 아니라 `SOURCE_CATALOG.md`에서 명시적으로 관리한다.
- Source(예약 사이트)별 구현은 Adapter로 분리하며, core monitoring 코드에 특정 사이트의 selector나
  endpoint를 직접 넣지 않는다.
- 서버 기본 binding은 `127.0.0.1`로 제한한다.
- 시간대는 항상 `Asia/Seoul` 기준이며, DB에는 timezone-aware datetime을 사용한다.

---

## 6. 참고 사항
- 이 파일은 프로젝트 전체에서 공통으로 적용되는 규칙이므로, 이후 모든 작업 시작 전에 반드시 다시 읽고 따른다.
- 세부 요구사항은 `REQUIREMENTS.md`, 아키텍처는 `ARCHITECTURE.md`, 테스트 기준은 `TEST_GATES.md`를 참고한다.
