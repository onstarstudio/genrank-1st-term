# 「1위의 임기 (Who Holds #1?)」 — MVP 설계서

> **한 줄**: AI 6곳이 매주 바꾸는 1위. “누가 1위인가”가 아니라 **“그 1위가 얼마나 오래 버텼는가”**를 기록하는 주간 리포트.
> **데이터**: GenRank.com API v2 (`language=ko`, 561개 분야, 주간 회차) · **출처 표기**: 모든 화면에 `출처: GenRank.com`
> **공모전**: GenRank.com 개발·영상 공모전 2027 — 개발 트랙 (마감 2027-01-11 23:59, 결과 2027-01-19)
> **공개 배포**: https://onstarstudio.github.io/genrank-1st-term/ · **저장소**: https://github.com/onstarstudio/genrank-1st-term
> **자동 갱신**: GitHub Actions — 매주 월요일 06:00 KST(`0 21 * * 0` UTC)에 스냅샷 수집 → 빌드 → GitHub Pages 배포

---

## 1. 왜 「1위의 임기」인가

| | |
|---|---|
| **쓰는 사람·순간** | “○○가 AI 1위래”라는 말을 들은 사람이 *“그 1위, 언제 바뀌었는데?”* 를 확인할 때. 마케터·기자·소상공인이 *“우리 분야 1위는 몇 주째?”* 를 볼 때. |
| **문제** | GenRank.com 은 “이번 주 1위”를 보여 준다. 하지만 **그 1위가 언제부터 1위였는지, 한 주 만에 갈아치워진 자리인지 9주째 굳건한 자리인지**는 한눈에 안 보인다. |
| **해결** | 회차별 기록(`history`)과 주간 실행 상태(`runs`)를 엮어 **임기(연속 집권 주 수) · 왕좌 교체 · 왕좌 방어율 · 박빙 격차**를 계산하고, 561개 분야마다 개별 페이지로 보여 준다. |

**감점 대상(요강 12-21 개정)과의 거리** — 단순 순위표·대시보드 / AI 서비스별 비교 / API 위 챗봇·검색창 이 **아니다**. “임기”라는 새 관점(독창성)과 history·runs 로만 알 수 있는 사실(데이터의 새 쓰임)에 집중했다.

## 2. 핵심 기능 (4)

1. **이번 주 왕좌 교체 뉴스** — 이번 회차에 1위가 바뀐 분야(2026-12-20 주: **77곳**). 오래 버틴 왕좌를 뺏은 순으로 “이전 1위(N주 임기) → 새 1위”, 새 왕의 격차·방어율. 새로 오른 브랜드 / 내려온 브랜드 묶음.
2. **최장 집권 #1 명예의 전당** — “몇 주째 버티는 중인가?” 현재 임기 순 561개 분야 전체 + 임기 분포 + 역대 최장 임기 TOP 20. `+` 는 측정 기록 첫 주부터 계속 1위.
3. **왕좌 방어율 & 박빙의 왕좌 카드** — 분야별·주간 방어율(`방어한 전이 / 비교 가능한 전이`), 1·2위 격차(`(1위−2위)/1위`)가 가장 작은 분야 60곳. **SNS 공유용 카드 이미지**(주간·분야·명예의 전당, 1200×630 OG / 1080×1350 세로)를 Pillow 로 생성.
4. **561개 분야 개별 SEO 페이지** — 정적 생성. 분야마다 `<title>`·meta description·canonical·og:image·JSON-LD, 임기 띠·타임라인·방어율·접전도·GenRank 원문 링크. `sitemap.xml`(575 URL) + `robots.txt`.

## 3. 화면

| 경로 | 내용 |
|---|---|
| `/` | 주간 리포트(최신 주) — 리드 숫자, 교체 뉴스, 오른/내려온 브랜드, 명예의 전당·박빙 미리보기 |
| `/c/{key}/` | 분야 페이지 **561장** — 이번 주 1~3위, 임기 띠, 역대 1위 타임라인, 방어율, 격차, 원문 링크 |
| `/hall-of-fame/` | 명예의 전당(561줄) + 임기 분포 + 역대 최장 임기 |
| `/close-races/` | 박빙의 왕좌 — 1·2위 격차 작은 순 60곳 |
| `/categories/` | 분야 전체 목록(최상위 분야별) |
| `/report/` · `/report/{week}/` | 주간 리포트 아카이브 — 비교 가능한 9주(2026-10-25 ~ 12-20) 각각 |
| `/about/` | 방법론·계산식·깊이 감지·출처·라이선스 |
| `/cards/week-{week}.png` · `/cards/c/{key}.png` · `/cards/hof-{week}.png` | 공유 카드 이미지 |

