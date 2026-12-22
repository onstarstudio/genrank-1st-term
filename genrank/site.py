"""정적 사이트 빌더 — 561개 분야 SEO 페이지·주간 리포트·명예의 전당·접전 분야·카드·sitemap.

2차 업그레이드(2026-12-22)에서 더한 것
  - 「내 분야 왕좌 감시」 (홈 히어로 직후): 클라이언트 localStorage 감시 목록 + .ics 리마인더.
    → 클라이언트가 읽을 `/data/index.json` (561개 분야 요약 + 9주 격차 추세 + 신호) 생성.
  - 「Who Holds Next?」 흔들리는 왕좌 판정기: 실측 백테스트 신호(genrank.signal) + 두 분야 맞대결.
  - 모든 목록 행에 GenRank.com 카테고리(↗) · 브랜드(엔티티) 페이지 직접 링크.
  - 분야 페이지: 1~3위 브랜드 링크, 타임라인 측정 주 에디션 링크(`/ko-kr/w/{주차}/c/{key}`),
    데이터 출처 블록의 원문 링크, 신호·격차 추세 SVG.
  - 404.html, /next/ 페이지, sitemap 확장.
"""
from __future__ import annotations

import html
import json
import shutil
from datetime import datetime, timedelta, timezone
from pathlib import Path

from jinja2 import Environment, FileSystemLoader, select_autoescape
from markupsafe import Markup

from . import analyze, cards, config, signal
from .adapter import SnapshotData
from .analyze import CategoryDigest, WeeklyDigest

KST = timezone(timedelta(hours=9))


# --------------------------------------------------------------------------
# 템플릿 필터/도우미
# --------------------------------------------------------------------------
def mmdd(ws: str | None) -> str:
    if not ws:
        return "-"
    return f"{ws[5:7]}.{ws[8:10]}"


def ymd(ws: str | None) -> str:
    return ws.replace("-", ".") if ws else "-"


def pct(v: float | None, digits: int = 1) -> str:
    return "-" if v is None else f"{v:.{digits}f}%"


def gap_fmt(v: float | None) -> str:
    """1·2위 격차: 1% 미만은 소수 둘째 자리까지(0.01% 같은 박빙을 보이기 위해)."""
    if v is None:
        return "-"
    return f"{v:.2f}%" if v < 1 else f"{v:.1f}%"


def num(v: int | None) -> str:
    return "-" if v is None else f"{v:,}"


def kst_time(iso: str | None) -> str:
    if not iso:
        return "-"
    try:
        dt = datetime.fromisoformat(iso.replace("Z", "+00:00"))
        if dt.tzinfo is None:
            dt = dt.replace(tzinfo=timezone.utc)
        return dt.astimezone(KST).strftime("%Y-%m-%d %H:%M KST")
    except ValueError:
        return iso


def week_kr(ws: str | None) -> str:
    if not ws:
        return "-"
    return f"{ws[:4]}년 {int(ws[5:7])}월 {int(ws[8:10])}일"


def make_env(language: str = "ko") -> Environment:
    env = Environment(
        loader=FileSystemLoader(str(config.TEMPLATES_DIR)),
        autoescape=select_autoescape(["html", "xml"]),
        trim_blocks=True,
        lstrip_blocks=True,
    )
    env.filters.update(
        mmdd=mmdd, ymd=ymd, pct=pct, gap=gap_fmt, num=num, kst_time=kst_time,
        week_kr=week_kr, week_label=signal.week_label,
    )
    env.globals.update(
        site_name="1위의 임기",
        site_name_en="Who Holds #1?",
        tagline="마케터·운영자를 위한 AI 1위 왕좌 감시기",
        genrank_site=config.genrank_site(language),
        genrank_methodology_url=config.GENRANK_METHODOLOGY_URL,
        gr_cat_url=lambda key: config.genrank_category_url(key, language),
        gr_entity_url=lambda slug: config.genrank_entity_url(slug, language),
        gr_week_url=lambda ws, key: config.genrank_week_category_url(ws, key, language),
    )
    return env


def _write(path: Path, text: str) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")


# --------------------------------------------------------------------------
# 페이지 빌더
# --------------------------------------------------------------------------
def _base_ctx(site_url: str, latest_week: str, snapshot: SnapshotData) -> dict:
    return {
        "site": {
            "url": site_url.rstrip("/"),
            "name": "1위의 임기",
            "name_en": "Who Holds #1?",
            "tagline": "마케터·운영자를 위한 AI 1위 왕좌 감시기",
        },
        "latest_week": latest_week,
        "latest_week_label": signal.week_label(latest_week),
        "snapshot": snapshot,
        "genrank_home": config.genrank_site(snapshot.language),
        "config_demo_cat": config.genrank_category_url("places-travel-beaches", snapshot.language),
        "config_demo_week": config.genrank_week_category_url(latest_week, "places-travel-beaches", snapshot.language),
        "close_threshold": config.CLOSE_GAP_PCT,
        "min_questions": config.MIN_QUESTIONS_FOR_CLOSE,
        "min_brands": config.MIN_BRANDS_FOR_CLOSE,
    }


