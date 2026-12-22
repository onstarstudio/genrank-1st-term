"""「1위의 임기」 핵심 계산 — 주간 리포트·명예의 전당·접전 분야.

용어
- 측정 주(week_start): 일요일 00:00 KST 에 시작하는 GenRank.com 주. 회차는 `YYYY-MM-DD`.
- 임기(reign): 그 분야에서 **연속으로** 1위인 주 수(비교 가능 회차만).
- 왕좌 교체(throne change): 직전 비교 회차의 1위와 이번 회차 1위가 다른 것.
- 왕좌 방어율(defense rate): 비교 가능한 '전이(주→다음 주)' 중 1위가 그대로 유지된 비율.
- 접전도(gap_pct): 이번 주 1위 점수 대비 2위 점수와의 격차 (%) = (s1 - s2) / s1 * 100.
  (score 는 같은 분야·같은 주 안에서만 비교한다 — API 문서 Conventions)
"""
from __future__ import annotations

from collections import defaultdict
from dataclasses import dataclass, field
from statistics import median

from . import config, depth
from .adapter import CategoryData, SnapshotData
from .depth import DepthInfo


# --------------------------------------------------------------------------
# 자료구조
# --------------------------------------------------------------------------
@dataclass
class WeekPoint:
    week_start: str
    methodology_version: str | None
    leader_id: str | None
    leader_name: str | None
    leader_slug: str | None
    leader_score: float | None
    runner_up_name: str | None
    runner_up_slug: str | None
    runner_up_score: float | None
    third_name: str | None
    third_score: float | None
    gap_pct: float | None            # (leader - runner_up) / leader * 100
    n_ranked: int                    # 이번 주에 점수가 있던 행 수
    third_slug: str | None = None    # 3위 엔티티 slug(GenRank 원문 링크용)


@dataclass
class CategoryDigest:
    key: str
    name: str
    level: int
    parent_key: str | None
    ancestors: tuple[str, ...]
    is_leaf: bool
    questions: int
    brands: int
    depth: DepthInfo
    timeline: list[WeekPoint]
    current: WeekPoint | None
    prev: WeekPoint | None
    reign_weeks: int
    reign_start: str | None
    reign_open_start: bool            # 임기가 비교 가능 구간의 첫 주까지 닿음 → 더 길 수 있음
    changed_this_week: bool
    previous_ruler_name: str | None   # 교체된 경우에만(직전 1위 이름)
    previous_ruler_reign: int         # 직전 1위가 내려오기까지 버틴 주 수
    defended: int                     # 비교 가능한 전이 중 1위 유지 수
    transitions: int                  # 비교 가능한 전이 수
    gap_pct: float | None
    longest_reign: int                # 비교 가능 구간 안 최장 임기
    longest_reign_name: str | None
    longest_reign_start: str | None
    longest_reign_ongoing: bool
    missing_latest: bool

    @property
    def defense_rate(self) -> float | None:
        if self.transitions <= 0:
            return None
        return self.defended / self.transitions * 100.0

    @property
    def has_current(self) -> bool:
        return self.current is not None and self.current.leader_id is not None

    def as_dict(self) -> dict:
        return {
            "key": self.key,
            "name": self.name,
            "reign_weeks": self.reign_weeks,
            "reign_start": self.reign_start,
            "reign_open_start": self.reign_open_start,
            "leader": self.current.leader_name if self.current else None,
            "gap_pct": self.gap_pct,
            "defense_rate": self.defense_rate,
            "changed_this_week": self.changed_this_week,
            "previous_ruler_name": self.previous_ruler_name,
            "previous_ruler_reign": self.previous_ruler_reign,
            "longest_reign": self.longest_reign,
            "longest_reign_name": self.longest_reign_name,
        }


