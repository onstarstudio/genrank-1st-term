# 「1위의 임기 — Who Holds #1?」

> **마케터·운영자를 위한 AI 1위 왕좌 감시기**
> AI가 매주 바꾸는 분야별 1위. “누가 1위인가”가 아니라 **“그 1위가 얼마나 오래 버텼는가”**를 기록하고, **내 분야만 골라 매주 월요일 아침에 점검**하게 해 주는 정적 웹 서비스.
> + 이번 주 숫자로 읽는 **「왕좌 뉴스」** · 맞혀 보는 **「왕좌 예측단」**

- **공개 배포**: https://onstarstudio.github.io/genrank-1st-term/
- **저장소**: https://github.com/onstarstudio/genrank-1st-term
- **데이터**: GenRank.com API v2 (`language=ko`, 561개 분야, 주간 회차) · 모든 화면에 `출처: GenRank.com`
- **공모전**: GenRank.com 개발·영상 공모전 2027 — 개발 트랙 (참가번호 0388 · 마감 2027-01-11 23:59 · 결과 2027-01-19)
- **자동 갱신**: GitHub Actions — 매주 월요일 06:00 KST(`0 21 * * 0` UTC) 스냅샷 수집 → 빌드 → `gh-pages` 배포

### 심사용 바로가기 (브라우저에서 바로 열리는 URL)

| 화면 | 주소 |
|---|---|
| 이번 주 왕좌 뉴스 (자동 계산 사실 8가지) | https://onstarstudio.github.io/genrank-1st-term/news/ |
| 왕좌 예측단 (3곳 맞히기 · 자동 채점) | https://onstarstudio.github.io/genrank-1st-term/predict/ |
| 모바일 화면 모음 (390×844 실제 캡처 11장) | https://onstarstudio.github.io/genrank-1st-term/mobile/ |
| 모바일 홈 390×844 PNG | https://onstarstudio.github.io/genrank-1st-term/screenshots/mobile-home.png |
| 모바일 내 분야 왕좌 감시 PNG | https://onstarstudio.github.io/genrank-1st-term/screenshots/mobile-watch.png |
| 모바일 왕좌 뉴스 PNG | https://onstarstudio.github.io/genrank-1st-term/screenshots/mobile-news.png |
| 모바일 왕좌 예측단 PNG | https://onstarstudio.github.io/genrank-1st-term/screenshots/mobile-predict.png |
| 다음 주 흔들리는 왕좌 판정 | https://onstarstudio.github.io/genrank-1st-term/next/ |

### 3줄 실행법 (API 키 없이 바로 재현)

```bash
pip install -r requirements.txt
python3 scripts/build_site.py --mock --site-url http://127.0.0.1:8000 --no-cards
python3 -m http.server 8000 -d dist-mock
```
→ http://127.0.0.1:8000/ 에서 홈·뉴스·예측단·감시·판정·분야 페이지가 바로 뜬다. 실제 스냅샷이 있으면 두 번째 줄을 `python3 scripts/build_site.py --snapshot-dir data/snapshots/ko/2026-12-20 --site-url http://127.0.0.1:8000` 으로 바꾼다(아래 11장).

---

## 스크린샷 (실제 브라우저 캡처)

| 데스크톱 1440×900 — 홈 | 모바일 390×844 — 홈 | 모바일 390×844 — 내 분야 왕좌 감시 |
|---|---|---|
| ![desktop home](docs/screenshots/desktop-home.png) | ![mobile home](docs/screenshots/mobile-home.png) | ![mobile watch](docs/screenshots/mobile-watch.png) |

| 모바일 390×844 — 왕좌 뉴스 | 모바일 390×844 — 왕좌 예측단 | 데스크톱 — 왕좌 뉴스 |
|---|---|---|
| ![mobile news](docs/screenshots/mobile-news.png) | ![mobile predict](docs/screenshots/mobile-predict.png) | ![desktop news](docs/screenshots/desktop-news.png) |

추가 캡처: [`desktop-watch.png`](docs/screenshots/desktop-watch.png) · [`desktop-news.png`](docs/screenshots/desktop-news.png) · [`desktop-predict.png`](docs/screenshots/desktop-predict.png) · [`desktop-next.png`](docs/screenshots/desktop-next.png) · [`desktop-category.png`](docs/screenshots/desktop-category.png) · [`mobile-category-top.png`](docs/screenshots/mobile-category-top.png) · [`mobile-category.png`](docs/screenshots/mobile-category.png) · [`mobile-category-timeline.png`](docs/screenshots/mobile-category-timeline.png) · [`mobile-duel.png`](docs/screenshots/mobile-duel.png) · [`mobile-next.png`](docs/screenshots/mobile-next.png) · [`mobile-404.png`](docs/screenshots/mobile-404.png) · [`mobile-watch-empty.png`](docs/screenshots/mobile-watch-empty.png)