와이어프레임(ASCII)은 [`docs/wireframes.md`](docs/wireframes.md), 데이터 모델·계산식·API 계획은 [`docs/data-model.md`](docs/data-model.md).

디자인: **신문 지면형 에디토리얼** — 종이색 바탕·먹색·딥레드, 괘선과 세리프 제목. 그라데이션·유리 상자·이모지·색 띠 카드 없음. JS 0개, 정적 HTML. 모바일 390px 가로 스크롤 없음.

## 4. 폴더 구조

```
genrank-1st-term/
├── README.md                 ← 이 문서
├── docs/
│   ├── wireframes.md         ← 화면 와이어프레임 구조
│   └── data-model.md         ← 스냅샷 스키마·계산식·깊이 감지·API 호출 계획
├── genrank/                  ← 파이썬 패키지
│   ├── config.py             ← 상수·환경변수(GENRANK_API_KEY, SITE_URL) *키 하드코딩 없음*
│   ├── client.py             ← HTTP 클라이언트: Bearer 인증, 페이싱, 429/503 Retry-After, ETag, quota 헤더
│   ├── adapter.py            ← API v2 응답 → SnapshotData 정규화 · 스냅샷 입출력 · 라우트 래퍼
│   ├── depth.py              ← history 깊이 자동 감지 (era·null 버전·104주 상한 → full/basic/minimal/none)
│   ├── analyze.py            ← 임기·교체·방어율·격차·명예의 전당·주간 다이제스트
│   ├── mock.py               ← Mock 데이터 모드 (API 와 같은 모양의 가짜 응답, 고정 시드)
│   ├── cards.py              ← 공유 카드 이미지 (Pillow)
│   └── site.py               ← 정적 사이트 빌더 (Jinja2) — 561 분야 페이지·sitemap·카드
├── scripts/
│   ├── fetch_snapshot.py     ← 주간 스냅샷 수집 (재개 가능, --mock, --limit, --spacing)
│   ├── build_site.py         ← 스냅샷 → dist/ ( --mock → dist-mock/ )
│   └── make_card.py          ← 카드 한 장 CLI (weekly | category {key} | hof, --portrait)
├── templates/                ← base.html, index.html, _report_body.html, category.html,
│                               hall_of_fame.html, close_races.html, categories.html,
│                               reports.html, report_week.html, about.html
├── static/style.css          ← 편집 디자인 CSS (그리드·괘선·표)
├── tests/                    ← test_depth.py (깊이 감지) · test_analyze.py (임기/교체/방어율/격차)
├── fixtures/mock-ko-2026-12-20/ ← mock 스냅샷(가짜 데이터만; 실제 스냅샷 아님)
└── (data/, dist/ — .gitignore; 실제 스냅샷·빌드 산출물은 저장소에 커밋하지 않는다)
```

## 5. 실행법

```bash
# 0) 의존성: requests, Jinja2, Pillow  (pip install -r requirements.txt)

# 1) API 없이 전체 빌드 (Mock 모드)
python3 scripts/build_site.py --mock --site-url http://127.0.0.1:8000
#    → dist-mock/ (48개 mock 분야 · 9주 아카이브 · 카드 50장) · 약 2초
python3 -m http.server 8000 -d dist-mock

# 2) 실제 스냅샷 수집 (키는 서버 환경변수에만; 저장소·브라우저 금지)
export GENRANK_API_KEY=...            # 또는 vault: GENRANK_API_KEY
python3 scripts/fetch_snapshot.py     # 이번 주 전체(561회). 중간에 끊겨도 다시 실행하면 이어서 받는다
python3 scripts/fetch_snapshot.py --limit 100   # 한 번에 100개씩
python3 scripts/fetch_snapshot.py --mock        # API 없이 mock 스냅샷 폴더 생성

# 3) 실제 빌드
export SITE_URL=https://<배포주소>
python3 scripts/build_site.py         # → dist/ (586쪽 · 카드 563장 · 약 17초 · 47MB)

# 4) 카드 한 장
python3 scripts/make_card.py weekly --out out/week.png
python3 scripts/make_card.py category services-health-dental --out out/dental.png --portrait
python3 scripts/make_card.py hof --out out/hof.png

# 5) 테스트
python3 -m unittest discover -s tests      # 23 tests OK
```

