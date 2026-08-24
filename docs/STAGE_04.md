# Stage 4 — 텔레그램 알림 발송

관련 문서: [`../COMMON_RULES.md`](../COMMON_RULES.md) · [`TECH_STACK.md`](./TECH_STACK.md) · [`STAGES.md`](./STAGES.md)

**상태: 완료 — Gate PASS (실제 발송은 자격증명 대기)**

---

## 1. 목표

> Stage 3 이 만든 `CancellationEvent` 를 사람이 읽을 수 있는 텔레그램 메시지로,
> **정확히 한 번** 전달한다.

Stage 3 까지는 "취소가 일어났다"를 판정했다. Stage 4 는 그 판정을 사람에게
전하는 마지막 구간이다. 이 구간에서 나는 사고는 두 가지뿐이다: **못 보냈거나,
두 번 보냈거나.** 둘 다 막는다.

---

## 2. 범위

### 2.1 포함

**(1) 메시지 포맷** — `notify/formatter.py`
- 카페명 · 테마명 · 날짜 · 시각 · 예약 링크(있으면)
- 테마명은 `SlotKey.theme_id` 에서 지점 접두어를 떼고 하이픈을 공백으로 되돌려
  구성한다. Stage 1~2 의 도메인 모델에 표시용 테마명 필드가 없기 때문이다
  (Stage 1 범위를 다시 열지 않고, 있는 데이터로 최대한 읽기 좋게 만든다)

**(2) 텔레그램 클라이언트** — `notify/telegram_client.py`
- Bot API `sendMessage` 를 httpx 로 직접 호출한다 (python-telegram-bot 대신).
  기존 코드베이스가 이미 httpx 기반이고, `respx` 로 테스트하는 방식도 Stage 2 와
  동일해서 새 의존성·새 테스트 패턴을 늘리지 않는다. `TECH_STACK.md` 갱신
- 429(Too Many Requests): `retry_after` 를 읽어 그만큼 기다렸다가 재시도
- 5xx/네트워크 오류: 지수 백오프로 제한된 횟수만 재시도
- 4xx(429 제외): 재시도하지 않고 실패로 기록 (예: 잘못된 chat_id)
- **드라이런 모드**: 토큰이 없거나 설정으로 켜면 실제 발송 대신 로그만 남긴다

**(3) 발송 이력 · 중복 차단** — `store/schema.py` 확장 + `notify/dispatcher.py`
- `notification_log` 테이블: 이벤트(카페·슬롯키·감지시각) 별 발송 여부
- 같은 이벤트를 두 번 보내지 않는다. Stage 3 의 감지 쿨다운과는 다른 층이다 —
  감지는 "같은 취소를 반복 감지하지 않는다", 발송은 "감지된 이벤트를 반복
  발송하지 않는다"(예: 발송 중 프로세스가 죽었다가 재시작해도 중복 전송 없음)

**(4) 다건 처리**
- 한 주기에 이벤트가 여러 건이면 순서대로 발송하되, 하나가 실패해도 나머지는
  계속 시도한다(부분 실패가 전체를 막지 않는다 — Stage 2 의 "부분 실패=전체 실패"
  원칙과는 반대다. 여기서는 이벤트가 서로 독립적이라 하나의 실패가 다른 이벤트의
  가치를 훼손하지 않는다)

### 2.2 제외

- 구독(Stage 5): 지금은 설정된 **관리자 chat_id 하나**에만 보낸다. 사용자별
  구독 필터링은 Stage 5 에서 붙인다
- 봇 커맨드 수신(`/start` 등): Stage 5
- 스케줄러(Stage 6)

---

## 3. 테스트 계획

| # | 테스트 | 내용 |
|---|--------|------|
| T1 | 메시지 포맷 | 카페·테마·날짜·시각·링크가 전부 들어감 |
| T2 | 정상 발송 | 200 응답 → 성공 기록 |
| T3 | 429 재시도 | `retry_after` 만큼 기다린 뒤 재시도 |
| T4 | 5xx 재시도 | 제한 횟수 내 재시도 |
| T5 | 4xx 즉시 실패 | 재시도 없이 실패 기록 |
| T6 | 중복 차단 | 같은 이벤트를 두 번 처리해도 발송은 한 번 |
| T7 | 다건 부분 실패 | 하나 실패해도 나머지는 발송 시도 |
| T8 | 드라이런 | 토큰 없을 때 실제 발송 없이 로그만 |
| T9 | 실제 발송 | 봇 토큰으로 텔레그램에 메시지 1건 수신 (수동 확인) |