@dataclass
class WeeklyDigest:
    week_start: str
    previous_week: str | None
    methodology_version: str | None
    completed_at: str | None
    categories: list[CategoryDigest]
    with_current: int
    missing: int
    changed: list[CategoryDigest]
    defended_list: list[CategoryDigest]
    close_races: list[CategoryDigest]
    hall_of_fame: list[CategoryDigest]
    depth_modes: dict[str, int] = field(default_factory=dict)
    depth_histogram: dict[int, int] = field(default_factory=dict)
    comparable_weeks: list[str] = field(default_factory=list)
    notes: list[str] = field(default_factory=list)

    @property
    def total(self) -> int:
        return len(self.categories)

    @property
    def transition_total(self) -> int:
        return len(self.changed) + len(self.defended_list)

    @property
    def defense_rate(self) -> float | None:
        if self.transition_total == 0:
            return None
        return len(self.defended_list) / self.transition_total * 100.0

    @property
    def avg_reign(self) -> float | None:
        vals = [c.reign_weeks for c in self.categories if c.has_current]
        return sum(vals) / len(vals) if vals else None

    @property
    def median_reign(self) -> float | None:
        vals = [c.reign_weeks for c in self.categories if c.has_current]
        return float(median(vals)) if vals else None

    def changed_brands(self) -> list[dict]:
        """이번 주 새로 1위에 오른 브랜드(여러 분야에서 오르면 묶는다)."""
        agg: dict[str, dict] = {}
        for c in self.changed:
            name = c.current.leader_name if c.current else None
            if not name:
                continue
            row = agg.setdefault(name, {"name": name, "slug": c.current.leader_slug if c.current else None,
                                       "categories": [], "min_gap": None, "max_prev_reign": 0})
            if not row.get("slug") and c.current:
                row["slug"] = c.current.leader_slug
            row["categories"].append(c)
            if c.gap_pct is not None and (row["min_gap"] is None or c.gap_pct < row["min_gap"]):
                row["min_gap"] = c.gap_pct
            row["max_prev_reign"] = max(row["max_prev_reign"], c.previous_ruler_reign)
        rows = list(agg.values())
        rows.sort(key=lambda r: (-len(r["categories"]), -r["max_prev_reign"], r["name"]))
        return rows

    def fallen_brands(self) -> list[dict]:
        """이번 주 1위 자리에서 내려온 브랜드."""
        agg: dict[str, dict] = {}
        for c in self.changed:
            name = c.previous_ruler_name
            if not name:
                continue
            row = agg.setdefault(name, {"name": name, "slug": c.prev.leader_slug if c.prev else None,
                                       "categories": [], "max_reign": 0})
            if not row.get("slug") and c.prev:
                row["slug"] = c.prev.leader_slug
            row["categories"].append(c)
            row["max_reign"] = max(row["max_reign"], c.previous_ruler_reign)
        rows = list(agg.values())
        rows.sort(key=lambda r: (-r["max_reign"], -len(r["categories"]), r["name"]))
        return rows


# --------------------------------------------------------------------------
# 한 분야 분석
# --------------------------------------------------------------------------
def _week_points(cat: CategoryData, comparable_weeks: list[str], version_of: dict[str, str | None]) -> list[WeekPoint]:
    by_week: dict[str, list[dict]] = defaultdict(list)
    for p in cat.points:
        by_week[p.get("week_start")].append(p)
    entity_name = {e["id"]: e.get("name") for e in cat.entities}
    entity_slug = {e["id"]: e.get("slug") for e in cat.entities}

    out: list[WeekPoint] = []
    for ws in comparable_weeks:
        pts = sorted(by_week.get(ws, []), key=lambda p: (p.get("rank") is None, p.get("rank")))
        if not pts:
            out.append(WeekPoint(ws, version_of.get(ws), None, None, None, None, None, None, None, None, None, None, None, 0))
            continue
        lead = pts[0]
        second = pts[1] if len(pts) > 1 else None
        third = pts[2] if len(pts) > 2 else None
        ls, lsc = lead.get("entity_id"), lead.get("score")
        ssc = second.get("score") if second else None
        gap = None
        if ls is not None and lsc is not None and ssc is not None and lsc > 0:
            gap = max(0.0, (lsc - ssc) / lsc * 100.0)
        out.append(WeekPoint(
            week_start=ws,
            methodology_version=version_of.get(ws),
            leader_id=ls,
            leader_name=entity_name.get(ls) or (lead.get("name") if isinstance(lead, dict) else None),
            leader_slug=entity_slug.get(ls),
            leader_score=lsc,
            runner_up_name=(entity_name.get(second.get("entity_id")) if second else None),
            runner_up_slug=(entity_slug.get(second.get("entity_id")) if second else None),
            runner_up_score=ssc,
            third_name=(entity_name.get(third.get("entity_id")) if third else None),
            third_score=(third.get("score") if third else None),
            gap_pct=gap,
            n_ranked=len(pts),
            third_slug=(entity_slug.get(third.get("entity_id")) if third else None),
        ))
    return out


