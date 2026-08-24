# Stage 3 — 스냅샷 저장 · 취소 감지 엔진

관련 문서: [`../COMMON_RULES.md`](../COMMON_RULES.md) · [`TECH_STACK.md`](./TECH_STACK.md) · [`STAGES.md`](./STAGES.md)

**상태: 완료 — Gate PASS**

---

## 1. 목표

> 두 스냅샷을 비교해 `SOLD_OUT → AVAILABLE` 전이만 **정확히** 뽑아낸다.
> **오탐 0 이 최우선**이다. 알림을 하나 놓치는 것보다 헛알림 하나가 훨씬 나쁘다
> (신뢰를 잃으면 사용자가 알림을 끈다).

Stage 2 가 "네트워크 → `FetchResult`" 였다면 Stage 3 는
"`FetchResult` 연속 → `CancellationEvent`" 다. 수집은 손대지 않는다.

---

## 2. 범위

### 2.1 포함

**(1) SQLite 스키마** — `store/schema.py` (SQLAlchemy 2.0 Core 또는 ORM)

| 테이블 | 용도 |
|--------|------|
| `slot_snapshot` | 슬롯 키 + 관측 시각 + 상태. 슬롯 키당 **최신 상태만** 유지(취소 감지는 직전 대비 현재 비교면 충분하고, 이력 전체를 남기면 Stage 6 상시 구동 시 무한히 자란다) |
| `fetch_log` | 수집 성공/실패 이력(카페·날짜·시각·`ok`·`error`). 헬스체크·운영 가시성용 |

Stage 1~2 의 `SlotKey` 를 그대로 기본키로 쓴다. 새 타입을 만들지 않는다.

**(2) SnapshotStore** — `store/snapshot_store.py`
- `save(FetchResult)`: 슬롯별 upsert. **`ok=False` 인 결과는 저장하지 않는다** —
  Stage 2 가 이미 "부분 실패는 전체 실패"로 걸러 줬으므로, 저장 단계에서 또 막아
  실수로 실패 결과가 흘러들어도 스냅샷이 오염되지 않게 한다(이중 방어)
- `previous(cafe_id, target_date)`: 그 날짜의 직전 스냅샷을 슬롯 키별로 돌려준다
- 보관 정책: 지난 날짜 슬롯은 주기적으로 정리(설정 가능한 보관 일수)

**(3) DiffEngine** — `detect/engine.py` — **이 Stage 의 핵심**
- 입력: 이전 스냅샷(슬롯 키 → 상태), 새 `FetchResult`
- 출력: `CancellationEvent` 목록
- **가드 (전부 필수)**:

  | 상황 | 처리 |
  |------|------|
  | 이전 스냅샷 없음 (콜드스타트) | 알림 안 함. 기준선만 저장 |
  | `FetchResult.ok is False` | diff 자체를 건너뜀 (Stage 2 가 막았어도 재확인) |
  | 슬롯이 새 결과에서 사라짐(테마/시간 삭제) | 취소로 보지 않음. 단순 소멸 |
  | 이미 지난 시간 슬롯(`SlotKey.starts_at() < now`) | 무시 |
  | `SOLD_OUT → AVAILABLE` | **이벤트 발생** |
  | `UNKNOWN` 이 관여하는 전이 (양쪽 중 하나라도) | 알림 안 함 |
  | `CLOSED → AVAILABLE` | 알림 안 함(운영시간 변경 등이지 "취소"가 아님) |
  | 같은 슬롯이 쿨다운 내에 또 전이 | 억제 (재발송 방지는 Stage 4 소관이지만, 감지 자체의 중복 억제는 여기서) |

**(4) `CancellationEvent` 도메인 모델**
- `cafe_id`, `theme_id`, `slot_key`, `detected_at`, `previous_status`, `booking_url?`

**(5) 파이프라인 조립** — `detect/pipeline.py`
- `FetchResult` 수신 → 이전 스냅샷 조회 → diff → 이벤트 목록 → 새 스냅샷 저장
- 저장은 **diff 계산 뒤**에 한다(비교 대상과 갱신 대상이 같은 트랜잭션 안에서 섞이면 안 됨)

### 2.2 제외

텔레그램 발송(Stage 4) · 구독(Stage 5) · 스케줄러(Stage 6).
이 Stage 의 산출물은 `CancellationEvent` 목록까지다. 그 이후는 손대지 않는다.

---

## 3. 테스트 계획

시나리오 테스트가 핵심이다. 전부 **오탐 방지**를 증명하는 것들이다.