def _cat_ctx(d: CategoryDigest, digest: WeeklyDigest, site_url: str, latest_week: str,
             snapshot: SnapshotData, by_key: dict, sig, spark_svg: str) -> dict:
    ctx = _base_ctx(site_url, latest_week, snapshot)
    ctx.update(
        cat=d,
        digest=digest,
        by_key=by_key,
        sig=sig,
        spark_svg=Markup(spark_svg),
        genrank_category_url=config.genrank_category_url(d.key, snapshot.language),
        genrank_week_url=config.genrank_week_category_url(digest.week_start, d.key, snapshot.language),
        canonical_url=f"{site_url.rstrip('/')}/c/{d.key}/",
        og_image=f"{site_url.rstrip('/')}/cards/c/{d.key}.png",
        page_title=(
            f"{d.name} AI 추천 1위 — {d.current.leader_name}, {d.reign_weeks}주째 집권 | 1위의 임기"
            if d.current and d.current.leader_name else f"{d.name} | 1위의 임기"
        ),
        page_description=(
            f"{d.name} 분야에서 AI 6곳이 가장 많이 추천한 1위는 {d.current.leader_name}. "
            f"{d.reign_weeks}주째 1위를 지키는 중이고, 2위와 격차는 {pct(d.gap_pct)}. "
            f"왕좌 방어율 {pct(d.defense_rate, 0)} · 흔들림 신호 {sig.label}({sig.score:g}점). "
            f"측정 주 {digest.week_start} · 출처: GenRank.com"
            if d.current and d.current.leader_name else
            f"{d.name} 분야의 AI 추천 1위 기록. 측정 주 {digest.week_start} · 출처: GenRank.com"
        ),
    )
    return ctx


def _jsonld(obj: dict) -> str:
    return json.dumps(obj, ensure_ascii=False, indent=None)


def _change_flags(d: CategoryDigest) -> list[int]:
    tl = d.timeline
    out = [0]
    for i in range(1, len(tl)):
        a, b = tl[i - 1], tl[i]
        out.append(1 if (a.leader_id is not None and b.leader_id is not None
                         and a.leader_id != b.leader_id) else 0)
    return out


def build_watch_index(digest: WeeklyDigest, signals: dict, site_url: str, language: str) -> dict:
    """클라이언트 감시·검색·비교 도구가 읽는 561개 분야 요약 인덱스."""
    rows = []
    for d in digest.categories:
        s = signals[d.key]
        cur = d.current
        rows.append({
            "key": d.key,
            "name": d.name,
            "leader": cur.leader_name if cur else None,
            "leader_slug": cur.leader_slug if cur else None,
            "runner": cur.runner_up_name if cur else None,
            "reign": d.reign_weeks,
            "open_start": bool(d.reign_open_start),
            "gap": round(d.gap_pct, 4) if d.gap_pct is not None else None,
            "defense": round(d.defense_rate, 1) if d.defense_rate is not None else None,
            "changed": bool(d.changed_this_week),
            "prev": d.previous_ruler_name,
            "prev_reign": d.previous_ruler_reign,
            "pressure": s.score,
            "level": s.level,
            "label": s.label,
            "rate": s.rate,
            "n": s.n,
            "weeks": [wp.week_start for wp in d.timeline],
            "series": [round(wp.gap_pct, 3) if wp.gap_pct is not None else None for wp in d.timeline],
            "changes": _change_flags(d),
            "url": f"{site_url.rstrip('/')}/c/{d.key}/",
            "genrank": config.genrank_category_url(d.key, language),
            "genrank_week": config.genrank_week_category_url(digest.week_start, d.key, language),
        })
    return {
        "schema": 1,
        "source": "GenRank.com",
        "week_start": digest.week_start,
        "week_label": signal.week_label(digest.week_start),
        "weeks": [wp.week_start for wp in (digest.categories[0].timeline if digest.categories else [])],
        "site_url": site_url.rstrip("/"),
        "categories": rows,
    }


