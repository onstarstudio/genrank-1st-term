"""흔들리는 왕좌 신호 (Who Holds Next?) — 실제 history 기반 실측 판정.

이 모듈은 561개 분야의 `타임라인`(비교 가능 회차의 1위·2위 점수·교체 기록)만으로
「다음 주에 1위가 바뀔 가능성」을 가늠하는 신호를 만든다. 외부 예측 모델이 아니라,
우리가 이미 가진 과거 전이(transfer)를 같은 규칙으로 되짚어(backtest) 만든 경험적
신호다.

흔들림 점수(pressure, 0~100)
  - 1·2위 격차가 작을수록             최대 45점  (15% 이상이면 0점, 0%면 45점)
  - 왕좌 방어율이 낮을수록             최대 30점  (방어율 0%면 30점, 100%면 0점)
  - 연속 1위 임기가 짧을수록(새 왕)    최대 15점  (1주 15점, 2주 8점, 3주+ 0점)
  → 합계를 100점 상한으로 자른다.

신호 등급
  - hot  (교체 임박) : pressure >= 55
  - warn (경계)      : 32 <= pressure < 55
  - calm (안정)      : pressure < 32

`backtest()` 는 모든 분야의 모든 주간 전이(주 t의 상태 → 주 t+1의 교체 여부)를 같은
규칙으로 분류해 등급별 실제 다음 주 교체율을 계산한다. 화면에서는 이 실측치를 함께
보여 주며, 신호가 예측을 보장하지 않는다는 점을 명시한다.
"""
from __future__ import annotations

import html
from dataclasses import dataclass
from datetime import date, timedelta

#: (등급 키, 한국어 이름)
LEVELS: tuple[tuple[str, str], ...] = (
    ("hot", "교체 임박"),
    ("warn", "경계"),
    ("calm", "안정"),
)
LEVEL_LABEL = dict(LEVELS)

#: 등급 경계
HOT_MIN = 55.0
WARN_MIN = 32.0

#: 격차 점수: 이 값(%) 이상이면 격차 감점 없음.
GAP_FULL_SCORE_AT = 15.0


def week_label(week_start: str | None) -> str:
    """측정 주(일요일 시작, YYYY-MM-DD) → GenRank.com 주차 라벨('2026-52').

    GenRank.com 의 주간 에디션 URL(`/ko-kr/w/2026-52/c/{key}`)에 쓰는 라벨이다.
    일요일에 시작한 주의 '다음 날 월요일'이 속한 ISO 주차와 같다
    (2026-12-20 → 2026-12-21 월요일 → ISO 2026-W52).
    """
    if not week_start:
        return "-"
    try:
        monday = date.fromisoformat(week_start) + timedelta(days=1)
    except ValueError:
        return "-"
    iso = monday.isocalendar()
    return f"{iso.year}-{iso.week:02d}"


@dataclass
class SignalInfo:
    score: float
    level: str
    label: str
    rate: float | None = None   # 같은 등급의 과거 다음 주 교체율(%)
    n: int = 0                  # 표본 전이 수


def pressure(gap_pct: float | None, defense_rate: float | None, reign_weeks: int) -> float:
    """흔들림 점수 0~100 (고정 규칙, 결정적)."""
    gap = 15.0 if gap_pct is None else max(0.0, gap_pct)
    gap_part = max(0.0, min(1.0, (GAP_FULL_SCORE_AT - gap) / GAP_FULL_SCORE_AT)) * 45.0
    dr = 50.0 if defense_rate is None else max(0.0, min(100.0, defense_rate))
    def_part = (1.0 - dr / 100.0) * 30.0
    if reign_weeks <= 1:
        youth_part = 15.0
    elif reign_weeks == 2:
        youth_part = 8.0
    else:
        youth_part = 0.0
    return round(min(100.0, gap_part + def_part + youth_part), 1)


def level_for(score: float) -> str:
    if score >= HOT_MIN:
        return "hot"
    if score >= WARN_MIN:
        return "warn"
    return "calm"


