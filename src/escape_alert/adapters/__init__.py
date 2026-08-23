"""사이트 어댑터.

여기서 프로세스 전역 레지스트리에 어댑터를 등록한다.
새 어댑터를 추가하면 이 파일에 등록 한 줄만 더한다.
"""

from escape_alert.adapters.earthstar import EarthStarAdapter
from escape_alert.adapters.registry import registry
from escape_alert.adapters.revmake import RevMakeAdapter

registry.register(RevMakeAdapter())
registry.register(EarthStarAdapter())

__all__ = ["EarthStarAdapter", "RevMakeAdapter", "registry"]
