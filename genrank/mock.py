"""Mock 데이터 모드 — API 키 없이도 사이트 전체를 빌드·검증할 수 있게 한다.

GenRank API v2 응답과 **같은 모양**의 가짜 응답(runs/categories/histories)을 만든다.
따라서 실제 모드와 똑같은 정규화·분석·렌더 경로를 탄다.
시나리오(고정 시드): 안정적 왕좌 / 지난주 교체 / 최근 교체 / 잦은 교체 / 접전.
"""
from __future__ import annotations

import hashlib
import random
from datetime import date, timedelta

#: mock 분야 이름(카테고리 key, 이름, 부모 key, 스토리)
_GROUPS = [
    ("food", "식품 및 음료"),
    ("tech", "소프트웨어 및 디지털 제품"),
    ("living", "홈 및 리빙"),
    ("care", "건강 및 서비스"),
]
_LEAVES = {
    "food": ["커피 전문점", "탄산음료", "간편식", "베이커리", "치킨 프랜차이즈", "제로 음료", "떡볶이", "전통주", "샐러드", "요거트", "수제 맥주", "홍차"],
    "tech": ["데이터베이스", "생산성 앱", "VPN 서비스", "비밀번호 관리자", "웹 프레임워크", "AI 챗봇", "노트 앱", "클라우드 스토리지", "코드 편집기", "화상회의", "디자인 툴", "이메일 클라이언트"],
    "living": ["이동식 에어컨", "매트리스", "핸드백", "러닝화", "커피 머신", "공기청정기", "조립 장난감", "텀블러", "소파", "식기세척기", "조명", "캠핑 의자"],
    "care": ["치과", "한의원", "영양제", "안경점", "헬스장", "반려동물 사료", "수면 클리닉", "물리치료", "피부과", "정형외과", "약국", "반려동물 미용"],
}
_BRANDS = [
    "하늘커피", "모몬", "퓨어소다", "한끼상", "밤미", "오븐뜰", "바삭치킨", "제로웨이브",
    "포스트그레스", "노트리", "쉴드VPN", "키퍼패스", "웹스택", "챗봇이", "페이지온", "드롭박스",
    "서늘에어", "잠결", "셀린드", "런너스", "커피포터", "맑은공기", "브릭스토리", "데일리컵",
    "미소치과", "결한의원", "영양타임", "안경마을", "힘찬짐", "멍멍밥", "숙면센터", "바른재활",
    "다온", "블루핀", "코지홈", "클린랩", "그린팩토리", "스페이스원", "루트랩", "미래식탁",
    "오후세시", "한줄", "포인트", "알파랩", "노바", "진심", "해살", "비타민하우스",
]
_VERSIONS_10 = [None, "4.0", "4.2", "4.2", "4.3", "4.3", "4.3", "7.0", "7.1", "7.2"]
_STORIES = ["stable", "stable", "stable", "recent_change", "change_recent", "close", "rotating", "recent_change"]


def _weeks(end_week: date, n: int) -> list[str]:
    return [(end_week - timedelta(days=7 * (n - 1 - i))).isoformat() for i in range(n)]


def _versions(n: int) -> list[str | None]:
    if n <= len(_VERSIONS_10):
        return _VERSIONS_10[-n:] if n < len(_VERSIONS_10) else list(_VERSIONS_10)
    # 길면 4.3 을 반복하고 끝 3주를 7.0/7.1/7.2 로
    head = [None] + ["4.0", "4.2", "4.2"] + ["4.3"] * (n - 8)
    return head + ["7.0", "7.1", "7.2"]


