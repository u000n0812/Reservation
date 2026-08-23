# escape-alert

강남·홍대 방탈출 카페의 **예약 취소를 감지해 텔레그램으로 알림**하는 앱.

> 진행 규칙은 [`COMMON_RULES.md`](./COMMON_RULES.md) 를 따른다.
> 로드맵은 [`docs/STAGES.md`](./docs/STAGES.md), 현재 Stage 는 [`docs/STAGE_01.md`](./docs/STAGE_01.md).

## 현재 상태

**Stage 1 — Gate FAIL.** 골격·도메인 모델·어댑터 인터페이스·테스트 기반은 완성했으나,
대상 세 사이트가 네트워크 정책으로 차단되어 실제 파서를 작성하지 못했다.
자세한 내용: [`docs/site-survey/README.md`](./docs/site-survey/README.md)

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