def _state_at(timeline, i: int) -> dict | None:
    """timeline[i] 시점의 상태(임기·방어율·격차·이번 주 교체 여부)."""
    if i < 0 or i >= len(timeline):
        return None
    a = timeline[i]
    if a.leader_id is None:
        return None
    j = i
    while j > 0 and timeline[j - 1].leader_id == a.leader_id:
        j -= 1
    reign = i - j + 1
    defended = transitions = 0
    for k in range(1, i + 1):
        x, y = timeline[k - 1], timeline[k]
        if x.leader_id is None or y.leader_id is None:
            continue
        transitions += 1
        if x.leader_id == y.leader_id:
            defended += 1
    defense = (defended / transitions * 100.0) if transitions else None
    changed = bool(i > 0 and timeline[i - 1].leader_id is not None
                   and timeline[i - 1].leader_id != a.leader_id)
    return {"gap": a.gap_pct, "reign": reign, "defense": defense, "changed": changed}


def backtest(categories) -> dict:
    """모든 주간 전이를 같은 규칙으로 분류 → 등급별 실제 다음 주 교체율."""
    stats = {k: {"n": 0, "flips": 0, "rate": None} for k, _ in LEVELS}
    total = flips = 0
    for c in categories:
        tl = getattr(c, "timeline", None) or []
        for i in range(len(tl) - 1):
            st = _state_at(tl, i)
            if st is None or tl[i + 1].leader_id is None:
                continue
            lvl = level_for(pressure(st["gap"], st["defense"], st["reign"]))
            outcome = tl[i + 1].leader_id != tl[i].leader_id
            stats[lvl]["n"] += 1
            stats[lvl]["flips"] += int(outcome)
            total += 1
            flips += int(outcome)
    for v in stats.values():
        v["rate"] = round(v["flips"] / v["n"] * 100.0, 1) if v["n"] else None
    return {
        "levels": stats,
        "total": total,
        "flips": flips,
        "rate": round(flips / total * 100.0, 1) if total else None,
    }


def backtest_by_transition(categories) -> list[dict]:
    """전이 구간(주 t → 주 t+1)별 등급별 실제 교체율.

    「왕좌 예측단」의 ‘지난주 모델 적중률’과 자동 채점 근거로 쓴다.
    반환: [{from, to, n, flips, rate, levels: {hot|warn|calm: {n, flips, rate}}}] (오래된 순).
    """
    from collections import defaultdict
    agg: dict[tuple[str, str], dict] = defaultdict(
        lambda: {"n": 0, "flips": 0, "levels": {k: {"n": 0, "flips": 0} for k, _ in LEVELS}}
    )
    for c in categories:
        tl = getattr(c, "timeline", None) or []
        for i in range(len(tl) - 1):
            st = _state_at(tl, i)
            if st is None or tl[i + 1].leader_id is None:
                continue
            lvl = level_for(pressure(st["gap"], st["defense"], st["reign"]))
            outcome = 1 if tl[i + 1].leader_id != tl[i].leader_id else 0
            a = agg[(tl[i].week_start, tl[i + 1].week_start)]
            a["n"] += 1
            a["flips"] += outcome
            a["levels"][lvl]["n"] += 1
            a["levels"][lvl]["flips"] += outcome
    rows: list[dict] = []
    for frm, to in sorted(agg):
        a = agg[(frm, to)]
        levels = {}
        for k, _ in LEVELS:
            x = a["levels"][k]
            levels[k] = {
                "n": x["n"], "flips": x["flips"],
                "rate": round(x["flips"] / x["n"] * 100.0, 1) if x["n"] else None,
            }
        rows.append({
            "from": frm, "to": to, "n": a["n"], "flips": a["flips"],
            "rate": round(a["flips"] / a["n"] * 100.0, 1) if a["n"] else None,
            "levels": levels,
        })
    return rows


def signal_for(cat, model: dict | None = None) -> SignalInfo:
    """현재 시점의 한 분야 신호."""
    score = pressure(cat.gap_pct, cat.defense_rate, cat.reign_weeks) if cat.has_current else 0.0
    lvl = level_for(score)
    rate = n = None
    if model:
        row = (model.get("levels") or {}).get(lvl) or {}
        rate = row.get("rate")
        n = row.get("n")
    return SignalInfo(score=score, level=lvl, label=LEVEL_LABEL[lvl], rate=rate, n=n or 0)


