# escape-alert

강남·홍대 방탈출 카페의 **예약 취소를 감지해 텔레그램으로 알림**하는 앱.

> 진행 규칙은 [`COMMON_RULES.md`](./COMMON_RULES.md) 를 따른다.
> 로드맵은 [`docs/STAGES.md`](./docs/STAGES.md), 현재 Stage 는 [`docs/STAGE_01.md`](./docs/STAGE_01.md).

## 현재 상태

**Stage 1 — Gate FAIL (실사이트 미검증).**
필수 3개 카페의 어댑터를 모두 구현했다. 다만 egress 정책으로 대상 사이트에 접속할 수 없어
fixture 가 재구성본이고, 실사이트 검증을 마치지 못했다.
자세한 내용: [`docs/site-survey/README.md`](./docs/site-survey/README.md),
[`tests/fixtures/README.md`](./tests/fixtures/README.md)

| 카페 | 지역 | 어댑터 | 예약 현황 URL |
|------|------|--------|----------------|
| 지구별방탈출 | 홍대 | `earthstar` | `/reservation?branch=&theme=&date=` |
| 둠이스케이프 | 확인 필요 | `revmake` | `/layout/res/home.php?go=rev.make&s_zizum=&rev_days=` |
| 룸엘이스케이프 | 홍대 | `revmake` | `/home.php?go=rev.make&themeSeq=` |

`revmake` 어댑터는 같은 예약 솔루션을 쓰는 포인트나인·클레버타운·나비잠·황금열쇠에도
설정만 추가하면 그대로 쓸 수 있다.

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

### 해소 후 할 일

```bash
python scripts/verify_live.py --save-fixtures
```

전 카페에 대해 실제 응답으로 파서를 돌리고, 원문을 fixture 로 저장한다.
`PASS` 가 뜨면 Stage 1 Gate 의 마지막 조건이 충족된다.
`FAIL` 이면 출력된 차이가 곧 실제 구조와의 차이이므로 그 부분만 고치면 된다.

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
