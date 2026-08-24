"""취소 감지 엔진.

**오탐 0 이 최우선이다.** 알림을 하나 놓치는 것보다 헛알림 하나가 훨씬 나쁘다 —
신뢰를 잃으면 사용자가 알림을 꺼 버리고, 그러면 전부를 놓친다.

그래서 이 모듈은 "된다"를 판정하는 조건이 아니라 **"안 된다"를 판정하는 가드**의
모음으로 읽어야 한다. 각 가드는 실제로 일어났던(또는 일어날 수 있는) 오탐 시나리오
하나씩에 대응한다. 함수 안 주석에 그 시나리오를 적어 둔다.
"""

from __future__ import annotations

from collections.abc import Mapping
from dataclasses import dataclass, field
from datetime import datetime, timedelta

from escape_alert.domain.models import CancellationEvent, FetchResult, Slot, SlotKey, SlotStatus


@dataclass
class DiffEngine:
    """직전 스냅샷과 새 수집 결과를 비교해 취소 이벤트만 뽑는다.

    ``cooldown`` 은 같은 슬롯이 짧은 시간 안에 반복 감지되는 것을 억제한다.
    (예: 취소 → 알림 → 몇 분 뒤 재예약 → 다시 취소 를 매 주기 재알림하지 않는다.)
    상태는 프로세스 안에 유지된다 — 재시작하면 쿨다운도 초기화된다.
    """

    cooldown: timedelta = timedelta(minutes=10)
    _last_detected: dict[SlotKey, datetime] = field(default_factory=dict, init=False)

    def diff(
        self,
        previous: Mapping[SlotKey, Slot],
        result: FetchResult,
        *,
        now: datetime | None = None,
    ) -> list[CancellationEvent]:
        # 가드 1: 수집이 실패한 결과로는 비교하지 않는다.
        # Stage 2 가 이미 막지만, 감지 단계에서도 다시 막는다 — 여기가 오탐의
        # 최종 방어선이라 "이미 막혔을 것" 이라는 가정에 기대지 않는다.
        if not result.ok:
            return []

        moment = now or result.fetched_at
        current = {slot.key: slot for slot in result.slots}
        events: list[CancellationEvent] = []

        for key, current_slot in current.items():
            prior = previous.get(key)

            # 가드 2 (콜드스타트): 이전 관측이 없다. 지금 상태를 기준선으로만 삼는다.
            # 어제 처음 본 서비스가 "SOLD_OUT 에서 시작해 AVAILABLE 이 되었다"고
            # 말할 근거가 없다 — 그냥 우리가 못 본 것뿐이다.
            if prior is None:
                continue

            # 가드 3: 이미 지난 시간 슬롯은 취소든 뭐든 의미가 없다.
            if key.starts_at() <= moment:
                continue

            # 가드 4: SOLD_OUT -> AVAILABLE 만 취소다. UNKNOWN 이 한쪽이라도
            # 관여하면(둘 다 판정 불가한 라벨이었을 수 있다) 알리지 않는다.
            if prior.status is not SlotStatus.SOLD_OUT:
                continue
            if current_slot.status is not SlotStatus.AVAILABLE:
                # CLOSED -> AVAILABLE 도 여기서 걸러진다: 그건 "취소"가 아니라
                # 운영시간이 바뀐 것이다.
                continue

            # 가드 5: 쿨다운 내에 같은 슬롯을 또 취소로 잡지 않는다.
            last = self._last_detected.get(key)
            if last is not None and moment - last < self.cooldown:
                continue

            self._last_detected[key] = moment
            events.append(
                CancellationEvent(
                    cafe_id=result.cafe_id,
                    slot_key=key,
                    detected_at=moment,
                    previous_status=SlotStatus.SOLD_OUT,
                    booking_url=current_slot.booking_url,
                )
            )

        # 가드 6: 슬롯이 새 결과에서 통째로 사라졌다면(테마/시간 삭제, 또는
        # 우리가 그 시간대를 더 이상 조회하지 않게 됨) 그건 취소가 아니라 소멸이다.
        # `current` 에 없는 키는 위 루프에서 아예 보지 않으므로 별도 처리가 필요 없다 —
        # 이 사실을 테스트로 못박아 둔다(T10).

        return events
