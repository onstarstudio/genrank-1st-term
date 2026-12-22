"""정적 사이트 빌더 — 561개 분야 SEO 페이지·주간 리포트·명예의 전당·접전 분야·카드·sitemap."""
from __future__ import annotations

import html
import json
import shutil
from datetime import datetime, timedelta, timezone
from pathlib import Path
from urllib.parse import quote

from jinja2 import Environment, FileSystemLoader, select_autoescape

from . import analyze, cards, config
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


def make_env() -> Environment:
    env = Environment(
        loader=FileSystemLoader(str(config.TEMPLATES_DIR)),
        autoescape=select_autoescape(["html", "xml"]),
        trim_blocks=True,
        lstrip_blocks=True,
    )
    env.filters.update(mmdd=mmdd, ymd=ymd, pct=pct, gap=gap_fmt, num=num, kst_time=kst_time, week_kr=week_kr)
    env.globals.update(
        site_name="1위의 임기",
        site_name_en="Who Holds #1?",
        tagline="AI 6곳이 바꾼 마음, 1위는 얼마나 오래 버티나",
        genrank_site=config.genrank_site(),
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
            "tagline": "AI 6곳이 바꾼 마음, 1위는 얼마나 오래 버티나",
        },
        "latest_week": latest_week,
        "snapshot": snapshot,
        "genrank_home": config.genrank_site(snapshot.language),
        "close_threshold": config.CLOSE_GAP_PCT,
        "min_questions": config.MIN_QUESTIONS_FOR_CLOSE,
        "min_brands": config.MIN_BRANDS_FOR_CLOSE,
    }


def _cat_ctx(d: CategoryDigest, digest: WeeklyDigest, site_url: str, latest_week: str, snapshot: SnapshotData, by_key: dict) -> dict:
    ctx = _base_ctx(site_url, latest_week, snapshot)
    ctx.update(
        cat=d,
        digest=digest,
        by_key=by_key,
        genrank_category_url=config.genrank_category_url(d.key, snapshot.language),
        canonical_url=f"{site_url.rstrip('/')}/c/{d.key}/",
        og_image=f"{site_url.rstrip('/')}/cards/c/{d.key}.png",
        page_title=(
            f"{d.name} AI 추천 1위 — {d.current.leader_name}, {d.reign_weeks}주째 집권 | 1위의 임기"
            if d.current and d.current.leader_name else f"{d.name} | 1위의 임기"
        ),
        page_description=(
            f"{d.name} 분야에서 AI 6곳이 가장 많이 추천한 1위는 {d.current.leader_name}. "
            f"{d.reign_weeks}주째 1위를 지키는 중이고, 2위와 격차는 {pct(d.gap_pct)}. "
            f"왕좌 방어율 {pct(d.defense_rate, 0)}. 측정 주 {digest.week_start} · 출처: GenRank.com"
            if d.current and d.current.leader_name else
            f"{d.name} 분야의 AI 추천 1위 기록. 측정 주 {digest.week_start} · 출처: GenRank.com"
        ),
    )
    return ctx


def _jsonld(obj: dict) -> str:
    return json.dumps(obj, ensure_ascii=False, indent=None)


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

    env = make_env()
    site_url = (site_url or config.SITE_URL).rstrip("/")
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

    # ---------- 홈 ----------
    home_tpl = env.get_template("index.html")
    home_html = home_tpl.render(
        **base,
        digest=digest,
        page_title=f"이번 주 왕좌 교체 {len(digest.changed)}곳 — {digest.week_start} 주 | 1위의 임기",
        page_description=(
            f"{digest.week_start} 주 GenRank.com 한국어 지수 {digest.with_current}개 분야에서 "
            f"1위가 바뀐 곳은 {len(digest.changed)}곳. 왕좌 방어율 {pct(digest.defense_rate)}. "
            "1위의 임기·명예의 전당·박빙의 왕좌. 출처: GenRank.com"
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
        ctx = _cat_ctx(d, digest, site_url, latest, snapshot, by_key)
        html_text = cat_tpl.render(**ctx, is_home=False, weeks=weeks)
        _write(dist / "c" / d.key / "index.html", html_text)
        cat_summaries.append({
            "key": d.key, "name": d.name, "level": d.level, "parent_key": d.parent_key,
            "ancestors": d.ancestors, "is_leaf": d.is_leaf,
            "leader": d.current.leader_name if d.current else None,
            "reign": d.reign_weeks, "gap": d.gap_pct, "defense": d.defense_rate,
            "changed": d.changed_this_week,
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
        **base, digest=digest, tree=tree, by_key=by_key,
        page_title="분야 전체 목록 — 561개 분야의 1위와 임기 | 1위의 임기",
        page_description="GenRank.com 한국어 지수 561개 분야의 이번 주 1위와 임기(연속 집권 주 수)를 한눈에. 출처: GenRank.com",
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
        page_title=f"최장 집권 1위 — 명예의 전당 | 1위의 임기",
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

    # ---------- 소개/방법론 ----------
    about_tpl = env.get_template("about.html")
    _write(dist / "about" / "index.html", about_tpl.render(
        **base, digest=digest,
        page_title="방법론과 출처 — 1위의 임기",
        page_description="「1위의 임기」가 쓰는 데이터(GenRank.com API v2), 임기·방어율·교체·접전도 계산 방법, 출처 표기.",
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

    return {
        "dist": str(dist),
        "pages": 1 + len(digest.categories) + 5 + len(weeks) + len(weeks) + 1,
        "categories": len(digest.categories),
        "weeks": weeks,
        "cards": cards_made,
        "urls": len(urls),
    }
