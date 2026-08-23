# CLAUDE.md

## 최우선 규칙

작업을 시작하기 전에 **반드시 [`COMMON_RULES.md`](./COMMON_RULES.md) 를 읽고 그 규칙을 따른다.**

핵심 요약(자세한 내용은 `COMMON_RULES.md` 참고):

- Stage 단위로 진행하고, 각 Stage 끝의 Gate가 **FAIL이면 다음 Stage로 넘어가지 않는다.**
- 수정은 **현재 Stage의 요구사항 범위 안에서만** 한다.
- 실패한 테스트 + **기존 regression test**를 함께 재실행한다.
- **모든 테스트가 통과하기 전까지 PASS로 판단하지 않는다.**
- 작업 후에는 항상 **8개 항목 보고 형식**으로 보고한다.
- **PASS여도 다음 Stage를 자동으로 시작하지 않고 멈춘다.**

## 프로젝트

강남·홍대 방탈출 카페의 예약 취소를 감지해 **텔레그램**으로 알림하는 앱.

## 문서 맵

| 문서 | 내용 |
|------|------|
| [`COMMON_RULES.md`](./COMMON_RULES.md) | 공통 규칙 · Stage/Gate 원칙 · 8개 항목 보고 형식 |
| [`docs/TECH_STACK.md`](./docs/TECH_STACK.md) | 기술 스택 · 아키텍처 · 대상 사이트 · 취소 감지 규칙 |
| [`docs/STAGES.md`](./docs/STAGES.md) | Stage 1~8 전체 로드맵과 각 Gate |
| [`docs/STAGE_01.md`](./docs/STAGE_01.md) | 현재 Stage 상세 명세 |

## 현재 위치

**Stage 1 — Gate FAIL.** 어댑터 2개(`revmake`, `earthstar`)로 필수 3개 카페를 모두 구현했으나,
egress 정책으로 대상 사이트에 접속할 수 없어 **실사이트 검증을 못 했다.**
fixture 는 공개 크롤러 구현 기반 재구성본이다.
차단이 해소되기 전까지 Stage 2 로 넘어가지 않는다.
상세: [`docs/STAGE_01.md`](./docs/STAGE_01.md), [`docs/site-survey/README.md`](./docs/site-survey/README.md)
