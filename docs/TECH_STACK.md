# 기술 스택 & 아키텍처 결정 (ADR)

관련 문서: [`../COMMON_RULES.md`](../COMMON_RULES.md) · [`STAGES.md`](./STAGES.md)

---

## 1. 제품 정의

강남·홍대 방탈출 카페의 **예약 취소를 감지**해 **텔레그램으로 알림**한다.

- **취소 감지의 정의**: 이전 스냅샷에서 `SOLD_OUT`이던 슬롯이 현재 스냅샷에서 `AVAILABLE`로 바뀐 것
- **알림 채널**: 텔레그램 (확정)
- **하지 않는 것**: 자동 예약(매크로 예약), 로그인 필요 영역 접근, 결제

> **설계 원칙**: 본 앱은 *공개된 예약 현황 페이지를 읽어 사용자에게 알려주는* 도구다.
> 예약 자체를 대신 수행하지 않는다. 소상공인 서버에 부담을 주지 않도록 요청 예산을 지킨다.

---

## 2. 대상 사이트 (확정)

### 2.1 필수 사이트 (사용자 지정)

| ID | URL | 비고 |
|----|-----|------|
| `hangul-domain` | https://www.xn--2e0b040a4xj.com/ | 한글 도메인. 정식 카페명은 Stage 1 실측 조사에서 확정 |
| `doomescape` | https://doomescape.com/layout/res/home.php?go=main | 둠이스케이프. 구형 PHP(`?go=` 라우팅) 구조로 추정 |
| `roomlescape` | https://www.roomlescape.com/ | 룸이스케이프 |

### 2.2 확장 대상

"이외에도 다양한 방탈출 카페" 요구사항은 **어댑터 레지스트리 + 선언형 설정**으로 해결한다.

- 사이트별 로직은 `SiteAdapter` 하나로 격리 → 카페 추가가 다른 카페에 영향을 주지 않음
- 구조가 흔한 사이트는 **코드 없이 YAML(CSS 셀렉터) 만으로** 추가 (Stage 7)
- 카페 목록은 `config/cafes.yaml` 한 곳에서 관리 (지역/활성화/폴링주기 포함)

---

## 3. 기술 스택 (확정)

| 영역 | 선택 | 이유 |
|------|------|------|
| 언어/런타임 | **Python 3.12** | 스크래핑·파싱 생태계가 가장 두껍고, 텔레그램/스케줄러 라이브러리가 성숙 |
| 패키지 관리 | **uv** + `pyproject.toml` | 빠르고 lock 파일로 재현 가능 |
| HTTP 수집 | **httpx** (async) + **tenacity** | async 동시 수집, HTTP/2, 재시도/백오프 |
| HTML 파싱 | **BeautifulSoup4 + lxml** | CSS 셀렉터, 깨진 HTML 관대하게 처리(구형 사이트 대응) |
| JS 렌더링 | **Playwright (Chromium)** | 정적 파싱이 불가능한 사이트 **전용 폴백**. 기본은 httpx |
| 데이터 모델 | **pydantic v2** | 불변 모델 + 설정 검증 |
| 저장소 | **SQLite + SQLAlchemy 2.0 + aiosqlite** | 단일 프로세스에 충분, 파일 하나로 백업/이식 용이 |
| 스케줄러 | **APScheduler (AsyncIOScheduler)** | 사이트별 주기/지터를 인프로세스로 관리 |
| 알림 | **python-telegram-bot 21.x** | 알림 발송 + 구독 커맨드 수신을 한 라이브러리로 |
| 설정 | **YAML + pydantic-settings** | 카페 레지스트리는 YAML, 시크릿은 환경변수 |
| 테스트 | **pytest, pytest-asyncio, respx, freezegun** | 네트워크 없이 fixture 기반 테스트 |
| 품질 | **ruff, mypy(strict)** | Gate 판정의 객관적 근거 |
| 배포 | **Docker (단일 컨테이너)** | 어디서든 동일 실행 |

### 3.1 대안 검토

- **Node/TypeScript**: Playwright는 동등, 그러나 파싱·데이터 처리·테스트 도구에서 Python이 우세 → 탈락
- **Celery/Redis**: 사이트 수십 개 규모까지는 과설계 → APScheduler로 시작, Stage 8에서 재평가
- **PostgreSQL**: 단일 인스턴스 운영이므로 SQLite로 충분 → 필요 시 SQLAlchemy 덕분에 교체 용이