def _reign_at(timeline: list[WeekPoint], idx: int) -> tuple[int, int]:
    """timeline[idx] 의 1위가 그 시점까지 연달아 버틴 주 수와 시작 인덱스."""
    lid = timeline[idx].leader_id
    if lid is None:
        return 0, idx
    j = idx
    while j > 0 and timeline[j - 1].leader_id == lid:
        j -= 1
    return idx - j + 1, j


def analyze_category(cat: CategoryData, *, upto_week: str | None = None) -> CategoryDigest:
    dinfo = depth.detect_depth({"weeks": cat.weeks}, max_weeks=config.HISTORY_WEEKS)
    comparable = [w for w in dinfo.comparable_weeks if (upto_week is None or w <= upto_week)]
    version_of = {w.get("week_start"): w.get("methodology_version") for w in cat.weeks}
    timeline = _week_points(cat, comparable, version_of)

    current = timeline[-1] if timeline else None
    if current is not None and current.leader_id is None:
        current = None
    prev = None
    if timeline:
        # 직전 회차: 'current' 자리 바로 앞 인덱스
        idx_now = len(timeline) - 1
        if idx_now >= 1 and timeline[idx_now - 1].leader_id is not None:
            prev = timeline[idx_now - 1]

    now_idx = len(timeline) - 1
    if current is not None:
        reign_weeks, reign_start_idx = _reign_at(timeline, now_idx)
        reign_start = timeline[reign_start_idx].week_start
        reign_open_start = reign_start_idx == 0
    else:
        reign_weeks, reign_start, reign_open_start = 0, None, False

    changed = bool(current and prev and current.leader_id != prev.leader_id)
    prev_ruler_name = prev.leader_name if changed else None
    prev_ruler_reign = 0
    if changed and prev is not None:
        prev_ruler_reign, _ = _reign_at(timeline, now_idx - 1)

    defended = transitions = 0
    for i in range(1, len(timeline)):
        a, b = timeline[i - 1], timeline[i]
        if a.leader_id is None or b.leader_id is None:
            continue
        transitions += 1
        if a.leader_id == b.leader_id:
            defended += 1

    # 최장 임기(비교 가능 구간 안)
    longest, longest_name, longest_start, longest_ongoing = 0, None, None, False
    i = 0
    while i < len(timeline):
        if timeline[i].leader_id is None:
            i += 1
            continue
        j = i
        while j + 1 < len(timeline) and timeline[j + 1].leader_id == timeline[i].leader_id:
            j += 1
        run = j - i + 1
        if run > longest:
            longest = run
            longest_name = timeline[i].leader_name
            longest_start = timeline[i].week_start
            longest_ongoing = j == len(timeline) - 1
        i = j + 1

    gap = current.gap_pct if current is not None else None

    return CategoryDigest(
        key=cat.key,
        name=cat.name,
        level=cat.level,
        parent_key=cat.parent_key,
        ancestors=cat.ancestors,
        is_leaf=cat.is_leaf,
        questions=cat.questions,
        brands=cat.brands,
        depth=dinfo,
        timeline=timeline,
        current=current,
        prev=prev,
        reign_weeks=reign_weeks,
        reign_start=reign_start,
        reign_open_start=reign_open_start,
        changed_this_week=changed,
        previous_ruler_name=prev_ruler_name,
        previous_ruler_reign=prev_ruler_reign,
        defended=defended,
        transitions=transitions,
        gap_pct=gap,
        longest_reign=longest,
        longest_reign_name=longest_name,
        longest_reign_start=longest_start,
        longest_reign_ongoing=longest_ongoing,
        missing_latest=(current is None and bool(comparable)),
    )