def build_raw_payloads(
    *,
    n_categories: int = 48,
    weeks: int = 10,
    seed: int = 20261222,
    end_week: str = "2026-12-20",
    language: str = "ko",
):
    rng = random.Random(seed)
    week_list = _weeks(date.fromisoformat(end_week), weeks)
    versions = _versions(weeks)

    # --- 카테고리 트리 -----------------------------------------------------
    categories_raw: list[dict] = []
    leaves: list[tuple[str, str, str]] = []   # (key, name, parent_key)
    for gk, gname in _GROUPS:
        categories_raw.append({
            "key": gk, "name_ko": gname, "name_en": gk, "name_ja": None, "level": 1,
            "geo_mode": None, "parent_key": None, "questions": 0, "regional_questions": 0,
            "brands": 0, "leaders": [], "match": None,
        })
        for name in _LEAVES[gk]:
            h = hashlib.sha1(f"{gk}/{name}".encode("utf-8")).hexdigest()[:4]
            k = f"{gk}-{h}"
            leaves.append((k, name, gk))
            categories_raw.append({
                "key": k, "name_ko": name, "name_en": None, "name_ja": None, "level": 2,
                "geo_mode": None, "parent_key": gk, "questions": 0, "regional_questions": 0,
                "brands": 0, "leaders": [], "match": None,
            })

    # 순위 있는 분야 = 앞의 n_categories 개(말단 32개 + 필요하면 부모 포함)
    chosen = leaves[:n_categories]
    # 순위 없는 분야 2개(필터 확인용)
    unranked = leaves[n_categories:n_categories + 2]

    histories: dict[str, dict] = {}
    for idx, (key, name, parent_key) in enumerate(chosen):
        story = _STORIES[idx % len(_STORIES)]
        n_ent = rng.randint(6, 30)
        ids = [f"{key}-e{j:02d}" for j in range(n_ent)]
        names = rng.sample(_BRANDS, min(n_ent, len(_BRANDS)))
        while len(names) < n_ent:
            names.append(f"{names[len(names) % n_ent]} {len(names)}")

        # 주별 1위 결정
        leader_by_week: list[int] = []
        if story == "stable":
            leader_by_week = [0] * weeks
        elif story == "recent_change":
            leader_by_week = [0] * (weeks - 1) + [1]
        elif story == "change_recent":
            k = rng.randint(2, max(2, weeks - 3))
            leader_by_week = [0] * (weeks - k) + [1] * k
        elif story == "rotating":
            cur = 0
            for _ in range(weeks):
                leader_by_week.append(cur)
                if rng.random() < 0.6:
                    cur = rng.randrange(1, min(4, n_ent))
        else:  # close
            leader_by_week = [0] * weeks

        # 점수: 1위 대비 2위 격차
        base = rng.uniform(40, 320)
        gap_target = rng.uniform(0.004, 0.06) if story == "close" else None

        points: list[dict] = []
        top_by_week: list[list[tuple[int, int, float]]] = []  # week -> [(entity_idx, rank, score)]
        for wi, ws in enumerate(week_list):
            lead = leader_by_week[wi]
            lead_score = max(5.0, base * rng.uniform(0.85, 1.12))
            if gap_target is not None:
                gap = gap_target * rng.uniform(0.8, 1.3)
            else:
                gap = rng.uniform(0.08, 0.45)
            second = 1 if lead != 1 else 2
            second = min(second, n_ent - 1)
            second_score = lead_score * (1 - gap)
            third = next(j for j in range(n_ent) if j not in (lead, second))
            third_score = second_score * rng.uniform(0.55, 0.9)
            trip = [(lead, 1, round(lead_score, 4)), (second, 2, round(second_score, 4)), (third, 3, round(third_score, 4))]
            top_by_week.append(trip)
            for ej, rk, sc in trip:
                points.append({"week_start": ws, "entity_id": ids[ej], "rank": rk, "score": sc})

        # 등장한 엔티티 집합
        seen: dict[int, int | None] = {}
        for trip in top_by_week:
            for ej, rk, _ in trip:
                if ej not in seen:
                    seen[ej] = rk if trip is top_by_week[-1] else None
        # 최신 주 순위 보정
        latest_rank = {ej: rk for ej, rk, _ in top_by_week[-1]}
        entities = [
            {"id": ids[ej], "slug": names[ej].replace(" ", "-"), "name": names[ej],
             "current_rank": latest_rank.get(ej)}
            for ej in sorted(seen, key=lambda j: (latest_rank.get(j) is None, latest_rank.get(j) or 99, j))
        ]

        histories[key] = {
            "meta": {"api_version": "v2", "language": language, "methodology_version": versions[-1],
                     "week_start": week_list[-1], "generated_at": "2026-12-22T00:00:00Z"},
            "category": {"key": key, "name_ko": name, "level": 2, "geo_mode": None},
            "weeks": [{"week_start": ws, "methodology_version": v} for ws, v in zip(week_list, versions)],
            "entities": entities,
            "points": points,
        }

        # categories 목록의 대표 정보 채우기
        for c in categories_raw:
            if c["key"] == key:
                latest = top_by_week[-1]
                c["questions"] = rng.randint(3, 18)
                c["brands"] = n_ent * rng.randint(3, 25)
                c["leaders"] = [
                    {"id": ids[ej], "slug": names[ej].replace(" ", "-"), "name": names[ej], "score": sc}
                    for ej, rk, sc in sorted(latest, key=lambda t: t[1])
                ]
        # 부모(L1)는 mock 에서는 순위를 만들지 않는다(brands=0 → 순위 있는 분야에서 제외됨)
    for k, name, gk in unranked:
        pass  # brands=0 유지 → 순위 있는 분야에서 제외됨

    categories_body = {
        "meta": {"api_version": "v2", "language": language, "methodology_version": versions[-1],
                 "generated_at": "2026-12-22T00:00:00Z"},
        "total": len(categories_raw),
        "categories": categories_raw,
    }

    runs = []
    for i, ws in enumerate(reversed(week_list)):
        runs.append({
            "id": f"mock-run-{ws}", "week_start": ws, "scope": "national", "language": language,
            "trigger_type": "scheduled", "status": "completed", "questions_total": 2900 + i,
            "questions_completed": 2900 + i, "started_at": f"{ws}T15:10:00+00:00",
            "completed_at": f"{ws}T16:30:00+00:00",
            "methodology_version": versions[week_list.index(ws)],
            "routes": {"batch": 0, "direct": 14000, "openrouter": 2900},
        })

    return {
        "week_start": week_list[-1],
        "previous_week": week_list[-2] if len(week_list) > 1 else None,
        "weeks": week_list,
        "runs": {"meta": {"api_version": "v2", "language": language}, "runs": runs},
        "categories": categories_body,
        "histories": histories,
    }
