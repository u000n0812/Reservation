# 테스트 fixture 출처

| 폴더 | 출처 | 실사이트 캡처 여부 |
|------|------|-------------------|
| `fake_grid/` | 계약 스위트 검증용 테스트 더블. 실제 사이트가 아니다. | 해당 없음 |
| `revmake/` | `?go=rev.make` 레거시 솔루션 DOM **재구성** | **아니오** |
| `earthstar/` | 지구별 `/reservation` DOM **재구성** | **아니오** |

## 중요 — 재구성 fixture의 한계

`revmake/`, `earthstar/` 의 HTML은 대상 사이트에서 직접 받은 원문이 **아니다.**
이 세션은 대상 호스트에 접근할 수 없어(egress 정책 403), 공개된 제3자 크롤러
구현에서 확인한 셀렉터·URL 구조를 근거로 **재구성**한 것이다.

따라서 이 fixture 로 통과한 테스트는 "파서가 **문서화된 구조**와 일치한다"만 증명하며,
"파서가 **실제 사이트**에서 동작한다"는 증명하지 못한다.

### 근거 자료

| 대상 | 근거 | 확인 내용 |
|------|------|-----------|
| `revmake` DOM | `xlxhollywood/scrd-crawling` `PointNineCrawling.java` | `.theme_box`, `.h3_theme`, `.reserve_Time li a:not(.end) .time` |
| `revmake` DOM (교차검증) | `boostcampwm2023/web03-LockFestival` `goldenkey.crawler.ts` | `a.end` = 마감, `span.time` = 시각, `h3` 기준 구획 |
| `revmake` URL | `f-lab-edu/escape` `escape-data.json` | `home.php?rev_days=YYYY-MM-DD&s_zizum=N&go=rev.make` |
| `earthstar` DOM | `boostcampwm2023/web03-LockFestival` `earthstar.crawler.ts` | `div.res-times-btn > button` > `label`/`span`, 라벨 `예약가능` |
| `earthstar` URL | 위 크롤러 + `escape-data.json` | `/reservation?branch=&theme=&date=YYYY-MM-DD` |
| 룸엘 URL | `akns27/roomescape-insight` `theme-data.jsx` | `roomlescape.com/home.php?go=rev.make&themeSeq=5` |

### 실사이트 fixture 로 교체하는 법

```bash
python scripts/capture_fixture.py --site revmake --name doomescape-live \
  "https://doomescape.com/layout/res/home.php?go=rev.make&s_zizum=1&rev_days=<날짜>"
```

교체 후 테스트가 깨지면 **그 차이가 곧 실측 결과**다. 파서를 실제 구조에 맞춰 고친다.
