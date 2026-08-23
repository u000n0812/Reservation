"""사이트 어댑터.

여기서 프로세스 전역 레지스트리에 어댑터를 등록한다.
새 어댑터를 추가하면 이 파일에 등록 한 줄만 더한다.

- `revmake`     : ?go=rev.make 계열 PHP 예약 솔루션 (둠이스케이프 등)
- `earthstar`   : /reservation?branch=&theme=&date= 계열 (지구별방탈출 등)
- `declarative` : 설정(CSS 셀렉터)만으로 붙이는 범용 어댑터

새 카페 추가 방법은 `docs/ADDING_A_CAFE.md` 참고.
"""

from escape_alert.adapters.declarative import DeclarativeAdapter
from escape_alert.adapters.earthstar import EarthStarAdapter
from escape_alert.adapters.registry import registry
from escape_alert.adapters.revmake import RevMakeAdapter

registry.register(RevMakeAdapter())
registry.register(EarthStarAdapter())
registry.register(DeclarativeAdapter())

__all__ = ["DeclarativeAdapter", "EarthStarAdapter", "RevMakeAdapter", "registry"]
