"""「이번 주 왕좌 뉴스」 — 완성 스냅샷에서 자동 계산하는 팩트(사실) 목록.

이 모듈은 GenRank.com 주간 스냅샷(561개 분야 × 비교 가능 회차)만으로 이번 주의
‘뉴스급 사실’을 계산한다. 손으로 적은 수치·추정·전망은 하나도 넣지 않는다.
같은 스냅샷이면 언제든 같은 결과가 나오며(결정적), 빌드 때마다 새 스냅샷에서 다시 계산된다.

사실(fact) 하나의 구조
    id, kicker, stat, stat_unit, stat_note, headline, dek,
    value_head, rows[{key, name, level, line, leader, leader_slug, value, note}], calc
"""
from __future__ import annotations

from . import signal


# --------------------------------------------------------------------------
# 표기 도우미
# --------------------------------------------------------------------------
def _last_hangul(word: str) -> str:
    """조사 결합용 — 끝의 글자(따옴표·괄호·공백은 건너뛰고)를 찾는다."""
    for ch in reversed(word or ""):
        if ch.isalnum() or "\uac00" <= ch <= "\ud7a3":
            return ch
    return ""


def _j(word: str, kind: str) -> str:
    """받침에 맞는 한국어 조사를 붙인다(은/는 · 이/가 · 을/를 · 과/와 · 으로/로)."""
    table = {
        "은는": ("은", "는"), "이가": ("이", "가"), "을를": ("을", "를"),
        "과와": ("과", "와"), "으로로": ("으로", "로"),
    }
    ch = _last_hangul(word)
    if not ch:
        return word + table[kind][0]
    if "\uac00" <= ch <= "\ud7a3":
        batchim = (ord(ch) - 0xAC00) % 28 != 0
    elif ch.isdigit():
        batchim = ch in "013678"
    else:
        batchim = ch.lower() in "lmnr"      # 라틴 문자 끝자리(대략): n, r, l, m
    return word + table[kind][0 if batchim else 1]


def _gap(v: float | None) -> str:
    if v is None:
        return "-"
    return f"{v:.2f}%" if v < 1 else f"{v:.1f}%"


def _reign(c) -> str:
    return f"{c.reign_weeks}주" + ("+" if c.reign_open_start else "")


def _changes_in_window(c) -> int:
    tl = c.timeline
    n = 0
    for i in range(1, len(tl)):
        a, b = tl[i - 1], tl[i]
        if a.leader_id is not None and b.leader_id is not None and a.leader_id != b.leader_id:
            n += 1
    return n


def _row(c, *, value: str, note: str = "", line: str = "", leader: str | None = None,
         leader_slug: str | None = None) -> dict:
    cur = c.current
    return {
        "key": c.key,
        "name": c.name,
        "level": None,
        "line": line,
        "leader": leader if leader is not None else (cur.leader_name if cur else None),
        "leader_slug": leader_slug if leader_slug is not None else (cur.leader_slug if cur else None),
        "value": value,
        "note": note,
    }