def build_site(
    snapshot: SnapshotData,
    *,
    dist_dir: Path | None = None,
    site_url: str | None = None,
    generate_cards: bool = True,
    generate_category_cards: bool = True,
    clean: bool = True,
) -> dict:
    dist = Path(dist_dir or config.DIST_DIR)
    site_url = (site_url or config.SITE_URL).rstrip("/")
    if clean and dist.exists():
        shutil.rmtree(dist)
    dist.mkdir(parents=True, exist_ok=True)

    # 정적 자산 복사
    if config.STATIC_DIR.exists():
        shutil.copytree(config.STATIC_DIR, dist / "static", dirs_exist_ok=True)

    env = make_env(snapshot.language)
    latest = snapshot.week_start

    # 주별 다이제스트 (아카이브까지)
    weeks = analyze.weeks_with_data(snapshot)
    if latest not in weeks:
        weeks = weeks + [latest]
    digests: dict[str, WeeklyDigest] = {w: analyze.build_weekly_digest(snapshot, week=w) for w in weeks}
    digest = digests.get(latest) or analyze.build_weekly_digest(snapshot)
    latest = digest.week_start

    base = _base_ctx(site_url, latest, snapshot)
    by_key = {d.key: d for d in digest.categories}

    # ---------- 신호(Who Holds Next?) ----------
    sig_model = signal.backtest(digest.categories)
    signals = {d.key: signal.signal_for(d, sig_model) for d in digest.categories}
    sig_counts = {k: 0 for k, _ in signal.LEVELS}
    for s in signals.values():
        sig_counts[s.level] += 1
    with_current = [d for d in digest.categories if d.has_current]
    next_rows = sorted(
        ((d, signals[d.key]) for d in with_current),
        key=lambda t: (-t[1].score, t[0].gap_pct if t[0].gap_pct is not None else 999, t[0].name),
    )
    next_top = next_rows[:12]
    base.update(
        signal_model=sig_model,
        sig_counts=sig_counts,
        next_top=next_top,
        sig_levels=signal.LEVELS,
    )

    # ---------- 홈 ----------
    home_tpl = env.get_template("index.html")
    home_html = home_tpl.render(
        **base,
        digest=digest,
        page_title=f"이번 주 왕좌 교체 {len(digest.changed)}곳 — {digest.week_start} 주 | 1위의 임기",
        page_description=(
            f"{digest.week_start} 주 GenRank.com 한국어 지수 {digest.with_current}개 분야에서 "
            f"1위가 바뀐 곳은 {len(digest.changed)}곳. 왕좌 방어율 {pct(digest.defense_rate)}. "
            "내 분야 왕좌 감시(.ics 주간 알림)·흔들리는 왕좌 판정기·명예의 전당·박빙의 왕좌. 출처: GenRank.com"
        ),
        canonical_url=f"{site_url}/",
        og_image=f"{site_url}/cards/week-{latest}.png",
        is_home=True,
        weeks=weeks,
    )
    _write(dist / "index.html", home_html)

    # ---------- 분야 페이지 561 ----------
    cat_tpl = env.get_template("category.html")
    cat_summaries: list[dict] = []
    for d in digest.categories:
        s = signals[d.key]
        spark = signal.gap_trend_svg(
            d.timeline, title=f"{d.name} 1·2위 격차 추세",
        )
        ctx = _cat_ctx(d, digest, site_url, latest, snapshot, by_key, s, spark)
        ctx["signal_model"] = sig_model
        html_text = cat_tpl.render(**ctx, is_home=False, weeks=weeks)
        _write(dist / "c" / d.key / "index.html", html_text)
        cat_summaries.append({
            "key": d.key, "name": d.name, "level": d.level, "parent_key": d.parent_key,
            "ancestors": d.ancestors, "is_leaf": d.is_leaf,
            "leader": d.current.leader_name if d.current else None,
            "reign": d.reign_weeks, "gap": d.gap_pct, "defense": d.defense_rate,
            "changed": d.changed_this_week, "signal": s.label, "pressure": s.score,
        })

    # ---------- 분야 전체 목록 ----------
    tree: dict[str, list[CategoryDigest]] = {}
    for d in digest.categories:
        top = d.ancestors[0] if d.ancestors else d.key
        tree.setdefault(top, []).append(d)
    for items in tree.values():
        items.sort(key=lambda c: (len(c.ancestors), c.name))
    cats_index_tpl = env.get_template("categories.html")
    _write(dist / "categories" / "index.html", cats_index_tpl.render(
        **base, digest=digest, tree=tree, by_key=by_key, signals=signals,
        page_title="분야 전체 목록 — 561개 분야의 1위와 임기 | 1위의 임기",
        page_description="GenRank.com 한국어 지수 561개 분야의 이번 주 1위와 임기(연속 집권 주 수)를 한눈에. 분야별 GenRank.com 원문 링크. 출처: GenRank.com",
        canonical_url=f"{site_url}/categories/",
        og_image=f"{site_url}/cards/week-{latest}.png",
        is_home=False, weeks=weeks,
    ))

    # ---------- 명예의 전당 ----------
    hof_tpl = env.get_template("hall_of_fame.html")
    all_time = analyze.all_time_longest(digest.categories, limit=20)
    from collections import Counter
    reign_hist = sorted(Counter(c.reign_weeks for c in digest.categories if c.has_current).items())
    max_reign = max((w for w, _ in reign_hist), default=0)
    _write(dist / "hall-of-fame" / "index.html", hof_tpl.render(
        **base, digest=digest, all_time=all_time, reign_hist=reign_hist, max_reign=max_reign,
        page_title="최장 집권 1위 — 명예의 전당 | 1위의 임기",
        page_description=(
            f"{digest.week_start} 주 기준, GenRank.com 561개 분야에서 가장 오래 1위를 지킨 브랜드. "
            f"최장은 {digest.hall_of_fame[0].current.leader_name if digest.hall_of_fame else '-'} "
            f"{digest.hall_of_fame[0].reign_weeks if digest.hall_of_fame else 0}주. 출처: GenRank.com"
        ),
        canonical_url=f"{site_url}/hall-of-fame/",
        og_image=f"{site_url}/cards/hof-{latest}.png",
        is_home=False, weeks=weeks,
    ))

    # ---------- 박빙의 왕좌(접전) ----------
    close_tpl = env.get_template("close_races.html")
    _write(dist / "close-races" / "index.html", close_tpl.render(
        **base, digest=digest, close_races=digest.close_races[:60],
        page_title="박빙의 왕좌 — 1·2위 격차가 가장 작은 분야 | 1위의 임기",
        page_description=(
            "GenRank.com 한국어 지수에서 1위와 2위의 점수 격차가 가장 작은 분야. "
            "한 끗 차이로 지켜진 왕좌와 빼앗긴 왕좌. 출처: GenRank.com"
        ),
        canonical_url=f"{site_url}/close-races/",
        og_image=f"{site_url}/cards/week-{latest}.png",
        is_home=False, weeks=weeks,
    ))

    # ---------- Who Holds Next? — 전체 판정 ----------
    next_tpl = env.get_template("next.html")
    _write(dist / "next" / "index.html", next_tpl.render(
        **base, digest=digest, rows=next_rows,
        page_title="다음 주 흔들리는 왕좌 — Who Holds Next? 판정기 | 1위의 임기",
        page_description=(
            f"GenRank.com 561개 분야의 임기·방어율·1·2위 격차·최근 교체를 합산한 흔들림 점수로 "
            f"다음 주에 1위가 바뀔 가능성을 가늠한다. 과거 전이 {sig_model['total']:,}건 백테스트 기준. "
            "출처: GenRank.com"
        ),
        canonical_url=f"{site_url}/next/",
        og_image=f"{site_url}/cards/week-{latest}.png",
        is_home=False, weeks=weeks,
    ))

    # ---------- 소개/방법론 ----------
    about_tpl = env.get_template("about.html")
    _write(dist / "about" / "index.html", about_tpl.render(
        **base, digest=digest,
        page_title="방법론과 출처 — 1위의 임기",
        page_description="「1위의 임기」가 쓰는 데이터(GenRank.com API v2), 임기·방어율·교체·접전도·흔들림 신호 계산 방법, 출처 표기, 감시 도구.",
        canonical_url=f"{site_url}/about/",
        og_image=f"{site_url}/cards/week-{latest}.png",
        is_home=False, weeks=weeks,
    ))

    # ---------- 주간 리포트 아카이브 ----------
    report_tpl = env.get_template("report_week.html")
    archive_rows = []
    for i, w in enumerate(weeks):
        d = digests[w]
        prev_w = weeks[i - 1] if i > 0 else None
        next_w = weeks[i + 1] if i + 1 < len(weeks) else None
        is_latest = (w == latest)
        canonical = f"{site_url}/" if is_latest else f"{site_url}/report/{w}/"
        d.previous_week = prev_w
        if d.transition_total == 0:
            r_title = f"{w} 주 기록의 첫 주 — 왕좌 기준선 | 1위의 임기"
            r_desc = f"{w} 주, GenRank.com 한국어 지수 {d.with_current}개 분야의 1위를 처음 기록한 기준선. 출처: GenRank.com"
        else:
            r_title = f"{w} 주 왕좌 교체 {len(d.changed)}곳 — 주간 리포트 | 1위의 임기"
            r_desc = (f"{w} 주 GenRank.com 한국어 지수에서 1위가 바뀐 곳 {len(d.changed)}곳, "
                      f"왕좌 방어율 {pct(d.defense_rate)}. 출처: GenRank.com")
        _write(dist / "report" / w / "index.html", report_tpl.render(
            **base, digest=d, prev_week=prev_w, next_week=next_w,
            page_title=r_title,
            page_description=r_desc,
            canonical_url=canonical,
            og_image=f"{site_url}/cards/week-{w}.png",
            is_home=False, weeks=weeks,
        ))
        archive_rows.append({"week": w, "changed": len(d.changed), "defense_rate": d.defense_rate,
                             "with_current": d.with_current, "is_latest": is_latest})

    archive_tpl = env.get_template("reports.html")
    _write(dist / "report" / "index.html", archive_tpl.render(
        **base, digest=digest, rows=list(reversed(archive_rows)),
        page_title="주간 리포트 아카이브 — 매주 바뀌는 왕좌 | 1위의 임기",
        page_description="GenRank.com 한국어 지수의 매주 왕좌 교체 기록 아카이브. 출처: GenRank.com",
        canonical_url=f"{site_url}/report/",
        og_image=f"{site_url}/cards/week-{latest}.png",
        is_home=False, weeks=weeks,
    ))

    # ---------- 404 ----------
    tpl404 = env.get_template("404.html")
    _write(dist / "404.html", tpl404.render(
        **base, digest=digest,
        page_title="404 — 페이지를 찾지 못했습니다 | 1위의 임기",
        page_description="요청한 페이지가 없습니다. 561개 분야 목록·내 분야 왕좌 감시·흔들리는 왕좌 판정기로 이동하세요.",
        canonical_url=f"{site_url}/404.html",
        og_image=f"{site_url}/cards/week-{latest}.png",
        is_home=False, weeks=weeks,
    ))

    # ---------- 클라이언트 인덱스 JSON ----------
    watch_index = build_watch_index(digest, signals, site_url, snapshot.language)
    index_path = dist / "data" / "index.json"
    index_path.parent.mkdir(parents=True, exist_ok=True)
    index_path.write_text(
        json.dumps(watch_index, ensure_ascii=False, separators=(",", ":")),
        encoding="utf-8",
    )

    # ---------- 카드 이미지 ----------
    cards_made = 0
    if generate_cards:
        cards.make_weekly_card(digest, dist / "cards" / f"week-{latest}.png")
        cards.make_hof_card(digest, dist / "cards" / f"hof-{latest}.png")
        cards_made += 2
        if generate_category_cards:
            for d in digest.categories:
                cards.make_category_card(d, dist / "cards" / "c" / f"{d.key}.png")
                cards_made += 1

    # ---------- sitemap / robots ----------
    urls: list[tuple[str, str | None]] = [(f"{site_url}/", latest)]
    urls.append((f"{site_url}/hall-of-fame/", latest))
    urls.append((f"{site_url}/close-races/", latest))
    urls.append((f"{site_url}/next/", latest))
    urls.append((f"{site_url}/categories/", latest))
    urls.append((f"{site_url}/report/", latest))
    for w in weeks:
        if w != latest:
            urls.append((f"{site_url}/report/{w}/", w))
    urls.append((f"{site_url}/about/", latest))
    for d in digest.categories:
        urls.append((f"{site_url}/c/{d.key}/", latest))
    sm = ['<?xml version="1.0" encoding="UTF-8"?>', '<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">']
    for u, w in urls:
        sm.append(f"  <url><loc>{html.escape(u)}</loc><lastmod>{w}</lastmod></url>")
    sm.append("</urlset>")
    _write(dist / "sitemap.xml", "\n".join(sm))
    _write(dist / "robots.txt", f"User-agent: *\nAllow: /\nSitemap: {site_url}/sitemap.xml\n")

    pages = 1 + len(digest.categories) + 5 + len(weeks) + 1 + 1   # 홈 + 분야 + (목록4·소개·리포트?) + 주간 + next + 404
    # 실제 HTML 파일 수로 센다(디렉터리 인덱스 포함).
    html_files = list(dist.rglob("*.html"))
    return {
        "dist": str(dist),
        "pages": len(html_files),
        "categories": len(digest.categories),
        "weeks": weeks,
        "cards": cards_made,
        "urls": len(urls),
        "signal_model": sig_model,
        "signal_counts": sig_counts,
        "index_bytes": index_path.stat().st_size,
    }
