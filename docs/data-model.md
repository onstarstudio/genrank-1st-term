# 데이터 모델 · 계산식 · API 연동

## 1. 스냅샷(원본 응답) 디스크 구조

```
data/snapshots/ko/2026-12-20/          ← 측정 주(week_start)마다 폴더 하나. data/ 는 .gitignore
├── manifest.json                      # 요약(완료 여부·깊이 분포·방법론)
├── runs.json                          # GET /runs?language=ko&weeks=26
├── categories.json                    # GET /categories?language=ko&limit=1000  (622개)
└── histories/
    ├── services-health-dental.json    # GET /categories/{key}/history?language=ko&weeks=104&top=3
    └── … 561개 (brands>0 인 분야)
```

`manifest.json` 예 (2026-12-20 수집분):

```json
{
  "schema": 1, "language": "ko", "week_start": "2026-12-20", "previous_week": "2026-12-13",
  "methodology_version": "7.2", "completed_at": "2026-12-19T16:32:51.590323+00:00",
  "category_total": 622, "categories_ranked": 561, "histories_fetched": 561, "complete": true,
  "depth_modes": {"full": 557, "basic": 4},
  "depth_histogram": {"3": 4, "8": 21, "9": 536},
  "comparable_weeks": ["2026-10-25", "…", "2026-12-20"]
}
```

> 원본 응답은 **공개 저장소에 커밋하지 않는다**(GenRank 이용약관: 지수 전체의 재배포 금지). 저장소에는 mock fixture(`fixtures/mock-ko-2026-12-20/`, 가짜 데이터)만 둔다.

## 2. 정규화 모델 (`genrank/adapter.py`)

| 모델 | 필드 |
|---|---|
| `SnapshotData` | language, week_start, previous_week, methodology_version, completed_at, generated_at, source(api/mock), categories[], runs[], category_total_all, notes[] |
| `CategoryData` | key, name, name_en, name_ja, level, parent_key, questions, regional_questions, brands, ancestors(루트→부모), is_leaf, leaders(현재 top3), weeks[{week_start, methodology_version}], entities[{id, slug, name, current_rank}], points[{week_start, entity_id, rank, score}] |

- **순위 있는 분야** = `brands > 0` 인 카테고리 → 622개 중 **561개** (그중 말단 분야 498개 — GenRank 홈의 “순위가 있는 카테고리 498개” 와 일치).
- `ancestors`, `is_leaf` 는 622개 전체 트리에서 계산.
- `/categories/{key}/history?top=3` 이 주는 것: **어느 회차든 top 3 안에 든 적 있는 엔티티**의 주별 rank·score 전체. 그래서 회차별 1·2·3위와 1·2위 격차를 그대로 복원할 수 있다.

## 3. history 깊이 자동 감지 (`genrank/depth.py`)

응답 `weeks[]` 는 회차마다 `week_start` + `methodology_version` 을 준다.

1. 최신 주에서 거꾸로 내려가며 **같은 비교 연대(era)** 가 이어지는 동안을 `comparable_weeks` 로 센다.
   - `era_of(version)`: major ≤ 7 이면 `era-4-7` (changelog 2.9.4: 4.x·5.x·6.x 는 7.x 로 이어짐), major ≥ 8 이면 `era-8` 처럼 새 연대 → 끊김.
   - `methodology_version == null` 인 회차(예: 2026-10-18 초기 부분 측정)는 비교에서 제외(`unversioned_weeks`).
   - 같은 era 지만 끊긴 자리 뒤의 회차는 `disconnected_weeks` 로 구분.
2. `depth = len(comparable_weeks)` 로 모드를 고른다.

| depth | mode | 화면 |
|---|---|---|
| ≥ 4 | `full` | 임기·방어율·접전도·최장 임기 모두 |
| 2–3 | `basic` | 직전 주 교체만(방어율 분모·임기는 그만큼) |
| 1 | `minimal` | 이번 주 1위만 |
| 0 | `none` | “순위 기록 없음” |

- `truncated` = 보관 회차가 API 상한 104주에 닿음 → 임기가 더 길 수 있음(`N주+` 표기 근거).
- 임기 띠·타임라인은 `comparable_weeks` 만 그린다.
- 2026-12-20 스냅샷 실측: **9주 536개 · 8주 21개 · 3주 4개** (`places-dining-*` 3개 분야는 2026-12-06 에 처음 생겨 3주 → basic).

## 4. 계산식 (`genrank/analyze.py`)

회차별 `WeekPoint`: `leader_id/name/slug/score`, `runner_up_name/score`, `third_name/score`, `gap_pct`, `methodology_version`.

