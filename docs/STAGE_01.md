# Stage 1 — 프로젝트 골격 · 도메인 모델 · 사이트 파서

관련 문서: [`../COMMON_RULES.md`](../COMMON_RULES.md) · [`TECH_STACK.md`](./TECH_STACK.md) · [`STAGES.md`](./STAGES.md)

**상태: 구현 완료 — Gate FAIL (실사이트 미검증)**

---

## 1. 목표

> 네트워크·DB·알림 없이, **저장된 fixture만으로** 필수 3개 사이트의 예약 슬롯을
> **하나의 공통 도메인 모델**로 파싱한다.

이 Stage의 성패가 프로젝트 전체를 좌우한다. 사이트 3곳의 HTML 구조가 제각각이어도
`Slot` 하나로 정규화되면 이후 Stage(감지·알림·확장)는 사이트를 몰라도 된다.

---

## 2. 범위

### 2.1 포함 (In Scope)

**(1) 프로젝트 골격**
- `pyproject.toml` (uv), Python 3.12
- `ruff`, `mypy(strict)`, `pytest` 설정
- 디렉터리 생성: `src/escape_alert/{domain,adapters}`, `tests/{domain,adapters,fixtures}`, `scripts/`
- `Makefile` 또는 `uv run` 태스크: `lint`, `typecheck`, `test`

**(2) 도메인 모델** — `src/escape_alert/domain/models.py` (pydantic v2, frozen)

| 타입 | 필드 |
|------|------|
| `Region` (Enum) | `GANGNAM`, `HONGDAE`, `OTHER` |
| `SlotStatus` (Enum) | `AVAILABLE`, `SOLD_OUT`, `CLOSED`, `UNKNOWN` |
| `Cafe` | `id`, `name`, `region`, `base_url`, `adapter_id`, `enabled` |
| `Theme` | `id`, `cafe_id`, `name`, `booking_url` |
| `SlotKey` | `cafe_id`, `theme_id`, `date`, `start_time` — 해시 가능, 슬롯의 안정적 식별자 |
| `Slot` | `key: SlotKey`, `status`, `raw_label`, `booking_url`, `price?` |
| `RawResponse` | `url`, `status_code`, `text`, `encoding`, `fetched_at` |
| `ParseResult` | `cafe_id`, `slots`, `warnings` |

**(3) 어댑터 인터페이스** — `src/escape_alert/adapters/base.py`

```python
class SiteAdapter(Protocol):
    site_id: str
    region: Region

    def target_requests(self, cafe: Cafe, target_date: date) -> Sequence[RequestSpec]:
        """이 날짜의 예약 현황을 얻기 위해 필요한 요청 목록 (네트워크 X)"""

    def parse(self, cafe: Cafe, responses: Sequence[RawResponse], target_date: date) -> ParseResult:
        """순수 함수. 원문 → 정규화된 Slot 목록"""
```

- **수집(I/O)과 파싱(순수 함수)을 분리**한다. Stage 1은 `parse`만 구현·검증한다.
- `cafe` 를 인자로 받으므로 **같은 예약 솔루션을 쓰는 여러 카페가 어댑터 하나를 공유**할 수 있다
  (설계 시 대비 변경점).
- `AdapterRegistry`: `site_id` → 어댑터 조회, 중복 등록 방지

**(4) 사이트 실측 조사 + fixture 수집**
- `scripts/capture_fixture.py`: URL을 받아 `tests/fixtures/<site_id>/<name>.html`로 원문 저장 (일회성, 수동 실행)
- 사이트별 조사 기록을 `docs/site-survey/<site_id>.md`에 남긴다
  - 예약 현황 페이지의 실제 URL 패턴 / 날짜 파라미터
  - 정적 HTML인지, XHR JSON인지, JS 렌더링인지
  - 문자 인코딩 (EUC-KR/CP949 가능성)
  - 예약가능·마감을 나타내는 텍스트/클래스
  - 로그인 필요 여부 (필요하면 **범위에서 제외**)