- **API 키**: 코드·템플릿·저장소 어디에도 없다. `GENRANK_API_KEY` 환경변수만 읽는다(`config.api_key()`). 빌드된 HTML·JS 에도 키가 들어가지 않는다(브라우저는 API 를 직접 부르지 않는다 — CORS 도 없다).
- `SITE_URL` 은 canonical·og:image·sitemap 에 쓰인다. 배포 도메인으로 한 번 정한다.
- `data/`(실제 스냅샷)와 `dist/` 는 `.gitignore` — 공개 저장소에는 코드·mock fixture 만.

## 6. 2026-12-20 주 실측 (전체 561개 분야, 방법론 v7.2)

- **왕좌 교체 77곳 / 561** · 방어 484곳 · **왕좌 방어율 86.3%** · 평균 임기 6.2주
- 교체 뉴스 상위: 해변 `제주 협재해수욕장(8주 임기) → 강릉 경포대해수욕장` (2.5%) · 애슬레저 및 운동복 `안다르(8주) → 젝시믹스` (2.6%) · 컨트리 아티스트 `Johnny Cash(8주) → Dolly Parton` (3.4%) · 피부과 `오라클피부과(7주) → 차앤박피부과` (0.55%) · 클라우드 스토리지 및 파일 공유 `Google Drive(7주) → OneDrive` (4.3%)
- 명예의 전당 1위(동률은 격차 작은 순): `스티브 잡스 (월터 아이작슨 평전)` 9주+ (전기 및 회고록, 격차 0.1%) · `에스원` 9주+ (홈시큐리티 업체) · `포티플로라` 9주+ (반려동물 건강 및 영양제)
- 박빙의 왕좌: `매장 예약 및 고객관리` 0.01% (공비서 원장님 vs 네이버 예약) · `전기 및 회고록` 0.06% · `보안 및 개인정보` 0.09% (후후 vs Bitwarden — 이번 주 교체) · `번역 앱` 0.10% (파파고 vs Google Translate)
- **history 깊이 자동 감지 실측**: 비교 가능 9주 536곳 · 8주 21곳 · 3주 4곳(`places-dining-*` — 12-06 신규) → `full` 557 · `basic` 4
- 9주 아카이브 주간 교체 수: 11-01 148 → 11-08 84 → 11-15 99 → 11-22 72 → 11-29 61 → 12-06 70 → 12-13 83 → 12-20 77 (10-25 는 기준선)

| 교차 확인 | 결과 |
|---|---|
| GenRank 홈 “순위가 있는 카테고리 498개” | 말단 분야(brands>0) 498과 일치 ✓ |
| GenRank 홈 “1위와 2위 차이가 작은 카테고리”(레벨2): 보안 및 개인정보·이커머스 및 쇼핑·소셜 및 커뮤니케이션 등 | 우리 격차 계산에서도 같은 분야가 상위(후후 vs Bitwarden 0.09%, Cafe24 vs 쿠팡 0.14%) ✓ |
| `/runs` 2026-12-20 completed_at 2026-12-19T16:32Z | KST 2026-12-20 01:32 측정 완료로 표기 ✓ |

## 7. 공모전 심사 기준 대응