---

## 4. 아키텍처

```
                ┌──────────────────────────────────────────┐
   cafes.yaml ─▶│ Scheduler (APScheduler)                  │
                │  사이트별 주기 + 지터 + 요청 예산         │
                └───────────────┬──────────────────────────┘
                                │ tick(cafe, date_range)
                                ▼
   ┌────────────────────────────────────────────────────────┐
   │ Collector      httpx │ Playwright(폴백)                │  ← 네트워크 (부작용)
   │   재시도 / 타임아웃 / 인코딩 / robots·rate-limit 준수   │
   └───────────────┬────────────────────────────────────────┘
                   │ RawResponse[]
                   ▼
   ┌────────────────────────────────────────────────────────┐
   │ SiteAdapter.parse()   ← 순수 함수 (사이트별 구현)       │  ← 테스트 핵심
   └───────────────┬────────────────────────────────────────┘
                   │ Slot[]  (정규화된 공통 모델)
                   ▼
   ┌────────────────────────────────────────────────────────┐
   │ SnapshotStore (SQLite)  →  DiffEngine                  │
   │   이전 상태 vs 현재 상태 → CancellationEvent[]          │
   │   콜드스타트/수집실패/과거슬롯 가드                      │
   └───────────────┬────────────────────────────────────────┘
                   │ CancellationEvent[]
                   ▼
   ┌────────────────────────────────────────────────────────┐
   │ SubscriptionMatcher → Notifier (Telegram)              │
   │   중복 제거 / 재시도 / 발송 이력                         │
   └────────────────────────────────────────────────────────┘
```

**핵심 설계 결정: 수집(I/O)과 파싱(순수 함수)의 분리.**
파서가 순수 함수이므로 저장된 fixture만으로 완전한 회귀 테스트가 가능하고,
사이트 개편 시 회귀 원인을 파서 하나로 좁힐 수 있다.

---

## 5. 취소 감지 규칙 (오탐 방지)

| 상황 | 처리 |
|------|------|
| 해당 슬롯의 이전 스냅샷 없음 (콜드스타트) | 알림 **안 함**. 기준선만 저장 |
| 수집 실패 / 파싱 결과 0건 | 전체를 `UNKNOWN`으로 두고 **diff 자체를 건너뜀** (전 슬롯 오픈 오탐 방지) |
| 이미 지난 시간 슬롯 | 무시 |
| `SOLD_OUT` → `AVAILABLE` | **취소 이벤트 발생** |
| `CLOSED`/`UNKNOWN` → `AVAILABLE` | 알림 안 함 (운영시간 변경 등) |
| 동일 슬롯 반복 알림 | 쿨다운 내 중복 발송 차단 |

---

## 6. 수집 예의 (Politeness)

- `robots.txt` 확인 및 준수
- 사이트당 **최소 폴링 간격 60초**, 랜덤 지터 적용, 동시 요청 1~2로 제한
- 조회 범위 기본 **오늘 ~ +14일**
- 식별 가능한 User-Agent + 연락처
- 실패 시 지수 백오프, 연속 실패 시 해당 사이트 일시 중단(서킷 브레이커)
- 재고 상태만 조회. 예약 API 호출/폼 제출 금지

---

## 7. 디렉터리 구조 (목표)

```
Reservation/
├── COMMON_RULES.md
├── CLAUDE.md
├── docs/
│   ├── TECH_STACK.md
│   ├── STAGES.md
│   └── STAGE_01.md
├── pyproject.toml
├── config/
│   └── cafes.yaml
├── src/escape_alert/
│   ├── domain/          # 모델·규칙 (의존성 없음)
│   ├── adapters/        # 사이트별 어댑터 + 레지스트리
│   ├── collect/         # httpx / playwright 수집기
│   ├── store/           # SQLite 스냅샷·구독·발송이력
│   ├── detect/          # diff 엔진
│   ├── notify/          # 텔레그램
│   ├── bot/             # 구독 커맨드
│   └── app.py           # 스케줄러·조립
├── scripts/
│   └── capture_fixture.py
└── tests/
    ├── fixtures/<site>/
    ├── domain/ adapters/ detect/ notify/ e2e/
```
