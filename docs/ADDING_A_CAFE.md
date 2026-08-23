# 방탈출 카페 추가하기

새 카페를 붙이는 데 필요한 일은 대부분 **`config/cafes.yaml` 에 항목 하나 추가**다.
파이썬 코드를 고쳐야 하는 경우는 마지막 3번뿐이다.

---

## 0. 한 줄 요약

```bash
python scripts/add_cafe.py "https://<카페>/예약페이지?date=2026-09-01"
```

출력된 YAML 을 `config/cafes.yaml` 의 `cafes:` 아래에 붙여 넣고,

```bash
python scripts/verify_live.py --cafe <id>
```

`PASS` 가 뜨면 끝이다.

---

## 1. 먼저 알아야 할 것: 예약 현황 URL

필요한 건 **특정 날짜의 예약 현황이 보이는 페이지 URL** 하나다.
브라우저에서 그 카페 예약 페이지로 가서 날짜를 고른 뒤 주소창을 복사하면 된다.

- 반드시 `https://` 여야 한다. 이 프로젝트가 도는 환경의 허용 목록이 HTTPS 기준이라
  `http://` 로 두면 같은 호스트라도 `Host not in allowlist` 403 이 돌아온다.
- 날짜가 주소에 안 나타나면(자바스크립트로만 바뀌면) 개발자도구 Network 탭에서
  날짜를 바꿀 때 실제로 오가는 요청을 보면 된다.

---

## 2. 세 가지 경로

### 경로 A — 이미 있는 어댑터를 쓰는 사이트 (가장 흔함)

국내 방탈출 카페는 **같은 예약 솔루션을 여러 곳이 공유**한다.
`scripts/add_cafe.py` 가 기존 어댑터를 하나씩 시험해 알아서 찾아 준다.

| 어댑터 | 알아보는 사이트 |
|--------|-----------------|
| `revmake` | `?go=rev.make` 계열 PHP 솔루션 — 둠이스케이프, 포인트나인, 클레버타운, 나비잠, 황금열쇠 … |
| `earthstar` | `/reservation?branch=&theme=&date=` 계열 — 지구별방탈출, play33 … |

이 경우 옵션은 경로와 지점 목록 정도만 채우면 된다.

```yaml
  - id: pointnine
    name: 포인트나인
    region: gangnam
    base_url: "https://point-nine.com/"
    adapter_id: revmake
    enabled: true
    options:
      reservation_path: /layout/res/home.php
      branch_param: s_zizum
      date_param: rev_days
      branches: ["1", "4", "5", "6"]   # 지점 번호
```

### 경로 B — 구조가 다른 사이트 (`declarative`)

기존 어댑터가 안 맞으면 **CSS 셀렉터를 설정에 적는다.** 코드는 건드리지 않는다.

```yaml
  - id: somecafe
    name: 어떤방탈출
    region: gangnam                 # gangnam | hongdae | other
    base_url: "https://example.com/"
    adapter_id: declarative
    enabled: true
    options:
      reservation_path: /reservation
      params: ["date={date}", "branch={branch}"]
      branches: ["1", "2"]          # 지점이 하나면 [""] 로 두고 params 에서 {branch} 제거
      theme_selector: ".room"       # 테마 하나를 감싸는 요소      (필수)
      theme_name_selector: "h3"     # 그 안의 테마명
      slot_selector: ".times li"    # 회차 하나                    (필수)
      time_selector: ".hhmm"        # 회차 안의 시각
      status_selector: ".state"     # 회차 안의 상태 문구
      sold_out_class: "off"         # 마감 회차에만 붙는 클래스
      available_class: ""           # 예약가능 회차에만 붙는 클래스
      date_format: "%Y-%m-%d"       # 날짜 표기가 다르면 (예: "%Y%m%d")
      requires_js: "false"          # JS 렌더링이 필요하면 "true"
```

**옵션 설명**

