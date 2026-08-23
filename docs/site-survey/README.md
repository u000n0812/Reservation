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

**세 사이트 모두 조사하지 못했다.** 이 세션의 아웃바운드 트래픽은
조직 egress 정책을 적용하는 프록시를 통과하는데, 세 호스트 모두 CONNECT 단계에서
403 으로 거부된다. 패키지 저장소(pypi.org 등) 외의 일반 인터넷은 열려 있지 않다.

```
connect_rejected  www.xn--2e0b040a4xj.com:443  gateway answered 403 to CONNECT
connect_rejected  doomescape.com:443           gateway answered 403 to CONNECT
connect_rejected  www.roomlescape.com:443      gateway answered 403 to CONNECT
```

프록시 운영 지침상 정책 거부(403/407)는 우회하지 않고 보고한다.

### 해소 방법 (둘 중 하나)

1. 해당 호스트를 egress 허용 목록에 추가한 뒤 `scripts/capture_fixture.py` 실행

   ```bash
   python scripts/capture_fixture.py --site jigubyeol   --name 2026-08-23 "<예약 페이지 URL>"
   python scripts/capture_fixture.py --site doomescape  --name 2026-08-23 "<예약 페이지 URL>"
   python scripts/capture_fixture.py --site roomlescape --name 2026-08-23 "<예약 페이지 URL>"
   ```

2. 네트워크가 되는 환경에서 위 스크립트를 실행하거나, 브라우저로 예약 페이지를
   "다른 이름으로 저장"해 `tests/fixtures/<site_id>/<name>.html` 에 원문 그대로 넣는다.
   (디코딩하지 말 것 — 인코딩 판별도 검증 대상이다.)

fixture 가 들어오면 `tests/adapters/contract.py` 의 계약 함수를 그대로 재사용해
사이트별 파서를 작성한다. 참조 구현은 `tests/adapters/fake_site.py`.