| 지표 | 식 |
|---|---|
| 임기 `reign_weeks` | 최신 비교 회차에서 1위인 엔티티가 **연속으로** 1위인 주 수. 비교 구간 첫 회차까지 닿으면 `reign_open_start=True` → 화면에 `N주+` |
| 왕좌 교체 `changed_this_week` | `직전 회차 1위 id ≠ 이번 회차 1위 id` |
| 내려온 왕의 임기 `previous_ruler_reign` | 직전 회차까지 그 엔티티가 연속 1위였던 주 수 |
| 왕좌 방어율 `defense_rate` | `defended / transitions × 100`. 전이 = 비교 가능한 인접 회차 쌍(둘 다 1위가 있는 경우). 분야별 = 그 분야 전이, 주간 = 그 주에 비교 가능한 전체 분야 전이 합 |
| 1·2위 격차 `gap_pct` | `(1위 score − 2위 score) ÷ 1위 score × 100` (score 가 0 이하이거나 2위가 없으면 None). **같은 분야·같은 주 안에서만** 비교 |
| 최장 임기 `longest_reign` | 비교 구간 안 연속 1위 최대 길이(완료된 임기 포함) |
| 접전 목록 `close_races` | `gap_pct` 오름차순, `questions ≥ 2` & `brands ≥ 10` 인 분야만. 격차 ≤ 10% 를 ‘박빙’으로 표시 (`config.CLOSE_GAP_PCT`) |
| 교체 뉴스 정렬 | 오래 버틴 왕좌를 뺏은 순: `−previous_ruler_reign`, `gap_pct` 오름차순, 이름 |
| 명예의 전당 정렬 | `−reign_weeks`, `gap_pct` 오름차순(더 아슬아슬하게 지킨 곳 먼저), 이름 |
| 새로 오른 브랜드 | 이번 주 교체 분야의 새 1위를 브랜드명으로 묶음(분야 수·최소 격차·뺏은 최대 임기) |
| 내려온 브랜드 | 이번 주 교체 분야의 직전 1위를 브랜드명으로 묶음(최대 임기) |

**예 (치과, 2026-12-20)**: 서울대학교치과병원 6주째 1위(11-15~12-20), 1위 106.6 vs 2위 유디치과 89.0 → 격차 16.5%, 비교 가능 8번 전이 중 7번 방어(87.5% → 88%). 11-15 주에 유디치과→서울대학교치과병원으로 한 번 교체됐고 그 뒤로 계속 1위(직전 1위 유디치과 임기 3주).

**주간 다이제스트 실측 (2026-12-20, 561개 분야)**: 교체 77곳 · 방어 484곳 · 방어율 86.3% · 평균 임기 6.2주 · 교체 0곳인 주 없음. 9주 아카이브의 주간 교체 수: 11-01 148 → 11-08 84 → 11-15 99 → 11-22 72 → 11-29 61 → 12-06 70 → 12-13 83 → 12-20 77.

## 5. API 호출 계획 · 한도 (`genrank/client.py`, `scripts/fetch_snapshot.py`)

- 인증: `Authorization: Bearer $GENRANK_API_KEY` (**서버 환경변수만**, vault `GENRANK_API_KEY`; 저장소·브라우저 금지)
- `language=ko` 필수. 모든 라우트 GET.
- 대회 개발 트랙 계정 키 한도(2027-01-19까지): **30/분, 1,000/일, 10,000/월**. 일요일(KST)은 주간 측정일이라 10/분·100/일로 내려간다 → 수집은 **월요일 06:00 KST** (새 회차의 `completed` 는 대개 일요일 저녁~월요일 새벽).

| 단계 | 호출 | 횟수 |
|---|---|---|
| 1. 새 회차 확인 | `GET /runs?language=ko&weeks=26` → `status=completed` & `scope=national` & `language=ko` 최신 `week_start` | 1 |
| 2. 분야 목록 | `GET /categories?language=ko&limit=1000` (leaders·brands·questions·parent_key) | 1 |
| 3. 분야별 기록 | `GET /categories/{key}/history?language=ko&weeks=104&top=3` — brands>0 인 분야 | 561 |
| 합계 | | **563 / 주** (월요일 1,000/일 안, 30/분 페이싱 2.1초 → 약 20분) |

- 재개 가능: 받은 `histories/{key}.json` 은 건너뛴다. 429 `QUOTA_EXCEEDED` 면 그 자리에서 멈추고 다음 실행에서 이어 받는다.
- `client.py`: 호출 간격 페이싱(min_interval 2.1s) · 429/503 은 `Retry-After`(body `retry_after_seconds` 우선) 만큼 쉬고 재시도 · ETag/`If-None-Match`(304) · `X-RateLimit-*`·`X-Quota-*` 를 `last_quota` 에 기록 · 키는 로그·예외에 찍지 않는다.
- 사용하지 않는 것: `/questions/results`(질문 하나당 1건으로 일 한도 차감), `/entities/*`, `/sources`, `/regions`. (향후 확장 후보)
- **Mock 모드**: `fetch_snapshot.py --mock` / `build_site.py --mock`. `genrank/mock.py` 가 API 와 같은 모양의 응답(runs·categories·histories)을 고정 시드로 만든다 → 같은 정규화·분석·렌더 경로를 탄다.

## 6. 2차 업그레이드 데이터 — 흔들리는 왕좌 신호와 `/data/index.json` (2026-12-22)

### 6.1 흔들림 점수 (`genrank/signal.py`)

- `pressure(gap_pct, defense_rate, reign_weeks)` =
  `clamp((15−gap)/15,0,1)×45 + (1−defense/100)×30 + (1주 15 · 2주 8 · 3주+ 0)` → 100 상한.