| 옵션 | 필수 | 설명 |
|------|:----:|------|
| `reservation_path` | | `base_url` 뒤에 붙는 경로. 기본 `/` |
| `params` | | `키=값` 목록. `{date}` `{branch}` 가 요청마다 치환된다 |
| `branches` | | 지점(또는 테마) 파라미터 값 목록. 요청은 이 개수만큼 생긴다 |
| `theme_selector` | O | 테마 하나를 감싸는 요소 |
| `slot_selector` | O | 그 안의 회차 하나 |
| `theme_name_selector` | | 기본 `h1, h2, h3, h4` |
| `time_selector` | | 없으면 회차 전체 텍스트에서 시각을 찾는다 |
| `status_selector` | | 없으면 회차 전체 텍스트로 판정한다 |
| `sold_out_class` / `available_class` | | 문구 대신 클래스로 표시하는 사이트용 |
| `date_format` | | 기본 `%Y-%m-%d` |
| `requires_js` | | `"true"` 면 Stage 2 수집기가 브라우저로 렌더한다 |

**상태 판정 순서** — 손으로 쓴 어댑터와 같다.

1. `status_selector` 로 잡은 텍스트 라벨 (`예약가능` / `마감` / `예약불가` …)
2. `sold_out_class` / `available_class`
3. 회차 전체 텍스트
4. 그래도 모르면 `UNKNOWN` — **알림 근거가 되지 않으므로 오탐이 없다**

### 경로 C — 어느 쪽도 안 되는 사이트

JSON API 를 쓰거나 구조가 특이하면 어댑터를 새로 만든다.

1. `src/escape_alert/adapters/<이름>.py` 에 `target_requests` / `parse` 두 메서드를 구현
   (참고: `revmake.py`, `earthstar.py`)
2. `src/escape_alert/adapters/__init__.py` 에 `registry.register(...)` 한 줄 추가
3. `tests/adapters/contract.py` 의 계약 함수로 테스트 작성
4. `cafes.yaml` 에 항목 추가

---

## 3. 확인

```bash
python scripts/verify_live.py --cafe <id>              # 실사이트로 파싱 확인
python scripts/verify_live.py --cafe <id> --save-fixtures   # 원문을 fixture 로 저장
python -m pytest                                        # 회귀 확인
```

`verify_live.py` 는 지점별로 HTTP 상태·인코딩·파싱된 슬롯 수·경고를 보여 준다.
슬롯이 0개면 셀렉터가 안 맞은 것이므로 그 부분만 고치면 된다.

`pytest` 는 설정된 모든 카페에 대해 다음을 자동 검사한다
(`tests/adapters/test_required_sites.py`).

- 어댑터 이름이 실제로 등록되어 있는지
- 필수 옵션이 빠지지 않았는지
- 요청이 실제로 만들어지는지
- `base_url` 이 `https://` 인지

---

## 4. 지켜야 할 것

- **예약을 대신 하지 않는다.** 이 앱은 공개된 예약 현황을 읽어 알려 줄 뿐이다.
- **`robots.txt` 를 확인한다.** 조사 결과는 `docs/site-survey/` 에 남긴다.
- **요청 예산을 지킨다.** 소상공인 서버다. 카페 하나가 하루치를 얻는 데 몇 번 요청하는지
  `verify_live.py` 출력으로 확인하고, 지점·테마마다 요청이 늘어나는 구조라면
  한 번에 전체를 받는 방법이 있는지 먼저 찾는다.
  (지구별은 `theme` 을 비우는 것만으로 하루 16요청이 2요청이 됐다.)
- **로그인이 필요한 영역은 다루지 않는다.**

---

## 5. 제외된 카페

| 카페 | 사유 |
|------|------|
| 룸엘이스케이프 | 모든 경로(`robots.txt` 포함)에 JS 쿠키 챌린지가 걸려 있어 평문 수집 불가. 실제 브라우저 렌더링이 필요하다. 상세: [`site-survey/roomlescape.md`](./site-survey/roomlescape.md) |
