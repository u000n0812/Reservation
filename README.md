# escape-alert

강남·홍대 방탈출 카페의 **예약 취소를 감지해 텔레그램으로 알림**하는 앱.

> 진행 규칙은 [`COMMON_RULES.md`](./COMMON_RULES.md) 를 따른다.
> 로드맵은 [`docs/STAGES.md`](./docs/STAGES.md), 현재 Stage 는 [`docs/STAGE_01.md`](./docs/STAGE_01.md).

## 현재 상태

**Stage 4 — Gate PASS (실제 발송 확인 대기).** 텔레그램 알림까지 완성.

## 텔레그램 설정

```bash
export TELEGRAM_BOT_TOKEN="123456:AAA..."
export TELEGRAM_CHAT_ID="123456789"
python scripts/send_test_message.py
```

토큰이 없으면 자동으로 드라이런(실제 발송 없이 메시지 내용만 출력)으로 동작한다.
chat_id 를 모르면 봇에게 메시지를 하나 보낸 뒤
`https://api.telegram.org/bot<TOKEN>/getUpdates` 에서 확인한다.

| 카페 | 지역 | 어댑터 | 요청/일 | 실측 |
|------|------|--------|---------|------|
| 지구별방탈출 | 홍대 | `earthstar` | 2 | **PASS** 143슬롯 / 14테마 |
| 둠이스케이프 | 인천 | `revmake` | 2 | **PASS** 68슬롯 / 8테마 |

룸엘이스케이프는 JS 쿠키 챌린지 때문에 대상에서 제외했다
([사유와 복원 방법](./docs/site-survey/roomlescape.md)).

## 카페 추가

```bash
python scripts/add_cafe.py "https://<카페>/예약페이지?date=2026-09-01"
```

기존 어댑터가 맞는지 자동으로 검사하고, 안 맞으면 CSS 셀렉터를 추정해
`cafes.yaml` 에 붙여 넣을 YAML 을 만들어 준다. **대부분 코드 수정 없이 설정만으로 끝난다.**
자세한 내용: [`docs/ADDING_A_CAFE.md`](./docs/ADDING_A_CAFE.md)

| 어댑터 | 대상 |
|--------|------|
| `revmake` | `?go=rev.make` 계열 PHP 솔루션 (둠이스케이프, 포인트나인, 클레버타운, 나비잠, 황금열쇠 …) |
| `earthstar` | `/reservation?branch=&theme=&date=` 계열 (지구별방탈출, play33 …) |
| `declarative` | 그 외 — 설정에 CSS 셀렉터만 적으면 동작 |

## 실사이트 검증

```bash
python scripts/verify_live.py       # 파서만 (Stage 1)
python scripts/collect_once.py      # 수집기 전체 한 주기 (Stage 2)
```

`collect_once.py` 는 robots 확인 · 호스트 간격 · 재시도 · 서킷 브레이커 ·
날짜 스윕 · 부분 실패 판정을 모두 지난다.

```bash
python scripts/detect_smoke.py      # 콜드스타트 → 재수집 (Stage 3)
```

## 네트워크 차단 — 원인과 해소 방법

개발 세션에서 대상 사이트에 접속할 수 없다. **사이트 문제가 아니라 이 클라우드
환경의 설정 문제**이며, 설정 한 번으로 풀린다.

### 원인

이 세션의 클라우드 환경은 network access 가 **`Trusted`** 로 설정되어 있다.
`Trusted` 허용 목록에는 **개발 인프라만** 들어 있다.

| 허용 | 예시 |
|------|------|
| Anthropic 서비스 | `api.anthropic.com`, `code.claude.com`, `claude.ai` |
| 버전 관리 | `github.com`, `raw.githubusercontent.com`, `gitlab.com`, `bitbucket.org` |
| 컨테이너 레지스트리 | `ghcr.io`, `*.gcr.io`, `registry-1.docker.io` |
| 클라우드 플랫폼 | `*.googleapis.com`, `*.amazonaws.com`, `azure.com` |
| 패키지 매니저 | `pypi.org`, `registry.npmjs.org`, `crates.io`, `proxy.golang.org`, `rubygems.org`, `maven.org` |