# --------------------------------------------------------------------------
# 사실 계산
# --------------------------------------------------------------------------
def _fact_longest(digest) -> dict:
    """최장 현역 임기 — 지금 가장 오래 1위를 지키고 있는 분야."""
    hof = digest.hall_of_fame
    top = hof[0]
    max_reign = top.reign_weeks
    tied = [c for c in hof if c.reign_weeks == max_reign]
    open_n = sum(1 for c in tied if c.reign_open_start)
    rows = [
        _row(c, value=_reign(c), note=f"1·2위 격차 {_gap(c.gap_pct)}")
        for c in tied[:5]
    ]
    return {
        "id": "longest",
        "kicker": "최장 현역 임기",
        "stat": f"{max_reign}주" + ("+" if top.reign_open_start else ""),
        "stat_unit": "",
        "stat_note": f"{len(tied)}곳 동률",
        "headline": (
            f"‘{top.name}’ 1위 {top.current.leader_name}, {max_reign}주째 왕좌 — "
            f"{len(tied)}곳이 기록 시작부터 한 번도 내려오지 않았다"
        ),
        "dek": (
            f"비교 가능 {len(digest.comparable_weeks)}주 기준, 561개 분야 중 가장 오래 이어진 현재 임기는 "
            f"{max_reign}주{' (기록 첫 주부터 계속 1위라 실제로는 더 길 수 있음)' if open_n else ''}. "
            f"같은 {max_reign}주 임기 {len(tied)}곳 가운데 1·2위 격차가 가장 작은 곳은 ‘{top.name}’ — "
            f"격차 {_gap(top.gap_pct)}로 아슬아슬하게 지키는 중이다."
        ),
        "value_head": "임기",
        "rows": rows,
        "calc": (
            f"각 분야 타임라인에서 현재 1위가 연속으로 1위인 주 수(최댓값 {max_reign}주). "
            "동률은 1·2위 격차가 작은 순. ‘+’는 비교 가능 회차의 첫 주부터 계속 1위."
        ),
    }


def _fact_dethroned(digest) -> dict:
    """이번 주 최대 왕좌 교체 — 가장 오래 버틴 왕좌가 넘어간 곳."""
    changed = sorted(
        digest.changed,
        key=lambda c: (-c.previous_ruler_reign, c.gap_pct if c.gap_pct is not None else 999, c.name),
    )
    if not changed:
        return {
            "id": "dethroned",
            "kicker": "이번 주 최대 왕좌 교체",
            "stat": "0곳",
            "stat_unit": "",
            "stat_note": "이번 주 교체 없음",
            "headline": "이번 주에는 왕좌가 바뀐 분야가 없다 — 모두가 지켰다",
            "dek": f"{digest.with_current}개 분야 가운데 이번 주 1위가 바뀐 곳은 0곳이다.",
            "value_head": "값",
            "rows": [],
            "calc": "직전 비교 회차와 이번 회차의 1위 엔티티 id가 다른 분야.",
        }
    top = changed[0]
    max_prev = top.previous_ruler_reign
    tied = [c for c in changed if c.previous_ruler_reign == max_prev]
    rows = [
        _row(c,
             line=f"{c.previous_ruler_name or '-'}({c.previous_ruler_reign}주) → {c.current.leader_name}",
             value=_gap(c.gap_pct),
             note=f"방어율 {c.defense_rate:.0f}%" if c.defense_rate is not None else "")
        for c in tied[:5]
    ]
    return {
        "id": "dethroned",
        "kicker": "이번 주 최대 왕좌 교체",
        "stat": f"{max_prev}주",
        "stat_unit": "임기 왕좌가 넘어감",
        "stat_note": f"{len(tied)}곳",
        "headline": (
            f"‘{top.name}’ {top.previous_ruler_name}, {max_prev}주 버틴 왕좌를 "
            f"{top.current.leader_name}에 내줬다"
        ),
        "dek": (
            f"이번 주 1위가 바뀐 {len(digest.changed)}곳 중 {len(tied)}곳이 {max_prev}주(이 스냅샷의 최장) "
            f"왕좌를 교체했다. 새 1위의 1·2위 격차는 {_gap(top.gap_pct)}다."
        ),
        "value_head": "새 왕 격차",
        "rows": rows,
        "calc": (
            "이번 주 교체 분야를 직전 1위가 버틴 주 수(previous_ruler_reign) 내림차순으로 정렬. "
            "‘이전 왕(주) → 새 왕’은 각각 직전 회차·이번 회차의 1위."
        ),
    }