| # | 시나리오 | 기대 |
|---|----------|------|
| T1 | 정상 취소: A `SOLD_OUT` → B `AVAILABLE` | 이벤트 1건 |
| T2 | 콜드스타트: 이전 스냅샷 없음 | 이벤트 0건, 스냅샷만 저장 |
| T3 | 수집 실패: `FetchResult.ok=False` | diff 스킵, 스냅샷 갱신 안 함 |
| T4 | 사이트 개편으로 파싱 0건 (`ok=False`) | 위와 동일. 전 슬롯 소멸이 취소로 둔갑하지 않음 |
| T5 | 과거 슬롯의 상태 변화 | 무시 |
| T6 | `UNKNOWN` 관여 전이 | 알림 안 함 |
| T7 | `CLOSED → AVAILABLE` | 알림 안 함 |
| T8 | `AVAILABLE → SOLD_OUT` (역방향) | 이벤트 아님(당연히 취소가 아님) |
| T9 | 같은 슬롯이 두 주기 연속 취소로 잡힘(쿨다운 내) | 두 번째는 억제 |
| T10 | 슬롯이 다음 결과에서 통째로 사라짐 | 이벤트 아님 |
| T11 | 한 `FetchResult` 안에 취소·비취소 슬롯 혼재 | 취소분만 이벤트 |
| T12 | 스냅샷 저장이 `ok=False` 결과를 거부 | 이중 방어 확인 |
| T13 | 보관 정책: 오래된 스냅샷 정리 | 설정 일수 이후 삭제 |

---

## 4. Gate

- [ ] T1~T13 전부 통과
- [ ] 오탐 시나리오(T3, T4, T5, T6, T7, T10)에서 이벤트 0건임을 각각 독립적으로 증명
- [ ] Stage 1~2 regression 전체 통과
- [ ] `ruff` / `mypy` / 커버리지 80% 이상
- [ ] 실사이트 데이터로 최소 1회 콜드스타트 → 재수집 시나리오 확인 (수동/스모크)


---

## 5. 실행 기록 (2026-08-24)

### 산출물

| 파일 | 내용 |
|------|------|
| `store/schema.py` | `slot_snapshot`(최신 상태만) · `fetch_log`(운영 가시성) |
| `store/snapshot_store.py` | upsert · 조회 · 이중 방어(`ok=False` 거부) · 보관 정책 |
| `store/database.py` | 엔진/세션 조립 |
| `detect/engine.py` | DiffEngine — 6개 가드 |
| `detect/pipeline.py` | 조회 → diff → 저장 순서 조립 |
| `scripts/detect_smoke.py` | 실사이트 콜드스타트 → 재수집 스모크 |
| `domain/models.py` | `CancellationEvent`, `KST` 시간대 상수 |

### 설계 결정: `SlotKey.starts_at()` 을 KST-aware 로

Stage 1~2 의 `starts_at()` 은 naive datetime 을 돌려줬다. Stage 3 에서
"과거 슬롯 무시" 가드를 짜다가, `FetchResult.fetched_at`(UTC aware)과 비교가
안 되는 것을 발견했다. 대상 카페가 전부 한국 사이트이므로 `KST = UTC+9` 고정
오프셋을 도입해 `starts_at()` 을 KST-aware 로 바꿨다. 여러 시간대를 다루게 되면
`Cafe` 에 timezone 필드를 추가해야 한다는 점을 주석에 남겼다.

### 실측 (2026-08-24)

```
=== 1주기 (콜드스타트) ===
  jigubyeol    ok=True slots=143 events=0
  doomescape   ok=True slots=68  events=0
=== 2주기 (같은 날짜 재수집) ===
  jigubyeol    ok=True slots=143 events=0
  doomescape   ok=True slots=68  events=0
PASS
```

콜드스타트에서 이벤트 0건, 실제 상태 변화가 없는 재수집에서도 0건 — 기대대로다.

### 뮤테이션 테스트가 잡아낸 설계 오류

`DetectionPipeline` 을 "diff 를 먼저, 저장을 그 다음"으로 짜면서, "저장 먼저
하면 자기 자신과 비교해 0건이 된다"는 문서를 썼다. 그런데 `diff()`/`save()`
순서만 바꾸는 뮤테이션을 넣었더니 **테스트가 전부 통과했다.**

원인: `previous` 를 담은 파이썬 딕셔너리는 조회 시점에 이미 메모리로 고정된다.
그 뒤에 `diff()` 를 부르든 `save()` 를 부르든 `previous` 의 내용은 안 바뀐다.
실제로 위험한 것은 **조회 자체를 저장 뒤로 미루는 것**이다. 그 뮤테이션은
두 테스트가 정확히 잡아냈다. 문서와 주석을 이 사실에 맞춰 고쳤다.
(작업 지시에 따라 실패한 가정을 재분석하고 Stage 범위 안에서 수정 — 이 사례는
설계가 아니라 "무엇을 검증하고 있다고 믿었는지"의 착오였다.)

### Gate 판정

| 조건 | 결과 |
|------|------|
| T1~T13 시나리오 | 통과 (17개 시나리오 테스트, T 항목보다 세분화됨) |
| 오탐 시나리오 이벤트 0건 개별 증명 | 통과 |
| Stage 1~2 regression | 통과 |
| `ruff` / `mypy` / 커버리지 | 통과 (100%) |
| 실사이트 콜드스타트 → 재수집 | 통과 |

**GATE RESULT: PASS**
