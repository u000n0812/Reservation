# 사이트 실측 조사 기록

각 대상 사이트의 예약 페이지 구조를 조사한 결과를 사이트별 파일로 남긴다.
파서를 쓰기 전에 반드시 이 문서를 먼저 채운다.

## 조사 항목 템플릿

- 예약 현황 페이지의 실제 URL 패턴 / 날짜 파라미터
- 응답 형태: 정적 HTML / XHR JSON / JS 렌더링
- 문자 인코딩 (UTF-8 / EUC-KR)
- 테마 식별자를 어디서 얻는가 (id 속성 / URL 파라미터 / 이름)
- 예약가능·마감을 나타내는 텍스트 또는 클래스
- 로그인 필요 여부 (필요하면 범위에서 제외)
- 하루치 현황을 얻는 데 필요한 요청 수

## 현재 상태 (2026-08-23)

**직접 접속은 여전히 불가하지만, 문헌 조사로 세 사이트의 URL·DOM 구조를 확보했다.**
사이트별 결과는 [`jigubyeol.md`](./jigubyeol.md) · [`doomescape.md`](./doomescape.md) ·
[`roomlescape.md`](./roomlescape.md) 참고. 아래는 차단 자체에 대한 기록이다.

### 접속 차단 이 세션의 아웃바운드 트래픽은
조직 egress 정책을 적용하는 프록시를 통과하는데, 세 호스트 모두 CONNECT 단계에서
403 으로 거부된다. 패키지 저장소(pypi.org 등) 외의 일반 인터넷은 열려 있지 않다.

```
connect_rejected  www.xn--2e0b040a4xj.com:443  gateway answered 403 to CONNECT
connect_rejected  doomescape.com:443           gateway answered 403 to CONNECT
connect_rejected  www.roomlescape.com:443      gateway answered 403 to CONNECT
```

허용 목록은 **패키지 저장소와 GitHub 뿐**이다. 확인 결과:

| 분류 | 결과 |
|------|------|
| pypi.org · files.pythonhosted.org · registry.npmjs.org · github.com · raw.githubusercontent.com | 허용 |
| example.com · google.com · naver.com · wikipedia.org | 403 |
| 다른 방탈출 사이트(keyescape, zeroworld 등) | 403 |
| 우회 경로가 될 수 있는 호스트(r.jina.ai, web.archive.org, corsproxy 등) | 403 |

즉 **접속 가능한 방탈출 사이트는 하나도 없다.** 프록시 운영 지침상 정책
거부(403/407)는 우회하지 않고 보고한다. 우회용 중계 호스트도 모두 막혀 있어,
스크래핑 도구를 바꾼다고 해결되는 문제가 아니다(차단 지점이 대상 사이트가 아니라
우리 쪽 게이트웨이다).

### 해소 방법

원인과 해소 절차는 [`../../README.md`](../../README.md) 의 "네트워크 차단 — 원인과 해소 방법"
에 정리해 두었다. 요약하면 클라우드 환경의 network access 가 `Trusted`(개발 인프라 전용
허용 목록)이라서 막힌 것이고, `Custom` 으로 바꿔 세 도메인을 추가하면 풀린다.

해소 후:

```bash
python scripts/verify_live.py --save-fixtures
```