def _fact_debut(digest) -> dict:
    """이번 주 ‘첫 1위’ — 비교 가능 구간에 한 번도 정상에 선 적 없던 브랜드."""
    first = []
    for c in digest.changed:
        lid = c.current.leader_id
        if lid is not None and not any(wp.leader_id == lid for wp in c.timeline[:-1]):
            first.append(c)
    first.sort(key=lambda c: (-c.previous_ruler_reign, c.gap_pct if c.gap_pct is not None else 999, c.name))
    if not first:
        return {
            "id": "debut",
            "kicker": "이번 주 첫 1위",
            "stat": "0곳",
            "stat_unit": "",
            "stat_note": "첫 1위 없음",
            "headline": "이번 주 새로 정상에 오른 브랜드는 모두 예전에 1위였던 브랜드다",
            "dek": "이번 주 교체 분야의 새 1위 모두가 비교 가능 구간의 과거 회차에서 1위를 차지한 적이 있다.",
            "value_head": "값",
            "rows": [],
            "calc": "새 1위 엔티티 id가 직전 회차들의 1위로 한 번도 나오지 않은 교체 분야.",
        }
    top = first[0]
    rows = [
        _row(c,
             line=f"{c.previous_ruler_name or '-'} → {c.current.leader_name}",
             value=f"격차 {_gap(c.gap_pct)}",
             note=f"{c.previous_ruler_reign}주 왕좌 교체")
        for c in first[:5]
    ]
    n_changed = len(digest.changed)
    return {
        "id": "debut",
        "kicker": "이번 주 첫 1위",
        "stat": f"{len(first)}곳",
        "stat_unit": "",
        "stat_note": f"교체 {n_changed}곳 중 {len(first) / n_changed * 100:.0f}%" if n_changed else "",
        "headline": (
            f"이번 주 {len(first)}개 분야에서 ‘처음 1위’ 탄생 — "
            f"‘{top.name}’ {_j(top.current.leader_name, '이가')} 첫 정상"
        ),
        "dek": (
            f"이번 주 1위가 바뀐 {n_changed}곳 가운데 {len(first)}곳은 새 1위가 비교 가능 구간"
            f"({len(top.timeline)}주)에 한 번도 1위를 차지한 적이 없던 브랜드다. "
            f"가장 오래 버틴 왕좌({top.previous_ruler_reign}주)를 이어받은 곳은 ‘{top.name}’이다."
        ),
        "value_head": "새 1위 격차",
        "rows": rows,
        "calc": (
            "이번 주 교체 분야 중 새 1위의 엔티티 id가 직전 회차들(타임라인 마지막 주 제외)의 "
            "1위로 한 번도 등장하지 않은 분야. 직전 1위가 버틴 주 수 내림차순."
        ),
    }


def _fact_closest(digest) -> dict:
    """가장 좁은 격차 — 박빙의 왕좌 1위."""
    close = digest.close_races
    if not close:
        return {
            "id": "closest",
            "kicker": "가장 좁은 격차",
            "stat": "-",
            "stat_unit": "",
            "stat_note": "비교 가능한 분야 없음",
            "headline": "격차를 비교할 수 있는 분야가 없다",
            "dek": "이번 회차에는 질문 2개·브랜드 10개 이상이면서 1·2위 격차를 계산할 수 있는 분야가 없다.",
            "value_head": "격차",
            "rows": [],
            "calc": "gap_pct = (1위 점수 − 2위 점수) ÷ 1위 점수 × 100.",
        }
    top = close[0]
    cur = top.current
    rows = [
        _row(c,
             line=f"1위 {c.current.leader_name} vs 2위 {c.current.runner_up_name or '-'}",
             value=_gap(c.gap_pct),
             note=f"임기 {_reign(c)}")
        for c in close[:5]
    ]
    sub1 = sum(1 for c in close if c.gap_pct is not None and c.gap_pct < 1.0)
    return {
        "id": "closest",
        "kicker": "가장 좁은 격차",
        "stat": _gap(top.gap_pct),
        "stat_unit": "",
        "stat_note": f"{len(close)}곳 중 최소",
        "headline": (
            f"‘{top.name}’: 1위 {_j(cur.leader_name, '과와')} 2위 {cur.runner_up_name or '-'}의 격차 "
            f"{_gap(top.gap_pct)} — 이번 주 가장 좁은 왕좌"
        ),
        "dek": (
            f"1·2위 격차가 1% 미만인 분야가 {sub1}곳. 가장 좁은 곳은 {_j('‘' + top.name + '’', '으로로')} "
            f"{_j(cur.leader_name, '이가')} {_reign(top)}째 1위인데도 2위 {_j(cur.runner_up_name or '-', '과와')} "
            f"격차가 {_gap(top.gap_pct)}뿐이다."
        ),
        "value_head": "격차",
        "rows": rows,
        "calc": (
            "gap_pct = (1위 점수 − 2위 점수) ÷ 1위 점수 × 100. 질문 2개·브랜드 10개 이상인 분야만. "
            "점수는 같은 분야·같은 주 안에서만 비교."
        ),
    }