전체 17장은 사이트 [`/mobile/`](https://onstarstudio.github.io/genrank-1st-term/mobile/) 갤러리와 `/screenshots/*.png` 에서 직접 열린다. 캡처는 Playwright Chromium(로컬 빌드 서버, 1440×900 / 390×844, DPR 1 / 2)으로 2026-12-22에 촬영했다.

---

## 1. 사용자와 문제 — “읽고 닫는 리포트”가 아니라 “매주 돌아오는 감시”

| | |
|---|---|
| **누가** | 마케터·콘텐츠 운영자·기자·소상공인 — “내 분야 AI 추천 1위가 이번 주에도 그대로인지”를 매주 확인해야 하는 사람 |
| **언제** | 주간 회차가 나오는 월요일 아침, 혹은 “○○가 AI 1위래”라는 말을 들은 순간 |
| **문제** | GenRank.com 은 “이번 주 1위”를 보여 주지만, **그 1위가 언제부터 1위였는지·이번 주에 바뀌었는지·내 분야가 어떤 상태인지**를 매주 다시 찾아보게 만든다. |
| **해결** | ① 홈 첫 화면 히어로 직후의 **「내 분야 왕좌 감시」** — 561개 분야를 검색해 저장(브라우저 localStorage)하면 이번 주 교체 여부·임기·격차·신호를 한눈에 보여 주고, **다음 주 월요일 오전 9시 반복 점검 알림(.ics)**을 캘린더에 넣는다. ② **「Who Holds Next?」 흔들리는 왕좌 판정기** — 실측 기록으로 다음 주에 흔들릴 왕좌를 가늠하고 두 분야의 방어력을 맞대결한다. |

감점 대상(요강 12-21 개정)과의 거리 — 단순 순위표·대시보드 / AI 서비스별 비교 / API 위 챗봇·검색창이 **아니다**. “임기”라는 새 관점(독창성), `history`·`runs`를 엮어 서비스 없이는 알 수 없는 사실(데이터의 새 쓰임), 매주 돌아올 이유(사용자와 문제·핵심 기능)에 집중했다.

## 2. 핵심 기능

### 2.1 내 분야 왕좌 감시 (워크플로우)

- **561개 분야 즉시 검색** — 분야 이름·분야 키·1위 브랜드 이름으로 검색(클라이언트, `/data/index.json` 428KB·gzip 69KB). 결과 0건이면 안내 문구와 예시를 보여 준다.
- **★ 관심 분야 저장** — `localStorage` 키 `gr.watch.v1`(최대 40곳). 서버로 보내지 않는다. 다시 열면 자동 로드.
- **내 감시 분야 현황** — 저장한 분야마다 “이번 주 교체: 이전 왕(N주) → 새 왕” 또는 “방어: N주째 · 격차 X%” + 흔들림 신호 배지 + GenRank 원문 링크(현재 순위·이번 주 에디션).
- **다음 주 점검 알림 (.ics)** — 브라우저가 바로 만드는 iCalendar 파일. 다음 주 월요일 09:00 KST 시작 · `RRULE:FREQ=WEEKLY;BYDAY=MO` 매주 반복 · `VALARM` 15분 전 알람 · 설명에 감시 분야 현황과 링크. 캘린더 앱에 가져오면 실제로 울린다. (`Asia/Seoul` VTIMEZONE 포함)
- **변경 요약 복사 / 공유 링크** — 요약 텍스트 원클릭 복사, `?watch=키,키` 링크 공유(받는 사람은 같은 현황을 보고 ‘내 감시에 저장’ 가능).
- **주간 공유 카드 저장** — `/cards/week-2026-12-20.png` (1200×630) 다운로드.
- **CSV / JSON 내보내기** — CSV는 UTF-8 BOM으로 Excel 한글 깨짐 방지.
- **분야 페이지 인라인 액션** — `★ 관심 분야 저장` 토글, `이 분야 교체 시 리마인더 저장 (.ics)`.
- **빈 상태·오류 안내** — 감시 목록이 비었을 때 3단계 가이드, 검색 0건 안내, `localStorage`/`index.json` 실패 시 오류 문구, JavaScript 꺼짐(`<noscript>`) 안내.

### 2.2 Who Holds Next? — 흔들리는 왕좌 판정기

- **흔들림 점수(0~100)** — 격차(최대 45) + 방어율(최대 30) + 새 왕(최대 15). 등급 `교체 임박`(55+) / `경계`(32~54) / `안정`(0~31).
- **실측 백테스트** — 비교 가능 9주에서 만들 수 있는 모든 주간 전이 **4,443건**을 같은 규칙으로 되짚어 등급별 실제 다음 주 교체율을 표시한다.
- **1·2위 격차 추세 SVG 미니 차트** — 분야 페이지에 서버 렌더 SVG(실측 9주 격차선, 교체 주 빨간 점·점선, 이번 주 빈 점), 맞대결에는 클라이언트 SVG.
- **두 분야 1위 방어력 맞대결** — 두 분야를 골라 임기·방어율·격차·이번 주 상태·최근 4주 교체·신호·격차 추세를 나란히 비교하고 “더 단단한 왕좌” 판정. `?compare=키,키` 공유 링크.
- **`/next/` 전체 판정 페이지** — 561개 분야를 흔들림 점수순으로 나열하고 이름 검색·등급 필터(전체/임박/경계/안정) 제공.
- 홈 첫 화면 1줄 훅과 기능 이름을 **“마케터·운영자를 위한 AI 1위 왕좌 감시기”**로 재포지셔닝.

### 2.3 주간 리포트·명예의 전당·박빙의 왕좌·561개 분야 페이지

1. **이번 주 왕좌 교체 뉴스** — 이번 회차에 1위가 바뀐 분야(2026-12-20 주: **77곳**). 오래 버틴 왕좌를 뺏은 순. 각 행에 분야 페이지 + **GenRank 분야 원문(↗ GenRank)** + **GenRank 브랜드 원문** 링크.
2. **최장 집권 #1 명예의 전당** — 현재 임기 순 561개 분야 전체 + 임기 분포 + 역대 최장 임기 TOP 20. 각 행에 GenRank 분야·브랜드·이번 주 에디션 링크.
3. **왕좌 방어율 & 박빙의 왕좌** — 1·2위 격차(`(1위−2위)/1위`)가 가장 작은 분야 60곳. 각 행에 GenRank 링크.
4. **561개 분야 개별 SEO 페이지** — 정적 생성. `<title>`·meta description·canonical·og:image·JSON-LD, 임기 띠, **흔들림 신호·격차 추세 SVG**, 이번 주 1~3위(브랜드별 GenRank 링크), 역대 1위 타임라인(측정 주마다 GenRank 주간 에디션 링크), 데이터 출처 블록(원문 3종 링크). `sitemap.xml`(579 URL) + `robots.txt`.
5. **공유 카드** — 주간·분야·명예의 전당 카드(Pillow, 1200×630 및 1080×1350). 총 563장.
6. **404.html** — 있지 않은 주소에서 홈·분야 목록·감시·판정·뉴스·예측단·GenRank 원문으로 안내.

### 2.4 「이번 주 왕좌 뉴스」 `/news/` — 스냅샷에서 자동 계산한 사실 8가지 (v3)

`genrank/newsroom.py` 가 완성 스냅샷만으로 계산한다 — 손으로 적은 수치·추정·전망 없음, 같은 스냅샷이면 같은 결과(결정적). 각 사실에는 **계산식**이 붙는다.

| # | 사실 | 2026-12-20 주 실측 |
|---|---|---|
| 1 | 최장 현역 임기 | ‘전기 및 회고록’ 1위 스티브 잡스 (월터 아이작슨 평전) **9주+**, 246곳이 기록 시작부터 계속 1위 |
| 2 | 이번 주 최대 왕좌 교체 | ‘해변’ 제주 협재해수욕장(**8주**) → 강릉 경포대해수욕장, 8주 왕좌 교체 6곳 |
| 3 | 이번 주 첫 1위 | **22곳** — 9주 안에 한 번도 1위가 없던 브랜드가 새로 정상에 |
| 4 | 가장 좁은 격차 | ‘매장 예약 및 고객관리’ 1위 공비서 원장님 vs 2위 네이버 예약 **0.01%** |
| 5 | 9주 최다 교체 분야 | ‘눈 및 시력 관리 용품’ **7번** / 8번 전이 (뉴스 및 저널리즘 7번 동률) |
| 6 | 흔들리지 않은 왕좌 | 말단 분야 498곳 중 **224곳(45%)** 이 9주 내내 1위 유지 |
| 7 | 한 주 만에 바뀐 격차 | ‘홈트레이닝 및 피트니스 기구’ 28.0% → 5.1% (**−22.9%p**) |
| 8 | 흔들림 신호 백테스트 | 과거 전이 **4,443건** — 교체 임박 **44.5%** · 경계 34.0% · 안정 **5.8%** (평균 15.6%) |

- 홈 히어로 직후에 **사실 3개**(최장 현역 임기 · 최대 교체 · 가장 좁은 격차)를 카드로 노출하고 `/news/` 전체로 연결한다.
- 각 사실의 표 행은 분야 페이지·GenRank 원문으로 링크되고, 계산식(`계산: …`)이 함께 붙는다.

### 2.5 「왕좌 예측단」 `/predict/` — 이번 주 3곳, 다음 주 왕좌를 맞히는 게임 (v3)

- **규칙** — 이번 주 **교체 임박**(흔들림 55+) 분야(현재 54곳) 중 **3곳**을 고르고, 각각 **바뀐다 / 지킨다**(다음 주 1위 교체 여부)에 표를 던진다. `localStorage` 키 `gr.pred.v1` 에 측정 주와 함께 저장(서버·계정 없음).
- **자동 채점** — 다음 주 회차가 스냅샷에 들어오면(다음 주 월요일 빌드) 예측한 주의 **다음 회차** `changes` 값과 비교해 적중/빗나감을 표시한다. 지금 스냅샷(2026-12-20)에서는 이번 주 예측이 ‘채점 대기 — 다음 주(2026-12-27) 갱신 시’로 보이고, 지난주(2026-12-13) 예측을 넣으면 `2 / 3 적중 · 적중 — 실제 교체 · 빗나감 — 실제 교체` 처럼 즉시 채점된다(Playwright로 검증).
- **공유 링크** `?pred=2026-12-20:분야키=change,분야키=hold,…` — 받는 사람은 같은 예측·채점 결과를 보고 ‘이 예측을 내 기록에 저장’ 할 수 있다. **주(周)별 공유 링크 복사** 버튼도 있다.
- **지난주 모델 적중률 공개** — 2026-12-13 → 2026-12-20 전이에서 교체 임박 64곳 중 **29곳 실제 교체(45.3%)**, 전체 561곳 중 77곳(13.7%). 과거 8개 전이 구간 각각의 ‘교체 임박 → 실제 교체’ 표를 `/predict/` 에 그대로 싣는다(`signal.backtest_by_transition` → `/data/index.json` 의 `model_history`).
- **모델 추천 3곳 채우기** — 흔들림 점수 상위 3곳에 ‘바뀐다’ 표를 놓아 주는 버튼(그대로 저장하거나 바꿔도 됨).
- 홈 `#predict` 초대 패널에 이번 주 교체 임박 수·지난주 모델 적중률·과거 전이 수를 보여 준다.

## 3. 디자인과 만듦새 — 모바일 완성도

- **신문 지면형 에디토리얼** 유지: 종이색(`#f6f0e3`)·먹색·딥레드(`#8c1c13`)·괘선·세리프 제목. 보라/파랑 그라데이션, 유리 상자, 이모지 아이콘 없음. 새 UI(뉴스 사실 카드·예측단 슬롯·모바일 갤러리)도 같은 규칙(테두리·괘선·세리프).
- **모바일 390×844**:
  - 모든 주요 페이지에서 `document.documentElement.scrollWidth == 390` 이고 **레이아웃 뷰포트도 390 유지**(가로 넘침 0). 타임라인 표는 760px 이하에서 **스택형 카드**로 바뀐다(`data-label` 사용). 예측단의 모델 성적 표는 모바일에서 폭에 맞게 줄인다.
  - **하단 고정 액션 바** — 홈 / 내 감시 / 분야 찾기 / 공유. 터치 영역 각 97.5×56px(≥44px), `safe-area-inset-bottom` 대응.
  - 버튼·칩·입력·표 링크의 터치 영역 ≥44px, 입력 글자 16px(iOS 확대 방지). 예측단 분야 선택은 네이티브 `<select>`(46px).
- **스크린샷을 사이트에 게시** — `docs/screenshots/*.png` 를 빌드가 `/screenshots/` 로 복사하고 [`/mobile/`](https://onstarstudio.github.io/genrank-1st-term/mobile/) 갤러리에 17장(모바일 11 · 데스크톱 6)을 싣는다. README 상단·제출 설명의 직접 URL 로 열린다.
- **접근성** — `aria-live` 상태 메시지, `aria-pressed` 토글, `role="img"` SVG 설명, 스킵 링크, 포커스 아울라인.
- **JavaScript** — 의존성 0의 `static/app.js` 하나. 페이지는 정적 HTML로 완성되며(검색·저장·비교·예측 채점만 JS), JS가 꺼져도 모든 리포트·뉴스·561개 분야 페이지·원문 링크를 읽을 수 있다.

## 4. GenRank.com 연결 — 데이터가 나온 곳마다 원문 링크

2026-12-22 GenRank.com 한국어판 실제 화면에서 링크 규칙을 확인했다(분야 페이지·주간 에디션 페이지 로드 확인, 브랜드 링크 href 일치 확인).

| 대상 | URL 규칙 | 예 |
|---|---|---|
| 분야 현재 순위 | `https://www.genrank.com/ko-kr/c/{분야키}` | `/ko-kr/c/places-travel-beaches` |
| 측정 주 에디션(영구 주소) | `https://www.genrank.com/ko-kr/w/{주차}/c/{분야키}` | `/ko-kr/w/2026-52/c/places-travel-beaches` |
| 브랜드(엔티티) | `https://www.genrank.com/ko-kr/e/{슬러그}` | `/ko-kr/e/강릉-경포대해수욕장` |
| 방법론 | `https://www.genrank.com/methodology` | |

- 주차 라벨 `2026-52`는 일요일 시작 주(`2026-12-20`)의 다음 날 월요일(`2026-12-21`) ISO 주차와 같다(`genrank.signal.week_label`). 2026-10-25→`2026-44` … 2026-12-20→`2026-52` 로 GenRank 에디션 페이지의 ‘이전 주/다음 주’ 링크와 일치함을 확인.
- **홈 `/`**: 교체 뉴스·오른/내려온 브랜드·명예의 전당·박빙의 왕좌·다음 주 판정의 **모든 행**에 `↗ GenRank`(분야)와 브랜드 원문 링크. 히어로에 `GenRank.com 한국어 지수 원문` + `이번 주 2026-52 에디션 원문` 링크. (홈 HTML에 GenRank 분야 링크 133개·브랜드 링크 218개)
- **분야 페이지 561장**: 1~3위 표의 브랜드 이름과 `↗ GenRank`(브랜드 페이지), 타임라인 9개 회차 각각 `↗ 2026-44 … 2026-52`(주간 에디션 영구 주소), 데이터 출처 블록에 `GenRank.com {분야} 원문`·`{주차} 에디션`·`방법론` 3종.
- **감시 목록 아이템**에도 분야 원문과 이번 주 에디션 링크. **`/categories/` 561개 격자**에도 분야별 `↗`.

## 5. 흔들리는 왕좌 신호 계산법 (재현 가능)

```
격차 점수  = clamp((15 − gap%) / 15, 0, 1) × 45      # 격차 0%면 45점, 15% 이상이면 0점
방어율 점수 = (1 − 방어율/100) × 30                  # 방어율 0%면 30점, 100%면 0점
새 왕 점수  = 1주 15점 · 2주 8점 · 3주 이상 0점
흔들림 점수 = min(100, 격차 + 방어율 + 새 왕)
등급: hot(교체 임박) ≥ 55 · warn(경계) 32~54 · calm(안정) ≤ 31
```

2026-12-20 스냅샷(비교 가능 9주) 백테스트 — 주 t의 상태로 등급을 매기고 주 t+1의 실제 교체 여부와 대조:

| 신호 등급 | 점수 | 과거 전이 표본 | 실제 다음 주 교체 | 실측 교체율 |
|---|---|---:|---:|---:|
| 교체 임박 | 55~100 | 598건 | 266건 | **44.5%** |
| 경계 | 32~54 | 729건 | 248건 | **34.0%** |
| 안정 | 0~31 | 3,116건 | 180건 | **5.8%** |
| 전체 | — | 4,443건 | 694건 | 15.6% |

이번 주 현재 분포: 교체 임박 **54곳** · 경계 **97곳** · 안정 **410곳**. 표본이 8번의 전이 구간뿐이라 확률은 오차가 크며, 마지막 1주만 보면 안정 등급에서도 교체가 있었다. **예측이 아니라 ‘어디를 먼저 볼지’ 순서를 정하는 신호**임을 페이지마다 명시한다.

## 6. 2026-12-20 주 실측 (전체 561개 분야, 방법론 v7.2)

- **왕좌 교체 77곳 / 561** · 방어 484곳 · **왕좌 방어율 86.3%** · 평균 임기 6.2주 · 비교 가능 9주(2026-10-25 ~ 2026-12-20)
- 교체 뉴스 상위: 해변 `제주 협재해수욕장(8주) → 강릉 경포대해수욕장` · 애슬레저 및 운동복 `안다르(8주) → 젝시믹스` · 컨트리 아티스트 `Johnny Cash(8주) → Dolly Parton` · 피부과 `오라클피부과(7주) → 차앤박피부과` · 클라우드 스토리지 및 파일 공유 `Google Drive(7주) → OneDrive`
- 명예의 전당 1위(동률은 격차 작은 순): `스티브 잡스 (월터 아이작슨 평전)` 9주+ · `에스원` 9주+ · `포티플로라` 9주+
- 박빙의 왕좌: `매장 예약 및 고객관리` 0.01% · `전기 및 회고록` 0.06% · `보안 및 개인정보` 0.09% · `번역 앱` 0.10%
- **history 깊이 자동 감지**: 비교 가능 9주 536곳 · 8주 21곳 · 3주 4곳(`places-dining-*`) → `full` 557 · `basic` 4
- 9주 아카이브 주간 교체 수: 11-01 148 → 11-08 84 → 11-15 99 → 11-22 72 → 11-29 61 → 12-06 70 → 12-13 83 → 12-20 77 (10-25 기준선)
- 빌드 산출: **581 HTML 페이지**(홈 + 561 분야 + 목록/소개/리포트 + 9주 아카이브 + `/next/`·`/news/`·`/predict/`·`/mobile/` + `404.html`) · 카드 563장 · `sitemap.xml` 579 URL · `/data/index.json` 428KB(gzip 69KB) · `/screenshots/` 17장

## 7. 아키텍처

```
genrank-1st-term/
├── README.md
├── docs/
│   ├── screenshots/          ← Playwright 캡처(README 임베드)
│   ├── wireframes.md         ← 화면 구조
│   └── data-model.md         ← 스냅샷 스키마·계산식·API 계획
├── genrank/
│   ├── config.py             ← 상수·URL 규칙·GENRANK_API_KEY 환경변수(키 하드코딩 없음)
│   ├── client.py             ← HTTP 클라이언트: Bearer, 페이싱 2.1초, 429/503 Retry-After, ETag, quota 헤더
│   ├── adapter.py            ← API v2 응답 → SnapshotData 정규화 · 스냅샷 입출력
│   ├── depth.py              ← history 깊이 자동 감지(full/basic/minimal/none)
│   ├── analyze.py            ← 임기·교체·방어율·격차·명예의 전당·주간 다이제스트
│   ├── signal.py             ← 흔들리는 왕좌 신호(점수·등급·백테스트·전이별 백테스트·주차 라벨·격차 추세 SVG)
│   ├── newsroom.py           ← 「이번 주 왕좌 뉴스」 자동 계산 사실 8개(결정적, 손 수치 없음)
│   ├── cards.py              ← 공유 카드 이미지(Pillow)
│   ├── site.py               ← 정적 사이트 빌더(Jinja2) — 561 분야·목록·/next/·/news/·/predict/·/mobile/·404·sitemap·index.json·스크린샷 복사
│   └── mock.py               ← Mock 데이터(API와 같은 모양, 고정 시드)
├── templates/                ← base, _report_body, _watch_panel, _next_tool, _news_teaser, _predict_teaser, category, next, news, predict, mobile, 404, about, …
├── static/
│   ├── style.css             ← 편집 디자인 CSS + 모바일 스택형 표·하단 바·뉴스/예측단/갤러리
│   └── app.js                ← 감시(localStorage·검색·.ics·CSV/JSON·공유) · 맞대결 · 예측단(저장·?pred=·자동 채점) · 필터 · 타임아웃/재시도/fallback (의존성 0)
├── scripts/
│   ├── fetch_snapshot.py     ← 주간 스냅샷 수집(재개 가능, --mock, --limit, --spacing)
│   ├── build_site.py         ← 스냅샷 → dist/ (--mock → dist-mock/, --snapshot-dir, --site-url, --out)
│   └── make_card.py          ← 카드 한 장 CLI
├── tests/                    ← test_depth · test_analyze · test_signal · test_site · test_newsroom (58 tests)
├── fixtures/mock-ko-2026-12-20/ ← mock 스냅샷(가짜 데이터)
└── (data/, dist/, dist-preview/ — .gitignore; 실제 스냅샷·빌드 산출물은 커밋하지 않는다)
```

**데이터 흐름**

1. `fetch_snapshot.py` → `/runs` 로 최신 completed 주 확정 → `/categories` 로 561개 추림 → 561 × `/categories/{key}/history` 수집 → `data/snapshots/ko/{주}/` JSON 캐시 + `manifest.json`(`complete: true`).
2. `build_site.py` → `adapter.load_snapshot` → `analyze.build_weekly_digest`(9주 아카이브 포함) → `signal.backtest` · `signal.backtest_by_transition` → `newsroom.build_newsroom` → Jinja2 정적 HTML + `data/index.json`(분야 요약 + `model_history` + `next_week`) + `sitemap.xml` + `404.html` + 카드 PNG + `/screenshots/` 복사.
3. 브라우저 → 정적 HTML로 즉시 렌더(SEO·no-JS 안전). `app.js` 는 `/data/index.json` 하나만 읽어 검색·감시·비교·예측 저장/채점을 수행하고, 상태는 `localStorage`·URL 쿼리(`?watch=`·`?compare=`·`?pred=`)·다운로드 파일에만 둔다.

## 8. 사용한 GenRank API v2 엔드포인트

| 메서드·경로 | 파라미터 | 용도 | 호출·캐시 주기 |
|---|---|---|---|
| `GET /api/v2/runs` | `language=ko`, `weeks=26` | 주간 측정 회차·`status=completed`·측정 완료 시각·방법론 버전 확인 | 스냅샷 수집 시작 때 1회 · 주 1회(월 06:00 KST) |
| `GET /api/v2/categories` | `language=ko`, `limit=1000` | 카테고리 트리 622개 → 순위 있는 분야 561개 추림, 질문·브랜드 수, 상위 3 | 스냅샷 수집 때 1회 · 주 1회 |
| `GET /api/v2/categories/{key}/history` | `language=ko`, `weeks=104`, `top=3` | 분야별 회차 타임라인(1~3위 점수·엔티티·방법론 버전) — 임기·교체·방어율·격차·신호의 원천 | 561개 분야 × 주 1회 · `data/snapshots/ko/{주}/histories/{key}.json` 에 캐시(중단 시 이어 받기) |
| (참고, 직접 쓰지 않음) `GET /api/v2/categories/{key}`, `GET /api/v2/categories/{key}/rankings` | `language=ko` | 같은 정보를 history `top=3` 으로 받으므로 호출을 아낀다 | — |

- 인증 `Authorization: Bearer $GENRANK_API_KEY` — 키는 서버 환경변수에만. 코드·템플릿·HTML·저장소·브라우저에 없다(빌드 결과 `grk_` 0건 테스트).
- 한도: 개발 트랙 키 30/분 · 1,000/일 · 10,000/월(일요일 KST 10/분 · 100/일 → 수집은 월요일 06:00 KST). 전수 수집 561호출·약 20분.
- 공식 문서: https://www.genrank.com/api/v2/docs.md

## 9. 안정성 — 오류·한도 초과·빈 결과 방어 설계

**수집(서버)**

- **페이싱**: 호출 간 최소 2.1초(30/분). `429`/`503` 은 `Retry-After` 만큼 대기 후 최대 4회 재시도.
- **ETag/304**: 변한 게 없으면 본문 없이 304 — 재실행 시 호출을 아낀다.
- **재개 가능**: 분야별 history를 파일로 캐시. 중간에 끊겨도 다시 실행하면 남은 분야만 받는다. `manifest.json`의 `complete`/`histories_fetched` 로 진행률 확인.
- **스냅샷 완성도 게이트**(`.github/workflows/deploy.yml`): `complete=true` 가 아니면 빌드·배포를 건너뛰고 기존 배포를 유지(미완성 데이터로 사이트가 덮이지 않음).
- **깊이 자동 감지**: 분야마다 비교 가능 회차가 4주 미만이면 `basic`(직전 주 교체만), 1주면 `minimal`, 0주면 `none`. 버전이 없는 회차·major가 바뀐 회차는 비교에서 제외하고 사유를 페이지에 적는다.
- **빌드 타임 정적 생성**: 브라우저는 API를 직접 부르지 않는다(CORS·키 노출 없음). API가 죽어도 사이트는 계속 동작한다.
- **Mock 모드**: `--mock` 으로 키 없이 48개 분야 빌드·테스트 가능.

**사이트(클라이언트)**

- **빈 감시 목록**: 3단계 가이드(검색 → ★ 저장 → .ics) + 빠른 추가 칩.
- **검색 결과 0건**: “‘검색어’에 맞는 분야가 없습니다. 예: 해변, 피부과, 번역 앱…” 안내.
- **`/data/index.json` 로드 실패·느린 응답**: `role="alert"` 로 “분야 목록을 불러오지 못했습니다…” 안내 + **다시 시도** 버튼. 8초 넘게 응답이 없으면 요청을 중단(AbortController)하고 **“응답이 늦어지고 있어요”** 안내 + **다시 시도** 버튼을 보여 준다. 실패 동안에는 패널이 **정적 fallback**(분야 전체 561곳·왕좌 뉴스·주요 분야 페이지 링크 — JavaScript 없이 열림)을 그대로 보여 주고, 다시 시도가 성공하면 오류·fallback이 사라지며 검색·감시·예측단이 바로 동작한다(Playwright로 HTTP 500과 8초 타임아웃 2경로 모두 검증).
- **두 페이지의 같은 안내**: 예측단 `/predict/` 에서도 같은 오류/재시도 문구를 `#pred-error` 에 표시한다.
- **잘못된 예측 입력**: 분야 3곳 미선택·중복·선택 해제, 공유 링크의 알 수 없는 분야·형식 오류를 각각 안내한다(채점 불가 항목은 “채점 불가 — 기록 없음”).
- **localStorage 불가(시크릿 모드 등)**: 저장 실패를 잡아 안내. 읽기 실패 시 빈 목록으로 안전하게 시작.
- **입력 오류(맞대결)**: 못 찾음·같은 분야·여러 후보(후보 칩 제시) 안내.
- **공유 링크의 알 수 없는 키**: 무시하고 유효한 키만 표시.
- **JS 꺼짐**: `<noscript>` 안내 + 모든 리포트·561개 페이지·GenRank 링크는 그대로 읽힘.
- **404**: `404.html` — 홈·분야 전체·감시·판정·GenRank 원문 링크.
- **빈 결과의 정직한 표기**: 교체 0곳인 주에는 “왕좌가 바뀐 분야가 없다”, 추이를 그릴 회차가 부족하면 “격차 추세를 그릴 만큼 회차가 쌓이지 않았습니다”.

## 10. 테스트·검증 결과 (2026-12-22)

```
$ python3 -m unittest discover -s tests
Ran 58 tests in 0.221s
OK
```

- `test_depth.py` · `test_analyze.py` — 깊이 감지·임기·교체·방어율·격차·명예의 전당 (23)
- `test_signal.py` — 주차 라벨(2026-52/51/44/45), 점수 방향·경계·범위, 백테스트 합계·비율, 신호 매핑, SVG 생성 (10)
- `test_newsroom.py` — 사실 8개 id·형태·결정성, 전이별 백테스트 합계=전체, 최장·교체·최소 격차·최다 교체·9주 유지·첫 1위 사실이 스냅샷 계산과 일치 (9)
- `test_site.py` — mock 사이트 빌드: 뉴스 페이지 사실 8·계산 8, 홈 뉴스 3카드·예측단 초대, 예측단 슬롯 3×54·모델 표 8행, `index.json` `model_history`·`next_week`, `/mobile/` 갤러리·`/screenshots/` 복사, 404, `/next/`, sitemap, about API 표, 비밀·템플릿 누출 0 (16)
- 실제 스냅샷 빌드: 561개 분야 · **581 HTML** · 카드 563 · sitemap 579 URL · 스크린샷 17장

**Playwright 브라우저 검증 92/92 통과** (Chromium, 로컬 빌드 서버, 데스크톱 1440×900 + 모바일 390×844)

| 항목 | 결과 |
|---|---|
| 가로 넘침 | 홈·뉴스·예측단·분야·`/next/`·404·`/mobile/` 모두 `scrollWidth == innerWidth` 이고 모바일 레이아웃 뷰포트 390 유지 (데스크톱·모바일) |
| 모바일 하단 바 | 홈/내 감시/분야 찾기/공유 각 97.5×56px (≥44px) |
| 감시 검색·저장 | ‘해변’ 검색 → 저장, 빠른 추가 ‘피부과’ → 2곳, 새로고침 후 유지 |
| `.ics` 다운로드 | `BEGIN:VCALENDAR` · `RRULE:FREQ=WEEKLY;BYDAY=MO` · `DTSTART;TZID=Asia/Seoul:20261228T090000` · `TRIGGER:-PT15M` · 감시 분야 설명 포함 |
| CSV / JSON | UTF-8 BOM + 헤더, JSON 2곳·`week_start=2026-12-20` |
| 요약 복사 / 공유 링크 | 클립보드에 요약 텍스트, `?watch=` 링크 메시지 |
| `?watch=` 공유 | 새 브라우저에서 공유 목록 표시 → ‘내 감시에 저장’ 동작 |
| 맞대결 | 카드 2장·판정·SVG 2개·`?compare=` URL 갱신·`?compare=` 링크 재현 |
| 뉴스 `/news/` | 사실 8개·계산 8개, 44.5%·4,443 표시, 넘침 0 |
| 예측단 `/predict/` | 슬롯 3곳 선택·‘바뀐다/지킨다’ → `gr.pred.v1` 저장 → 새로고침 유지 → `?pred=` 공유 링크 → 공유받은 예측 저장 → 지난주(2026-12-13) 예측 자동 채점 **2 / 3 적중**·모델 64곳 중 29곳(45.3%) 표시 |
| 실패·타임아웃 | HTTP 500 → “분야 목록을 불러오지 못했습니다” + 정적 fallback + 다시 시도 → 검색 복구 / 8초 지연 → **8.6초에 “응답이 늦어지고 있어요”** + 다시 시도 → 검색 복구 |
| 스크린샷 URL | `/screenshots/*.png` 17장 모두 로컬 서버에서 200 |
| 분야 페이지 | GenRank 분야/에디션/브랜드 링크, 9개 회차 에디션 링크, 격차 SVG, 감시 토글 동작 |
| `/next/` | 561개 목록, 이름 검색(‘해변’ → 2개 분야/561곳), 등급 필터(임박 54곳/561곳) |
| 404 | 렌더링·모바일 넘침 없음 |

## 11. 실행법

```bash
# 0) 의존성: requests, Jinja2, Pillow
pip install -r requirements.txt

# 1) API 없이 전체 빌드 (Mock) → 정적 서빙
python3 scripts/build_site.py --mock --site-url http://127.0.0.1:8000 --no-cards
python3 -m http.server 8000 -d dist-mock

# 2) 실제 스냅샷 수집 (키는 서버 환경변수에만)
export GENRANK_API_KEY=...          # vault: GENRANK_API_KEY
python3 scripts/fetch_snapshot.py   # 이번 주 전체(561회). 중단되면 다시 실행해 이어 받기

# 3) 실제 빌드 (스냅샷 지정 또는 최신 자동 선택)
export SITE_URL=https://onstarstudio.github.io/genrank-1st-term
python3 scripts/build_site.py --snapshot-dir data/snapshots/ko/2026-12-20   # → dist/ (581 HTML · 카드 563장 · 약 20초)
#   또는: python3 scripts/build_site.py

# 4) 테스트
python3 -m unittest discover -s tests
```

- **API 키**: 코드·템플릿·저장소 어디에도 없다. `GENRANK_API_KEY` 환경변수만 읽는다. 브라우저는 API를 직접 부르지 않는다.
- `data/`(실제 스냅샷)·`dist/`(빌드 산출물)는 `.gitignore` — 공개 저장소에는 코드·mock fixture·`docs/screenshots/`만.

## 12. 공모전 심사 기준 대응

| 항목(10점) | 대응 |
|---|---|
| 독창성 | “순위표·대시보드”에서 벗어나 **참여 장치 「왕좌 예측단」** — 이번 주 교체 임박 3곳을 골라 ‘바뀐다/지킨다’를 맞히고 다음 주에 자동 채점·공유(`?pred=`). 여기에 “임기”라는 새 지표(「이번 주 왕좌 뉴스」 사실 8개)와 실측 전이 4,443건 백테스트(교체 임박 44.5% vs 안정 5.8%)·격차 추세 SVG·두 분야 맞대결이 붙는다 |
| 데이터의 새 쓰임 | `/categories/{key}/history`·`/runs` 를 엮어 임기·교체·방어율·격차·신호·백테스트를 계산하고, **완성 스냅샷에서 자동 계산한 「이번 주 왕좌 뉴스」 `/news/`(8가지 사실 + 계산식)** 와 전이별 모델 성적(지난주 45.3%)을 발행. 서비스 없이는 알 수 없는 수치 |
| 사용자와 문제 | 히어로 직후 **내 분야 왕좌 감시**: 561개 검색 → localStorage 저장 → 재방문 자동 로드 → 내 분야 이번 주 교체 여부 한눈에. “마케터·운영자를 위한 AI 1위 왕좌 감시기” |
| 핵심 기능 | 감시 목록·.ics 주간 알림·요약 복사·공유 링크·CSV/JSON·공유 카드·맞대결·전체 판정·뉴스·예측단·교체 뉴스·명예의 전당·박빙·561 페이지 |
| 디자인과 만듦새 | 신문 지면형 에디토리얼 유지, 모바일 스택형 표(넘침 0·뷰포트 390 유지)·하단 고정 바(56px)·터치 ≥44px. **스크린샷을 사이트 `/screenshots/*.png` 와 `/mobile/` 갤러리·README 에 게시하고 제출 설명에 직접 URL 로 열음** |
| 검색 노출 | 정적 HTML 581장, 561개 분야별 title·description·og·JSON-LD, sitemap 579 URL, 9주 아카이브, `/next/`·`/news/`·`/predict/`·`/mobile/` |
| GenRank.com 연결 | 홈 모든 행 `↗ GenRank`(분야)·브랜드 링크(133+218개), 분야 페이지 1~3위·타임라인 9회차 에디션·출처 3종, 뉴스 표·감시 아이템·분야 격자 |
| 안정성 | 429/503 Retry-After·ETag·재개·완성도 게이트·깊이 감지·빈 결과/오류/404/`noscript`. **8초 타임아웃 “응답이 늦어지고 있어요” + 다시 시도 버튼 + 정적 fallback** (Playwright 로 HTTP 500·타임아웃 모두 검증). README 3줄 실행법·API 표·방어 설계, 테스트 58 + Playwright 92 |
| 확산 — GitHub | 코드 전체 + README(스크린샷·직접 URL·3줄 실행법·API 표·아키텍처) + `docs/` + mock fixture, 한 명령 재현, 실제 데이터 미커밋 |
| 확산 — 알린 글·영상 | 주간 공유 카드(1200×630 / 1080×1350) + 원클릭 변경 요약 복사, 시연 영상 https://youtu.be/bt1fsdIO4e8 |

## 13. 규칙 체크

- 직접 만든 작품만 · AI 추천 순위를 품질·판매 순위처럼 말하지 않는다(‘AI가 많이 추천한 순위’로만 표기) · GenRank.com 의 보증·제휴를 암시하지 않는다(footer 명시).
- `출처: GenRank.com` — 상단 dateline·footer·카드·OG 설명. 모든 데이터 행에 GenRank.com 원문 링크.
- 데이터 재배포 금지 준수: 지수를 그대로 옮긴 순위 DB·데이터 상품이 아니라 **임기 계산·신호·해설** 중심. 실제 스냅샷은 공개 저장소에 넣지 않는다.
- API 키: 서버 환경변수만. 페이지·저장소·브라우저에 넣지 않는다.
- 감시 목록은 사용자의 브라우저에만 저장되며 어디에도 전송하지 않는다. 계정·추적 없음.