# --------------------------------------------------------------------------
# SVG 미니 차트 — 1·2위 격차 추세 (실측)
# --------------------------------------------------------------------------
def gap_trend_svg(timeline, *, width: int = 280, height: int = 84, title: str = "1·2위 격차 추세") -> str:
    """타임라인의 1·2위 격차(%)를 선 그래프 SVG 문자열로 그린다.

    - 먹색 선 = 주별 격차(%), 딥레드 점 = 그 주에 1위가 교체된 회차.
    - 오른쪽 끝 빈 동그라미 = 이번 주(현재) 격차.
    """
    pts = [(i, wp.week_start, wp.gap_pct, wp.leader_id) for i, wp in enumerate(timeline)]
    vals = [(i, g) for i, _, g, _ in pts if g is not None]
    if len(vals) < 2:
        return '<p class="note spark-empty">격차 추세를 그릴 만큼 회차가 쌓이지 않았습니다.</p>'

    pad_l, pad_r, pad_t, pad_b = 10, 10, 10, 18
    plot_w = width - pad_l - pad_r
    plot_h = height - pad_t - pad_b
    n = len(timeline)
    vmax = max(g for _, g in vals)
    top = max(vmax * 1.15, 5.0)
    changed_idx = set()
    for i in range(1, n):
        if timeline[i].leader_id is not None and timeline[i - 1].leader_id is not None \
                and timeline[i].leader_id != timeline[i - 1].leader_id:
            changed_idx.add(i)

    def x_of(i: int) -> float:
        return pad_l + (plot_w * i / (n - 1) if n > 1 else 0)

    def y_of(g: float) -> float:
        return pad_t + plot_h * (1.0 - g / top)

    line = " ".join(f"{x_of(i):.1f},{y_of(g):.1f}" for i, g in vals)
    area = (f"{x_of(vals[0][0]):.1f},{pad_t + plot_h:.1f} " + line +
            f" {x_of(vals[-1][0]):.1f},{pad_t + plot_h:.1f}")

    parts: list[str] = []
    parts.append(
        f'<svg class="spark" viewBox="0 0 {width} {height}" role="img" '
        f'aria-label="{html.escape(title)}: 최근 {n}주 1·2위 격차, 최고 {vmax:.2f}%, 최근 '
        f'{vals[-1][1]:.2f}%" preserveAspectRatio="xMidYMid meet">'
    )
    # 가로 기준선 0
    parts.append(f'<line x1="{pad_l}" y1="{pad_t + plot_h}" x2="{width - pad_r}" y2="{pad_t + plot_h}" '
                 f'stroke="#d1c5ad" stroke-width="1"/>')
    # 교체 회차 세로 점선
    for i in sorted(changed_idx):
        x = x_of(i)
        parts.append(f'<line x1="{x:.1f}" y1="{pad_t}" x2="{x:.1f}" y2="{pad_t + plot_h}" '
                     f'stroke="#8c1c13" stroke-width="0.7" stroke-dasharray="2 3" opacity="0.45"/>')
    parts.append(f'<polygon points="{area}" fill="#8c1c13" opacity="0.07"/>')
    parts.append(f'<polyline points="{line}" fill="none" stroke="#17130e" stroke-width="1.8" '
                 f'stroke-linejoin="round" stroke-linecap="round"/>')
    for i, g in vals:
        if i == vals[-1][0]:
            continue
        fill = "#8c1c13" if i in changed_idx else "#17130e"
        r = 2.6 if i in changed_idx else 1.9
        parts.append(f'<circle cx="{x_of(i):.1f}" cy="{y_of(g):.1f}" r="{r}" fill="{fill}"/>')
    li, lg = vals[-1]
    parts.append(f'<circle cx="{x_of(li):.1f}" cy="{y_of(lg):.1f}" r="3.4" fill="#f6f0e3" '
                 f'stroke="#8c1c13" stroke-width="2"/>')
    # 첫/끝 주 라벨
    parts.append(f'<text x="{pad_l}" y="{height - 4}" font-size="9.5" fill="#6b6253">'
                 f'{html.escape(timeline[0].week_start[5:])}</text>')
    parts.append(f'<text x="{width - pad_r}" y="{height - 4}" font-size="9.5" fill="#6b6253" '
                 f'text-anchor="end">{html.escape(timeline[-1].week_start[5:])}</text>')
    parts.append(f'<text x="{pad_l}" y="{pad_t + 6}" font-size="9.5" fill="#6b6253">'
                 f'최고 {vmax:.2f}%</text>')
    parts.append('</svg>')
    return "".join(parts)