def _fact_churn(digest) -> dict:
    """9주간 최다 교체 분야 — 왕좌가 가장 자주 바뀐 곳."""
    with_cur = [c for c in digest.categories if c.has_current]
    ranked = sorted(with_cur, key=lambda c: (-_changes_in_window(c), c.name))
    top = ranked[0]
    max_ch = _changes_in_window(top)
    tied = [c for c in ranked if _changes_in_window(c) == max_ch]
    rows = [
        _row(c,
             value=f"{_changes_in_window(c)}번",
             note=f"현재 임기 {_reign(c)} · 방어율 {c.defense_rate:.0f}%" if c.defense_rate is not None else f"현재 임기 {_reign(c)}")
        for c in ranked[:5]
    ]
    trans = max(len(top.timeline) - 1, 1)
    return {
        "id": "churn",
        "kicker": "최다 교체 분야",
        "stat": f"{max_ch}번",
        "stat_unit": f"/ {trans}번 전이",
        "stat_note": f"{len(tied)}곳 동률",
        "headline": (
            f"‘{top.name}’, {len(top.timeline)}주 동안 1위가 {max_ch}번 바뀌었다 — "
            f"{trans}번의 전이 중 {max_ch}번"
        ),
        "dek": (
            f"비교 가능 {len(top.timeline)}주 구간에서 1위가 가장 자주 바뀐 분야는 ‘{top.name}’이다. "
            f"최다 교체 분야 {len(tied)}곳 중 현재 1위는 {top.current.leader_name}({_reign(top)})."
        ),
        "value_head": "교체 횟수",
        "rows": rows,
        "calc": (
            "타임라인에서 직전 회차와 1위 엔티티 id가 달라진 횟수(비교 가능 회차 기준). "
            "동률은 이름 순 첫 5곳까지 표시."
        ),
    }