**일반 웹사이트는 종류를 불문하고 하나도 없다.** 실측으로 확인했다.

| 대상 | 결과 |
|------|------|
| 코레일 · SRT (`letskorail.com`, `etk.srail.kr`) | 403 |
| CGV · 메가박스 · 롯데시네마 | 403 |
| 인터파크 티켓 · YES24 | 403 |
| 네이버 · 구글 · 위키피디아 | 403 |
| 방탈출 3사 (지구별 · 둠 · 룸엘) | 403 |

즉 "철도·영화관은 되는데 방탈출만 막힌다"는 구분은 이 환경에 존재하지 않는다.
카테고리 필터가 아니라 **개발용 도메인만 담긴 고정 허용 목록**이다.

`WebFetch` 도 같은 egress 프록시를 지나므로 동일하게 막힌다(`EGRESS_BLOCKED`).
`WebSearch` 만 Anthropic 서버에서 실행되어 동작하지만, 검색 요약만 돌려주므로
예약 현황 HTML 을 얻는 데는 쓸 수 없다.

### 해소 방법

[claude.ai/code](https://claude.ai/code) 에서 메시지 입력창 위의 **구름 아이콘**(환경
선택기)을 눌러 환경을 편집한다. 별도 설정 페이지나 URL 은 없다.

**Network access** 를 **`Custom`** 으로 바꾸고 **Allowed domains** 에 아래를 한 줄씩 넣는다.

```
xn--2e0b040a4xj.com
*.xn--2e0b040a4xj.com
doomescape.com
*.doomescape.com
roomlescape.com
*.roomlescape.com
```

그리고 **"Also include default list of common package managers"** 를 반드시 체크한다.
체크하지 않으면 pypi·GitHub 접근이 끊겨 빌드와 테스트가 깨진다.

`Full` 로 바꿔도 되지만(모든 도메인 허용), 필요한 곳만 여는 `Custom` 을 권한다.

### 적용 완료 (2026-08-23)

위 설정으로 세 도메인이 열렸고 지구별·둠이스케이프는 실측 검증을 마쳤다.

**주의: 허용 목록은 HTTPS 기준이다.** `http://` 로 요청하면 같은 호스트라도
`Host not in allowlist` 403 이 돌아온다. `config/cafes.yaml` 의 `base_url` 은
반드시 `https://` 로 둔다.

### 참고: 배포에는 영향 없음

이 제약은 **개발 세션에만** 해당한다. 완성된 앱은 사용자 서버에서 돌아가고,
거기에는 이런 프록시가 없다.

## 개발 환경

```bash
uv venv --python 3.11 .venv
uv pip install -e ".[dev]"
```

## 검증

```bash
.venv/bin/python -m ruff check .        # 린트
.venv/bin/python -m ruff format --check .
.venv/bin/python -m mypy                # 타입
.venv/bin/python -m pytest --cov        # 테스트 + 커버리지
```

## 설정

카페 목록과 조회 설정은 [`config/cafes.yaml`](./config/cafes.yaml) 한 곳에서 관리한다.

| 설정 | 값 |
|------|-----|
| 조회 범위 | 오늘 ~ +30일 (오늘 포함 31일) |
| 폴링 주기 | 30초 |

## 새 카페 추가

1. `python scripts/capture_fixture.py --site <id> --name <날짜> "<예약 페이지 URL>"`
2. `docs/site-survey/<id>.md` 에 구조 조사 결과를 기록
3. `src/escape_alert/adapters/<id>.py` 에 어댑터 작성
   (참조 구현: `tests/adapters/fake_site.py`)
4. `tests/adapters/contract.py` 의 계약 함수로 테스트 작성
5. `config/cafes.yaml` 에 항목 추가