- fixture는 최소 2벌: **예약 가능 슬롯이 있는 날** / **대부분 마감된 날**

**(5) 파서 3종 구현**
- `adapters/doomescape.py`
- `adapters/roomlescape.py`
- `adapters/hangul_domain.py` (조사 후 실제 카페명으로 리네임)

**(6) 카페 레지스트리 초안** — `config/cafes.yaml` (3곳, 지역/URL/어댑터 ID)

### 2.2 제외 (Out of Scope)

주기적 수집 · DB 저장 · diff 감지 · 텔레그램 · 구독 · 스케줄러 · Docker
→ 각각 Stage 2~8에서 다룬다. **이 Stage에서 미리 만들지 않는다.**

---

## 3. 테스트 계획

| # | 테스트 | 내용 |
|---|--------|------|
| T1 | 도메인 모델 단위 | `SlotKey` 동등성/해시, 불변성, 잘못된 값 거부 |
| T2 | 사이트별 파서 (3종) | fixture → 슬롯 개수, 특정 슬롯의 날짜·시간·상태 정확성 |
| T3 | 상태 매핑 | "예약가능/가능/○" → `AVAILABLE`, "마감/예약완료/●" → `SOLD_OUT` |
| T4 | 인코딩 | EUC-KR/CP949 fixture에서 한글 테마명이 깨지지 않음 |
| T5 | 어댑터 계약 (parametrized, 전 어댑터 공통) | 반환 타입, `SlotKey` 유일성, `status` 유효값, 날짜가 `target_date`와 일치 |
| T6 | 엣지 케이스 | 빈 페이지 / 깨진 HTML / 404 본문 → 예외 대신 `ParseResult(slots=[], warnings=[...])` |
| T7 | 레지스트리 | 미등록 `site_id` 조회 실패, 중복 등록 거부 |

**원칙**: Stage 1 테스트는 **네트워크에 접속하지 않는다.** fixture만 사용한다.

---

## 4. Gate (통과 조건)

아래를 **모두** 만족해야 PASS.

- [ ] 필수 3개 사이트 각각의 fixture에서 슬롯 1개 이상 파싱
- [ ] 각 사이트에서 `AVAILABLE`과 `SOLD_OUT`을 **둘 다** 최소 1건씩 식별
- [ ] 어댑터 계약 테스트(T5)를 3개 어댑터 전부 통과
- [ ] 엣지 케이스(T6)에서 예외 미발생
- [ ] `pytest` 전체 통과 (실패 0, 임의 skip 0)
- [ ] `ruff check` 경고 0
- [ ] `mypy` 에러 0
- [ ] `src/escape_alert/domain`, `src/escape_alert/adapters` 커버리지 80% 이상
- [ ] 8개 항목 보고 작성 (`COMMON_RULES.md` 2절)

**하나라도 미달이면 FAIL.** 실패 시 Stage 1 범위 안에서만 수정하고 T1~T7 전체를 재실행한다.

---

## 5. 리스크와 대응

| 리스크 | 대응 |
|--------|------|
| 사이트가 JS 렌더링이라 정적 HTML에 슬롯이 없음 | 조사 단계에서 판별 → 해당 어댑터만 Stage 2에서 Playwright 폴백. Stage 1은 렌더링 결과 HTML을 fixture로 저장해 파서 검증 |
| 예약 현황이 XHR JSON으로 내려옴 | 오히려 유리. `parse`가 JSON을 받도록 `RawResponse.text` 그대로 처리 |
| 구형 PHP 사이트의 EUC-KR 인코딩 | T4로 명시적 검증. 인코딩 판별 유틸을 domain이 아닌 어댑터 공용 헬퍼에 배치 |
| 로그인해야 예약 현황이 보임 | **범위에서 제외**하고 사용자에게 보고 (공개 페이지만 다룬다는 원칙) |
| 사이트 개편으로 fixture가 낡음 | fixture에 캡처 날짜 기록, Stage 7의 헬스체크로 조기 감지 |