def _fact_steady(digest) -> dict:
    """9주 내내 지켜진 왕좌 — 한 번도 바뀌지 않은 말단 분야."""
    leaves = [c for c in digest.categories if c.has_current and c.is_leaf and c.transitions > 0]
    steady = [c for c in leaves if c.defended == c.transitions]
    steady.sort(key=lambda c: (c.gap_pct if c.gap_pct is not None else 999, -c.reign_weeks, c.name))
    if not steady:
        return {
            "id": "steady",
            "kicker": "9주 내내 지켜진 왕좌",
            "stat": "0곳",
            "stat_unit": "",
            "stat_note": "",
            "headline": "모든 말단 분야에서 1위가 적어도 한 번은 바뀌었다",
            "dek": "비교 가능 기간에 1위가 한 번도 바뀌지 않은 말단 분야가 없다.",
            "value_head": "값",
            "rows": [],
            "calc": "말단 분야(is_leaf) 중 전이 1회 이상이고 defended == transitions 인 분야.",
        }
    top = steady[0]
    rows = [
        _row(c, value=f"격차 {_gap(c.gap_pct)}", note=f"{_reign(c)} 연속 1위 · 방어율 100%")
        for c in steady[:5]
    ]
    share = len(steady) / len(leaves) * 100 if leaves else 0
    return {
        "id": "steady",
        "kicker": "흔들리지 않은 왕좌",
        "stat": f"{len(steady)}곳",
        "stat_unit": "",
        "stat_note": f"말단 분야 {len(leaves)}곳의 {share:.0f}%",
        "headline": (
            f"1위가 한 번도 바뀌지 않은 말단 분야 {len(steady)}곳 — 가장 아슬아슬하게 지킨 곳은 "
            f"‘{top.name}’ ({_gap(top.gap_pct)})"
        ),
        "dek": (
            f"비교 가능 {len(top.timeline)}주 동안 모든 전이에서 1위를 지킨 말단 분야가 "
            f"{len(leaves)}곳 중 {len(steady)}곳({share:.0f}%)이다. 그중 1·2위 격차가 가장 작은 곳은 "
            f"‘{top.name}’ — {_reign(top)}째 {_j(top.current.leader_name, '이가')} 1위다."
        ),
        "value_head": "현재 격차",
        "rows": rows,
        "calc": (
            "말단 분야(is_leaf) 중 비교 가능 전이가 1번 이상이고 모든 전이에서 1위가 유지된 곳"
            "(defended == transitions). 1·2위 격차가 작은 순."
        ),
    }


def _fact_swing(digest) -> dict:
    """이번 주 격차가 가장 크게 좁아진/벌어진 분야."""
    swing = []
    for c in digest.categories:
        if not c.has_current or c.prev is None:
            continue
        if c.prev.gap_pct is None or c.gap_pct is None:
            continue
        swing.append((c.gap_pct - c.prev.gap_pct, c))
    if not swing:
        return {
            "id": "swing",
            "kicker": "격차 급변",
            "stat": "-",
            "stat_unit": "",
            "stat_note": "",
            "headline": "이번 주에는 격차를 전주와 비교할 분야가 없다",
            "dek": "직전 회차와 이번 회차 모두에서 1·2위 격차가 계산되는 분야가 없다.",
            "value_head": "변화",
            "rows": [],
            "calc": "이번 주 gap_pct − 직전 주 gap_pct.",
        }
    swing.sort(key=lambda t: t[0])
    tight = swing[:3]
    wide = sorted(swing[-3:], key=lambda t: -t[0])
    top_d, top_c = tight[0]
    rows = []
    for d, c in tight:
        rows.append(_row(c, line=f"직전 주 {_gap(c.prev.gap_pct)} → 이번 주 {_gap(c.gap_pct)}",
                         value=f"{d:+.1f}%p", note="좁아짐"))
    for d, c in wide:
        rows.append(_row(c, line=f"직전 주 {_gap(c.prev.gap_pct)} → 이번 주 {_gap(c.gap_pct)}",
                         value=f"{d:+.1f}%p", note="벌어짐"))
    return {
        "id": "swing",
        "kicker": "한 주 만에 바뀐 격차",
        "stat": f"{abs(top_d):.1f}%p",
        "stat_unit": "격차 축소",
        "stat_note": f"‘{top_c.name}’",
        "headline": (
            f"‘{top_c.name}’ 1·2위 격차, 한 주 만에 {_gap(top_c.prev.gap_pct)} → {_gap(top_c.gap_pct)}"
            f" ({top_d:+.1f}%p)"
        ),
        "dek": (
            f"이번 주에 1·2위 격차가 가장 크게 좁아진 곳은 ‘{top_c.name}’({top_d:+.1f}%p)이고, "
            f"반대로 가장 크게 벌어진 곳은 ‘{wide[0][1].name}’({wide[0][0]:+.1f}%p)이다. "
            "격차가 좁아졌다는 것은 2위와의 차이가 줄었다는 뜻일 뿐, 다음 주 결과를 예고하지 않는다."
        ),
        "value_head": "격차 변화",
        "rows": rows,
        "calc": (
            f"이번 주 gap_pct − 직전 주 gap_pct. 직전·이번 회차 모두 격차가 계산되는 "
            f"{len(swing)}개 분야 중 축소 상위 3곳과 확대 상위 3곳."
        ),
    }