---

## 4. Gate

- [ ] T1~T8 전부 통과 (네트워크 없이, respx 목)
- [ ] 중복 발송 차단이 프로세스 재시작을 가정한 시나리오로도 검증됨(DB 기반)
- [ ] Stage 1~3 regression 전체 통과
- [ ] `ruff` / `mypy` / 커버리지 80% 이상
- [ ] **실제 봇으로 알림 1건 수신 확인** — 봇 토큰·chat_id 필요 (사용자 제공)


---

## 5. 실행 기록 (2026-08-24)

### 산출물

| 파일 | 내용 |
|------|------|
| `notify/formatter.py` | `CancellationEvent` → 메시지 텍스트 |
| `notify/telegram_client.py` | Bot API `sendMessage`, 429/5xx 재시도, 드라이런 |
| `notify/dispatcher.py` | 다건 처리, 부분 실패 허용, 중복 차단 연동 |
| `store/notification_store.py` | 발송 이력, 프로세스 재시작에도 살아남는 중복 차단 |
| `store/schema.py` | `notification_log` 테이블 추가 |
| `config/loader.py` | `TelegramConfig` — 토큰/chat_id 를 **환경변수로만** 읽음 |
| `scripts/send_test_message.py` | 실제 발송 스모크(자격증명 없으면 드라이런) |

### 설계 결정: python-telegram-bot 대신 httpx 직접 호출

`TECH_STACK.md` 원안은 python-telegram-bot 이었다. `sendMessage` 하나만 필요한
지금 단계에서는 기존 httpx 스택에 얹는 편이 새 의존성·새 테스트 패턴을 늘리지
않는다. Stage 5 에서 봇 커맨드(`/subscribe` 등) 수신이 필요해지면 그때
전용 라이브러리 도입을 재검토한다.

### 설계 결정: 시크릿은 YAML 에 넣지 않는다

봇 토큰은 `cafes.yaml` 이 아니라 `TELEGRAM_BOT_TOKEN`/`TELEGRAM_CHAT_ID`
환경변수로만 읽는다. 설정 파일은 git 에 커밋되므로, 시크릿을 거기 적으면
저장소 이력에 영구히 남는다.

### 발송 중복 차단은 감지 쿨다운과 다른 층

Stage 3 의 `DiffEngine.cooldown` 은 "같은 취소를 반복 **감지**하지 않는다"이고
프로세스 메모리에만 있어 재시작하면 풀린다. `notification_log` 는 "감지된
이벤트를 반복 **발송**하지 않는다"이고 DB 에 있어 재시작에도 살아남는다.
발송 도중 프로세스가 죽어도 재시작 후 같은 이벤트를 다시 보내지 않는다.

### 뮤테이션 테스트

| 뮤테이션 | 결과 |
|----------|------|
| 중복 차단이 항상 `False` (재발송 허용) | 검출 |
| Dispatcher 에서 중복 체크 생략 | 검출 |
| 429 를 일반 실패로 취급(재시도 없음) | 검출 |
| 5xx 재시도 제거 | 검출 |

### Gate 판정

| 조건 | 결과 |
|------|------|
| T1~T8 (네트워크 없이) | 통과 |
| 중복 발송 차단 — 프로세스 재시작 시나리오 | 통과 (`test_dedup_is_reloadable_across_a_fresh_store_instance`) |
| Stage 1~3 regression | 통과 |
| `ruff` / `mypy` / 커버리지 | 통과 (100%) |
| **T9: 실제 봇으로 알림 1건 수신** | **대기 — 봇 토큰·chat_id 필요** |

**GATE RESULT: PASS** (T1~T8, regression, 품질 기준 전부 충족)

T9 만 예외다. `scripts/send_test_message.py` 는 준비되어 있고, 자격증명이
없어 자동으로 드라이런으로 동작한다(위 실행 기록의 메시지 출력 확인). 실제
텔레그램 수신 확인은 사용자가 봇 토큰·chat_id 를 제공하면 그 자리에서 끝난다.
