# UI_GUIDE.md — EscapeWatch UI 디자인 원칙

EscapeWatch의 UI는 **Minimal Desktop Dashboard**를 지향한다. 화려함보다 정보 밀도와 가독성, 신뢰감을
우선한다.

---

## 1. 색상 (Color)

- 기본 색: White, Black, Gray scale
- Accent color는 **정확히 하나만** 사용한다: `#2563EB`
- 상태(Availability 등)는 **색상만으로 구분하지 않는다.** 색상 + 텍스트 라벨(또는 아이콘)을 함께 사용하여
  색맹/저시력 사용자도 구분할 수 있도록 한다.

## 2. 금지 스타일

다음 스타일/효과는 사용하지 않는다.
- Gradient
- Glassmorphism
- Neon
- 과도한 Shadow / Background Blur
- Animated Background
- Bouncing / Pulsing / Floating Animation
- 과도한 Hover Animation
- 대형 Hero Section
- 불필요한 Illustration
- 카드(Card) 남용 — **Table 중심 UI**를 사용한다

## 3. 접근성

- 색상만으로 상태를 구분하지 않는다 (§1).
- Keyboard navigation을 지원한다 (Tab 순서, Enter/Space로 액션 수행 등).
- Visible focus (포커스 시 명확한 outline 등)를 지원한다.

---

## 4. 화면 구성

### 4.1 기본 화면 (Watch 현황 Table)

Table 형태로 아래 컬럼을 표시한다.

| 컬럼 | 설명 |
|---|---|
| Priority | P1 / P2 / P3 |
| Area | 강남 / 홍대 |
| Cafe | 카페명 |
| Program | 프로그램명 |
| Date | 감시 날짜 |
| Time | 회차 시간 |
| Availability | 정규화된 상태(AVAILABLE/SOLD_OUT/NOT_OPEN/CLOSED/UNKNOWN/ERROR), 색상+텍스트 라벨 병기 |
| Last Checked | 마지막 조회 시각 (Asia/Seoul) |
| Action | Pause/Resume, 편집, 삭제, 예약 페이지 열기 등 |

### 4.2 Filter

기본 화면에서 아래 조건으로 필터링할 수 있다.
- Location (강남/홍대)
- Multiple Dates (복수 날짜 선택)
- Cafe
- Program
- Available Only (현재 `AVAILABLE`인 항목만 표시)

### 4.3 Watch 생성 화면/모달

Watch 생성 시 아래 입력 항목을 제공한다.
- Location
- Cafe
- Program
- Multiple Dates (복수 선택)
- Multiple Sessions (복수 회차 선택)
- Party Size (Optional)
- Priority (P1/P2/P3)
- Notification Channels (Browser / Sound / Discord, 다중 선택)
- Repeat while available (ON/OFF)
- Repeat interval (Repeat ON일 때만 노출)
- (해당 시) 최초 등록 시점에 이미 AVAILABLE인 경우 알림 여부 설정 (`REQUIREMENTS.md` §4.3)

### 4.4 별도 화면/영역

- **Watch List**: 등록된 모든 Watch 목록 및 관리(Pause/Resume/삭제/편집)
- **Source Health**: Source(카페)별 상태 — 정상/오류, 마지막 성공 조회 시각, 현재 Implementation status
  (`SOURCE_CATALOG.md`와 연동)
- **Settings**: 알림음 ON/OFF·볼륨, Discord Webhook 등록, 기본 Repeat interval 등 전역 설정
- **Notification Test**: Test Sound, Test Discord Notification 실행 영역

---

## 5. 상호작용 원칙

- 알림(Browser Notification)을 클릭하면 해당 프로그램/회차 또는 예약 URL로 이동한다.
- Table의 각 행(Action 컬럼)에서 바로 예약 페이지로 이동할 수 있어야 한다.
- 모든 주요 액션(Watch 생성, Pause/Resume, 삭제, Test Sound/Discord)은 키보드만으로 수행 가능해야 한다.

---

## 6. REQUIREMENTS.md / ARCHITECTURE.md와의 정합성 메모

- 기본 화면 컬럼(§4.1)은 `REQUIREMENTS.md` §2(Watch Hierarchy), §3(Availability Status)과 1:1 대응.
- Watch 생성 항목(§4.3)은 `REQUIREMENTS.md` §5(Priority), §6(Notification), §4.4(Repeat)와 1:1 대응.
- Source Health 화면은 `ARCHITECTURE.md` §3.2의 `health_check()`와 `SOURCE_CATALOG.md`의 Implementation
  status를 반영한다.