| 항목(10점) | 대응 |
|---|---|
| 독창성 | “순위”가 아니라 **“임기”** — 1위가 버틴 주 수, 떨어진 왕의 임기, 방어율, 교체 뉴스. 순위표·대시보드 아님 |
| 데이터의 새 쓰임 | `/categories/{key}/history`·`/runs` 를 엮어 **서비스 없이는 알 수 없는 사실** 생성(몇 주째인가·몇 주 만에 교체인가·방어율) |
| 사용자와 문제 | “AI 1위래” → “언제 바뀌었는데?” 를 3초에 답한다. 마케터·기자·소상공인 |
| 핵심 기능 | 교체 뉴스 / 명예의 전당 / 방어율·박빙 + 공유 카드 / 561 분야 페이지 — 화면에서 바로 확인 |
| 디자인과 만듦새 | 신문 지면형 에디토리얼(괘선·세리프·딥레드), 반응형, 카드 이미지, JS 0 |
| 검색 노출 | 정적 HTML 586장, 분야 최상위 키워드별 title·description·og·JSON-LD, sitemap 575 URL, 9주 아카이브 |
| GenRank.com 연결 | 모든 페이지에 측정 주·방법론·분야 규모·**원문 링크**(`/ko-kr/c/{key}`)·`출처: GenRank.com` |
| 안정성 | 빌드 타임 정적 생성(키 서버 전용), 429/503 Retry-After·ETag·재개 가능 수집, 깊이 자동 감지(기본 9주라도 신규 분야는 basic), mock 모드로 키 없이 빌드 |
| 확산 — GitHub | 저장소: 코드 전체 + `docs/` 설계서 + mock fixture(실데이터 미포함), 한 명령으로 재현 |
| 확산 — 알린 글·영상 | 주간 카드 이미지(1200×630 / 1080×1350)로 X·스레드 공유, 시연 영상(예정) |

## 8. 다음 단계 (API 키 확보 이후)

**됨**: ① 개발 트랙 참가 등록(참가번호 0388) ② API 키 발급·vault 보관(`GENRANK_API_KEY`, 대회 한도 30/분·1,000/일·10,000/월) ③ 2026-12-20 스냅샷 561개 수집 ④ 실제 빌드·화면 확인.

1. **GitHub 공개 저장소** 만들기 → 이 폴더 커밋·푸시 (`gh auth status` 가 토큰 오류를 냈음 → GitHub 연결 상태부터 확인). `.gitignore` 로 `data/`·`dist/`·`.env` 제외 확인.
2. **배포 URL**: GitHub Pages(권장: Actions 가 매주 월요일 06:00 KST 에 `fetch_snapshot.py` → `build_site.py` → Pages 배포. `GENRANK_API_KEY` 는 repo Secret, `SITE_URL` 은 변수) 또는 Cloudflare Pages/Vercel 정적 배포. → `SITE_URL` 확정 후 `build_site.py --site-url` 재빌드.
3. **주간 자동 갱신**: GitHub Actions cron `0 21 * * 0` (UTC 일요일 21시 = KST 월요일 06시) — 일요일 한도(100/일)를 피해 월요일에 563회. 실패 시 다음 날 재개.
4. **시연 영상** (2~3분, YouTube 공개): 홈(교체 77곳) → 교체 뉴스 → 카드 이미지 → 분야 페이지(해변) → 명예의 전당 → 박빙 → 방법. 화면 녹화 + 실제 API 응답 화면.
5. **제출 양식**: ① 배포 URL ② GitHub 공개 저장소 **커밋 주소** ③ 시연 영상 URL ④ 작품 이름·설명 ⑤ (인기상) 소셜 게시물 최대 3개 — 마감 1/11 23:59, 재제출 자유. 인기상 집계 1/15 18:00 → 1/14까지 공유.
6. **v1.1 후보**: 브랜드 페이지(`/entities/{id}/overview` 로 “이 브랜드의 왕좌들”), 질문별 1위 변동(`/questions/{slug}/results`), 지역 지수(75개 지역), 카드 세로 레이아웃 다듬기, 검색.

## 9. 규칙 체크

- 직접 만든 작품만 · AI 추천 순위를 품질·판매 순위처럼 말하지 않는다(‘AI가 많이 추천한 순위’로만 표기) · GenRank.com 의 보증·제휴를 암시하지 않는다(footer 명시).
- `출처: GenRank.com` — 상단 dateline·footer·카드·OG 설명. 분야 페이지마다 GenRank 원문 링크.
- 데이터 재배포 금지 준수: 지수를 그대로 옮긴 순위 DB·데이터 상품이 아니라 **임기 계산·해설** 중심, 실제 스냅샷은 공개 저장소에 넣지 않음.
- API 키: 서버 환경변수만. 페이지·저장소·브라우저에 넣지 않음.
