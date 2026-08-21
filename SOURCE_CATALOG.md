# SOURCE_CATALOG.md — EscapeWatch 지원 Source 카탈로그

지원 사이트를 자동으로 무작위 탐색하는 구조는 사용하지 않는다. 지원 대상 Source(방탈출 카페 예약 사이트)는
반드시 이 문서에 **명시적으로** 등록하고 관리한다. Adapter 구현 여부와 무관하게, 조사/검토 대상이 되는 순간
이 문서에 항목을 추가한다.

신규 Source 추가 절차는 `SOURCE_ONBOARDING.md`를 따른다.

---

## 1. 관리 항목 (Schema)

각 Source(카페) 항목은 최소 아래 정보를 관리한다.

| 필드 | 설명 |
|---|---|
| Area | 강남 / 홍대 |
| Cafe | 카페명 |
| Reservation Provider | 예약을 처리하는 플랫폼/솔루션 (자체 시스템 또는 제3자 예약 플랫폼명) |
| Reservation URL | 사용자가 실제 예약하는 페이지 URL |
| API endpoint | 확인된 API/XHR endpoint (있는 경우) |
| API verification 여부 | 해당 endpoint가 실제로 검증되었는지 (Yes/No) |
| Auth requirement | 조회에 인증이 필요한지 여부 및 종류 (None / Public XHR / Login 필요 등) |
| Polling minimum interval | Scheduler가 반드시 지켜야 하는 최소 polling 간격 |
| Implementation status | 아래 §2 상태값 중 하나 |

---

## 2. Implementation Status 정의

| 상태 | 의미 |
|---|---|
| `RESEARCH` | 조사 대상으로 등록만 됨. 아직 API/구조 확인 전 |
| `API_CONFIRMED` | 공식 API 또는 안정적인 JSON/XHR endpoint를 확인함. Adapter 구현 대상 |
| `DOM_ONLY` | API/XHR을 확인하지 못했고 HTML parsing 또는 Playwright Automation으로만 조회 가능함 |
| `ACTIVE` | Adapter 구현이 완료되어 실제로 모니터링 중 |
| `ERROR` | 이전에 `ACTIVE`였으나 현재 지속적으로 오류가 발생하여 조사가 필요한 상태 |
| `UNSUPPORTED` | 자동 조회가 명시적으로 허용되지 않거나 안정적으로 조회할 수 없어 지원하지 않기로 결정한 Source |

`UNSUPPORTED`로 분류하는 근거(예: robots.txt 명시적 금지, 이용약관상 자동화 조회 금지, 안정적 조회 불가 등)는
반드시 §4 비고에 기록한다.

---

## 3. Source 목록

> **현재 상태: 실제 카페 조사가 아직 수행되지 않았다.** 이 Stage는 문서/구조 고정 Stage이므로 이 문서에는
> 검증되지 않은 카페명, URL, endpoint를 임의로 채워 넣지 않는다. 실제 Source 조사는 `SOURCE_ONBOARDING.md`
> 절차에 따라 별도 Stage에서 수행하고, 그 결과를 아래 표에 추가한다.

### 강남 (Gangnam)

| Area | Cafe | Reservation Provider | Reservation URL | API endpoint | API verification | Auth requirement | Polling min interval | Status |
|---|---|---|---|---|---|---|---|---|
| Gangnam | _(TBD)_ | _(TBD)_ | _(TBD)_ | _(TBD)_ | No | _(TBD)_ | _(TBD)_ | `RESEARCH` |

### 홍대 (Hongdae)

| Area | Cafe | Reservation Provider | Reservation URL | API endpoint | API verification | Auth requirement | Polling min interval | Status |
|---|---|---|---|---|---|---|---|---|
| Hongdae | _(TBD)_ | _(TBD)_ | _(TBD)_ | _(TBD)_ | No | _(TBD)_ | _(TBD)_ | `RESEARCH` |

---

## 4. 비고 / UNSUPPORTED 사유 기록

| Cafe | 사유 |
|---|---|
| _(TBD)_ | _(TBD)_ |

---

## 5. 유지 규칙

- 이 문서에 없는 Source는 구현 대상이 아니다.
- 상태 전이(`RESEARCH → API_CONFIRMED → ACTIVE` 등)가 발생할 때마다 이 문서를 갱신하고,
  `CHANGELOG.md`에 변경 사실을 기록한다.
- `Polling minimum interval`은 Scheduler가 반드시 지키는 하드 제약이다 (`ARCHITECTURE.md` §5 참고).