- 등급: `hot`(교체 임박) ≥55 · `warn`(경계) 32~54 · `calm`(안정) ≤31.
- `backtest(categories)` — 모든 분야의 timeline 에서 주 t의 상태(임기·방어율·격차·교체 여부)로 등급을 매기고 주 t+1의 실제 1위 교체 여부와 대조. 2026-12-20 스냅샷: 총 4,443건 · 전체 교체율 15.6% · hot 44.5%(266/598) · warn 34.0%(248/729) · calm 5.8%(180/3116).
- `week_label("2026-12-20") == "2026-52"` — 일요일 시작 주의 다음 날 월요일 ISO 주차. GenRank.com 주간 에디션 URL `/ko-kr/w/{주차}/c/{key}` 에 쓴다(실제 페이지의 이전/다음 주 링크와 일치 확인).
- `gap_trend_svg(timeline)` — 주별 1·2위 격차(%) 선 그래프 SVG(교체 주 빨간 점·점선, 현재 빈 점).

### 6.2 `/data/index.json` (클라이언트 감시·검색·비교용)

빌드가 `dist/data/index.json` 으로 생성한다(공개 페이지와 같은 계산 결과, 561개 분야, 약 421KB · gzip 67KB).

```json
{
 "schema": 1, "source": "GenRank.com",
 "week_start": "2026-12-20", "week_label": "2026-52",
 "weeks": ["2026-10-25", "…", "2026-12-20"],
 "site_url": "https://onstarstudio.github.io/genrank-1st-term",
 "categories": [{
   "key": "places-travel-beaches", "name": "해변",
   "leader": "강릉 경포대해수욕장", "leader_slug": "강릉-경포대해수욕장", "runner": "제주 협재해수욕장",
   "reign": 1, "open_start": false, "gap": 2.4538, "defense": 87.5,
   "changed": true, "prev": "제주 협재해수욕장", "prev_reign": 8,
   "pressure": 56.4, "level": "hot", "label": "교체 임박", "rate": 44.5, "n": 598,
   "weeks": ["2026-10-25", "…", "2026-12-20"],
   "series": [53.5, "…", 2.454], "changes": [0, 0, 0, 0, 0, 0, 0, 0, 1],
   "url": "…/c/places-travel-beaches/",
   "genrank": "https://www.genrank.com/ko-kr/c/places-travel-beaches",
   "genrank_week": "https://www.genrank.com/ko-kr/w/2026-52/c/places-travel-beaches"
 }]
}
```

### 6.3 브라우저 저장·다운로드

- `localStorage["gr.watch.v1"]` — 감시 분야 키 배열(최대 40). 서버 전송 없음.
- `?watch=키,키` — 공유 감시 목록(받는 사람이 ‘내 감시에 저장’ 가능). `?compare=키,키` — 두 분야 맞대결.
- `.ics` — 클라이언트 생성. `DTSTART;TZID=Asia/Seoul:{다음 주 월요일}T090000` · `RRULE:FREQ=WEEKLY;BYDAY=MO` · `VALARM TRIGGER:-PT15M` · `DESCRIPTION` 에 감시 현황·링크.
- CSV(UTF-8 BOM) · JSON · 요약 텍스트 복사 · 주간 공유 카드 PNG(`/cards/week-{주}.png`).

---

## 3차 업그레이드 (2026-12-22) — 왕좌 뉴스·예측단 데이터

- `genrank/newsroom.py` — `build_newsroom(digest, sig_model, transitions)` → 사실 8개(id·kicker·stat·headline·dek·rows·calc).
  모두 같은 스냅샷에서 결정적으로 계산: 최장 현역 임기 · 이번 주 최대 왕좌 교체 · 첫 1위 · 가장 좁은 격차 · 최다 교체 분야 · 흔들리지 않은 왕좌 · 격차 급변 · 4,443전 백테스트.
- `genrank/signal.py` — `backtest_by_transition(categories)` → 전이 구간별(주 t → 주 t+1) 등급별 실제 교체율 `[{from, to, n, flips, rate, levels: {hot|warn|calm: {n, flips, rate}}}]` (오래된 순).
- `dist/data/index.json` 추가 필드
  - `next_week` — 측정 주 + 7일 (`2026-12-20` → `2026-12-27`). 예측단 채점 예정 주 표시.
  - `model_history` — `backtest_by_transition` 결과 전체. 클라이언트가 지난주 모델 적중률·주별 모델 성적을 표시.
  - (기존) 분야별 `weeks[]` · `changes[]` — 예측단 자동 채점의 근거: 예측 주 week 가 `weeks[k]` 이고 `weeks[k+1]` 이 스냅샷에 있으면 `changes[k+1] == 1` 여부로 교체/방어 판정.
- `localStorage` 키 `gr.pred.v1` — `{"YYYY-MM-DD": [{"key": "...", "pick": "change"|"hold"}, ...]}` (측정 주별 3곳).
- 공유 링크 `?pred=YYYY-MM-DD:key=change,key=hold,key=change` (URL 인코딩).