# --------------------------------------------------------------------------
# 주간 다이제스트
# --------------------------------------------------------------------------
def analyze_snapshot(snapshot: SnapshotData, *, upto_week: str | None = None) -> list[CategoryDigest]:
    week = upto_week or snapshot.week_start
    return [analyze_category(c, upto_week=week) for c in snapshot.categories]


def build_weekly_digest(snapshot: SnapshotData, *, week: str | None = None) -> WeeklyDigest:
    target = week or snapshot.week_start
    cats = analyze_snapshot(snapshot, upto_week=target)

    with_current = [c for c in cats if c.has_current]
    missing = [c for c in cats if c.missing_latest]

    changed = [c for c in with_current if c.changed_this_week]
    # 뉴스 가치 순: 오래 버틴 왕좌를 뺏은 순 → 격차가 작은 순 → 이름
    changed.sort(key=lambda c: (-c.previous_ruler_reign, c.gap_pct if c.gap_pct is not None else 999, c.name))
    defended_list = [c for c in with_current if not c.changed_this_week and c.prev is not None]

    # 접전(박빙) 분야: 지금 1·2위 격차가 작은 순
    close_pool = [
        c for c in with_current
        if c.gap_pct is not None
        and c.questions >= config.MIN_QUESTIONS_FOR_CLOSE
        and c.brands >= config.MIN_BRANDS_FOR_CLOSE
    ]
    close_races = sorted(close_pool, key=lambda c: (c.gap_pct, -c.reign_weeks, c.name))

    hall_of_fame = sorted(
        with_current,
        key=lambda c: (-c.reign_weeks, c.gap_pct if c.gap_pct is not None else 999, c.name),
    )

    # 깊이 요약(분야별)
    modes: dict[str, int] = defaultdict(int)
    hist: dict[int, int] = defaultdict(int)
    week_union: set[str] = set()
    for c in cats:
        modes[c.depth.mode] += 1
        hist[c.depth.depth] += 1
        week_union.update(c.depth.comparable_weeks)

    # 그 주의 실행 정보
    completed_at = None
    mver = None
    for r in snapshot.runs:
        if r.get("week_start") == target and r.get("scope") == "national" and r.get("status") == "completed":
            if completed_at is None or (r.get("completed_at") or "") > completed_at:
                completed_at = r.get("completed_at") or completed_at
                mver = r.get("methodology_version") or mver

    notes: list[str] = list(snapshot.notes)
    for c in cats[:1]:
        notes.extend(c.depth.notes)

    return WeeklyDigest(
        week_start=target,
        previous_week=snapshot.previous_week if target == snapshot.week_start else None,
        methodology_version=mver or snapshot.methodology_version,
        completed_at=completed_at or (snapshot.completed_at if target == snapshot.week_start else None),
        categories=cats,
        with_current=len(with_current),
        missing=len(missing),
        changed=changed,
        defended_list=defended_list,
        close_races=close_races,
        hall_of_fame=hall_of_fame,
        depth_modes=dict(modes),
        depth_histogram=dict(sorted(hist.items())),
        comparable_weeks=sorted(week_union),
        notes=notes,
    )


def all_time_longest(digests: list[CategoryDigest], limit: int = 20) -> list[CategoryDigest]:
    """비교 가능 구간 전체에서 가장 오래 버틴 왕좌(완료된 임기 포함)."""
    rows = [c for c in digests if c.longest_reign > 0]
    rows.sort(key=lambda c: (-c.longest_reign, -c.longest_reign_ongoing, c.name))
    return rows[:limit]


def weeks_with_data(snapshot: SnapshotData) -> list[str]:
    """스냅샷 안에서 비교 가능 회차로 등장하는 모든 주(오래된 순)."""
    seen: set[str] = set()
    for c in snapshot.categories:
        d = depth.detect_depth({"weeks": c.weeks}, max_weeks=config.HISTORY_WEEKS)
        seen.update(d.comparable_weeks)
    return sorted(seen)