def _fact_backtest(digest, sig_model: dict, transitions: list[dict]) -> dict:
    """4,443전 백테스트 — 흔들림 신호는 과거에 얼마나 맞았나."""
    levels = sig_model["levels"]
    hot, warn, calm = levels["hot"], levels["warn"], levels["calm"]
    rows = []
    for key, label in signal.LEVELS:
        row = levels[key]
        rows.append({
            "key": None, "name": label, "level": key, "line": "", "leader": None, "leader_slug": None,
            "value": f"{row['rate']}%" if row["rate"] is not None else "-",
            "note": f"{row['flips']:,} / {row['n']:,}건",
        })
    last = transitions[-1] if transitions else None
    last_txt = ""
    if last:
        lh = last["levels"]["hot"]
        last_txt = (
            f" 마지막 전이({last['from']} → {last['to']})에서 교체 임박 {lh['n']}곳 중 "
            f"{lh['flips']}곳({lh['rate']}%)이 실제로 교체됐다."
        )
    return {
        "id": "backtest",
        "kicker": "흔들림 신호 백테스트",
        "stat": f"{hot['rate']}%",
        "stat_unit": "교체 임박 실제 교체율",
        "stat_note": f"안정 등급은 {calm['rate']}%",
        "headline": (
            f"‘교체 임박’ 분야의 다음 주 실제 교체율 {hot['rate']}% — ‘안정’ 등급은 {calm['rate']}%"
        ),
        "dek": (
            f"비교 가능 {len(digest.comparable_weeks)}주에서 만들 수 있는 모든 주간 전이 "
            f"{sig_model['total']:,}건(실제 교체 {sig_model['flips']:,}건 · 평균 {sig_model['rate']}%)을 "
            f"흔들림 신호 규칙 그대로 분류한 실측이다. 경계 등급은 {warn['rate']}%({warn['flips']}/{warn['n']}건)."
            + last_txt
        ),
        "value_head": "실측 교체율",
        "rows": rows,
        "calc": (
            "흔들림 점수 = 격차 점수(최대 45) + 방어율 점수(최대 30) + 새 왕 점수(최대 15); "
            "55+ 교체 임박 · 32~54 경계 · 0~31 안정. 과거 전이에 같은 규칙을 적용한 백테스트이며 "
            "미래 예측을 보장하지 않는다."
        ),
    }


# --------------------------------------------------------------------------
# 전체 묶음
# --------------------------------------------------------------------------
def build_newsroom(digest, sig_model: dict, transitions: list[dict]) -> dict:
    """이번 주 왕좌 뉴스 — 사실 목록과 머리 숫자."""
    facts = [
        _fact_longest(digest),
        _fact_dethroned(digest),
        _fact_debut(digest),
        _fact_closest(digest),
        _fact_churn(digest),
        _fact_steady(digest),
        _fact_swing(digest),
        _fact_backtest(digest, sig_model, transitions),
    ]
    return {
        "week": digest.week_start,
        "facts": facts,
        "count": len(facts),
        "overview": {
            "with_current": digest.with_current,
            "changed": len(digest.changed),
            "defended": len(digest.defended_list),
            "defense_rate": digest.defense_rate,
            "avg_reign": digest.avg_reign,
            "weeks": len(digest.comparable_weeks),
            "first_week": digest.comparable_weeks[0] if digest.comparable_weeks else None,
            "last_week": digest.comparable_weeks[-1] if digest.comparable_weeks else None,
            "transitions": sig_model["total"],
            "flips": sig_model["flips"],
            "model_rate": sig_model["rate"],
        },
    }