---

## 6. 착수 전 확인 필요 (사용자 결정 대기)

1. **fixture 수집을 위한 실제 사이트 접속 1회를 허용**하는지 (Stage 1에 필수)
2. 한글 도메인 사이트(`xn--2e0b040a4xj.com`)의 **정식 카페명**
3. 조회 날짜 범위 기본값 — 제안: **오늘 ~ +14일**
4. 폴링 주기 기본값 — 제안: **60초** (사이트당 최소 간격)

미응답 시 3·4는 제안값으로 진행하고, 1은 허용 전까지 fixture 수집을 보류한다.


---

## 7. 실행 기록 (2026-08-23)

### 완료

| 항목 | 파일 |
|------|------|
| 프로젝트 골격 · 툴링 | `pyproject.toml` |
| 도메인 모델 (+ 카페별 `options`, `themes`) | `src/escape_alert/domain/models.py` |
| 라벨/날짜/시각 파싱 primitive | `src/escape_alert/domain/labels.py` |
| 어댑터 인터페이스 · 레지스트리 · 인코딩 | `src/escape_alert/adapters/{base,registry,encoding}.py` |
| **`revmake` 어댑터** (둠이스케이프 · 룸엘이스케이프) | `src/escape_alert/adapters/revmake.py` |
| **`earthstar` 어댑터** (지구별방탈출) | `src/escape_alert/adapters/earthstar.py` |
| 카페 레지스트리 (URL·지점·테마 실값) | `config/cafes.yaml` |
| 계약 스위트 · 참조 어댑터 | `tests/adapters/{contract,fake_site}.py` |
| 사이트 조사 기록 | `docs/site-survey/*.md` |

어댑터가 **2개로 3개 카페**를 담당한다. 둠이스케이프와 룸엘이스케이프는 같은
`?go=rev.make` 레거시 솔루션이라 어댑터 하나를 공유한다. 같은 어댑터가
포인트나인·클레버타운·나비잠·황금열쇠에도 그대로 적용된다(확장성 근거).

### 미완료 (차단)

| 항목 | 사유 |
|------|------|
| 실사이트 접속 조사 | egress 정책이 세 호스트 CONNECT 를 403 거부 |
| 실사이트 캡처 fixture | 위와 동일 |
| 파서의 실사이트 검증 | 위와 동일 |

현재 fixture 는 공개 크롤러 구현에서 확인한 구조를 **재구성**한 것이다
(`tests/fixtures/README.md`). 따라서 테스트는 "파서가 문서화된 구조와 일치한다"만
증명하며, "실제 사이트에서 동작한다"는 증명하지 못한다.

### Gate 판정

| 조건 | 결과 |
|------|------|
| 3개 사이트 fixture 파싱 | 재구성 fixture 로 통과 / **실사이트 미검증** |
| `AVAILABLE`·`SOLD_OUT` 동시 식별 | 통과 (3개 카페 모두) |
| 계약 테스트 통과 | 통과 (3개 어댑터 전부) |
| 엣지 케이스 예외 미발생 | 통과 |
| `pytest` 전체 통과 | 통과 (166 passed) |
| `ruff check` / `ruff format` | 통과 |
| `mypy` | 통과 |
| 커버리지 80% 이상 | 통과 (100%) |

**GATE RESULT: FAIL** — 실사이트로 검증하지 못했다.

원인은 코드가 아니라 **클라우드 환경의 network access 설정(`Trusted`)** 이다.
`Trusted` 허용 목록에는 개발 인프라(패키지 매니저·GitHub·클라우드)만 들어 있고
일반 웹사이트는 종류를 불문하고 하나도 없다. 철도·영화관·티켓 사이트도 동일하게 403이다.
자세한 내용과 해소 절차는 [`../README.md`](../README.md) 의 "네트워크 차단 — 원인과 해소 방법".

해소 후 아래 한 줄로 Gate 를 닫을 수 있다.

```bash
python scripts/verify_live.py --save-fixtures
```
