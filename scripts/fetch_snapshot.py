#!/usr/bin/env python3
"""GenRank API v2 → 주간 스냅샷 수집 (재개 가능).

사용:
    export GENRANK_API_KEY=...          # 서버 환경변수에만 (저장소·코드에 적지 않는다)
    python3 scripts/fetch_snapshot.py                  # 이번 주 전체 수집(이어서 하기)
    python3 scripts/fetch_snapshot.py --limit 120      # 한 번에 120개까지만
    python3 scripts/fetch_snapshot.py --spacing 2.1    # 분당 30건 맞춤 호출 간격
    python3 scripts/fetch_snapshot.py --mock           # API 없이 mock 스냅샷 생성

수집 순서:
    1) GET /runs?language=ko&weeks=26  → 가장 최근 completed 국내 주(week_start) 확정
    2) GET /categories?language=ko&limit=1000 → 622개 카테고리 중 순위 있는 561개 추림
    3) GET /categories/{key}/history?language=ko&weeks=104&top=3  → 561회 (재개 가능)
    저장: data/snapshots/ko/{week_start}/{runs.json,categories.json,histories/{key}.json,manifest.json}

한도(대회 개발 트랙 키, 2027-01-19까지): 30/분, 1,000/일, 10,000/월.
일요일(KST)은 주간 측정일이라 10/분·100/일로 내려간다 → 수집은 월요일(KST)에 한다.
"""
from __future__ import annotations

import argparse
import json
import sys
import time
from collections import Counter
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from genrank import adapter, config, depth  # noqa: E402
from genrank.client import GenRankClient, GenRankError  # noqa: E402


def _load_json(p: Path) -> dict | None:
    if p.exists():
        try:
            return json.loads(p.read_text(encoding="utf-8"))
        except ValueError:
            return None
    return None


def summarize(snap_dir: Path) -> dict:
    """현재까지 받은 것만으로 manifest 를 다시 쓴다."""
    cats_body = _load_json(snap_dir / "categories.json") or {}
    ranked, _, _ = adapter.normalize_categories(cats_body)
    hist_dir = snap_dir / "histories"
    hist_files = sorted(hist_dir.glob("*.json")) if hist_dir.exists() else []

    modes: Counter[str] = Counter()
    depths: Counter[int] = Counter()
    weeks_union: set[str] = set()
    versions: Counter[str] = Counter()
    for f in hist_files:
        try:
            h = json.loads(f.read_text(encoding="utf-8"))
        except ValueError:
            continue
        info = depth.detect_depth(h, max_weeks=config.HISTORY_WEEKS)
        modes[info.mode] += 1
        depths[info.depth] += 1
        for w in info.comparable_weeks:
            weeks_union.add(w)
        for w in h.get("weeks") or []:
            v = w.get("methodology_version")
            if v:
                versions[v] += 1

    old = _load_json(snap_dir / "manifest.json") or {}
    manifest = {
        "schema": 1,
        "language": old.get("language", config.LANGUAGE),
        "week_start": old.get("week_start"),
        "previous_week": old.get("previous_week"),
        "methodology_version": old.get("methodology_version"),
        "completed_at": old.get("completed_at"),
        "fetched_at": adapter.utcnow_iso(),
        "first_fetched_at": old.get("first_fetched_at") or adapter.utcnow_iso(),
        "source": old.get("source", "api"),
        "category_total": len(cats_body.get("categories") or []),
        "categories_ranked": len(ranked),
        "histories_fetched": len(hist_files),
        "complete": len(hist_files) >= len(ranked) > 0,
        "depth_modes": dict(modes),
        "depth_histogram": {str(k): v for k, v in sorted(depths.items())},
        "comparable_weeks": sorted(weeks_union),
        "latest_methodology_counts": dict(versions.most_common(5)),
        "notes": old.get("notes", []),
    }
    adapter.save_snapshot_manifest(snap_dir / "manifest.json", manifest)
    return manifest


def fetch_real(args: argparse.Namespace) -> int:
    try:
        client = GenRankClient(min_interval=args.spacing, max_retries=args.max_retries)
    except GenRankError as exc:
        print(f"✗ {exc}")
        print("  → 서버 환경변수 GENRANK_API_KEY 를 넣고 다시 실행하세요. (저장소에는 절대 적지 않습니다)")
        return 2

    lang = args.language
    base = Path(args.data_dir) / "snapshots" / lang

    # 1) 어느 주를 수집할지: /runs
    runs_body = None
    week_start = args.week
    runs_file = None
    if not week_start:
        try:
            runs_body = adapter.fetch_runs(client, language=lang, weeks=26)
        except GenRankError as exc:
            print(f"✗ /runs 실패: {exc}")
            return 1
        run = adapter.latest_completed_national(runs_body, language=lang)
        if not run:
            print("✗ completed 상태인 국내 실행이 없습니다.")
            return 1
        week_start = run["week_start"]

    snap_dir = base / week_start
    snap_dir.mkdir(parents=True, exist_ok=True)
    runs_file = snap_dir / "runs.json"
    if runs_body is not None and (args.refresh or not runs_file.exists()):
        adapter.write_json(runs_file, runs_body)
    else:
        runs_body = _load_json(runs_file) or {}

    # 2) 카테고리
    cats_file = snap_dir / "categories.json"
    cats_body = None if (args.refresh or not cats_file.exists()) else _load_json(cats_file)
    if cats_body is None:
        try:
            cats_body = adapter.fetch_categories(client, language=lang, limit=1000)
        except GenRankError as exc:
            print(f"✗ /categories 실패: {exc}")
            return 1
        adapter.write_json(cats_file, cats_body)
        print(f"✓ categories: {len(cats_body.get('categories') or [])}개 (순위 있는 분야 "
              f"{sum(1 for c in cats_body.get('categories') or [] if (c.get('brands') or 0) > 0)}개)")

    ranked, _, _ = adapter.normalize_categories(cats_body)
    keys = [c["key"] for c in ranked]

    # 3) history (재개 가능)
    hist_dir = snap_dir / "histories"
    hist_dir.mkdir(parents=True, exist_ok=True)
    missing = [k for k in keys if args.refresh or not (hist_dir / f"{k}.json").exists()]
    todo = missing[: args.limit] if args.limit else missing
    print(f"week_start={week_start} · 순위 있는 분야 {len(keys)}개 · 남은 history {len(missing)}개 · 이번 실행 {len(todo)}개")

    fetched = 0
    failed: list[tuple[str, str]] = []
    t0 = time.time()
    for i, key in enumerate(todo, 1):
        try:
            h = adapter.fetch_history(client, key, language=lang, weeks=config.HISTORY_WEEKS, top=config.HISTORY_TOP)
            adapter.write_json(hist_dir / f"{key}.json", h)
            fetched += 1
        except GenRankError as exc:
            if exc.status == 429 and exc.code in ("QUOTA_EXCEEDED",):
                print(f"… 한도 소진({exc.code}). {fetched}개 받고 중단 — 다음 실행에서 이어서 받습니다.")
                break
            failed.append((key, str(exc)))
            print(f"  ! {key}: {exc}")
            if exc.status == 401:
                break
        if i % 25 == 0 or i == len(todo):
            q = client.last_quota or {}
            print(f"  [{i}/{len(todo)}] 받음 {fetched} · 남은 분 한도 {q.get('remaining_minute')} · "
                  f"오늘 남음 {q.get('quota_day_remaining')} · 월 남음 {q.get('quota_month_remaining')} "
                  f"({time.time()-t0:.0f}s)")

    # manifest: runs 정보(완료 시각·방법론 버전) 반영
    manifest_old = _load_json(snap_dir / "manifest.json") or {}
    manifest_old.update({"language": lang, "week_start": week_start, "source": "api"})
    if runs_body:
        same_week = [
            r for r in runs_body.get("runs", [])
            if r.get("week_start") == week_start and r.get("scope") == "national"
            and r.get("status") == "completed" and r.get("language") in (lang, None)
        ]
        same_week.sort(key=lambda r: r.get("completed_at") or "")
        if same_week:
            manifest_old["completed_at"] = same_week[-1].get("completed_at")
            manifest_old["methodology_version"] = same_week[-1].get("methodology_version")
    adapter.save_snapshot_manifest(snap_dir / "manifest.json", manifest_old)

    m = summarize(snap_dir)
    print(f"✓ {m['histories_fetched']}/{m['categories_ranked']} histories · complete={m['complete']} · "
          f"depth modes={m['depth_modes']} · depth hist={m['depth_histogram']}")
    print(f"  비교 가능 주: {m['comparable_weeks'][0] if m['comparable_weeks'] else '-'} ~ "
          f"{m['comparable_weeks'][-1] if m['comparable_weeks'] else '-'} "
          f"({len(m['comparable_weeks'])}주)")
    if failed:
        print(f"  실패 {len(failed)}건 (다시 실행하면 재시도)")
    return 0


def fetch_mock(args: argparse.Namespace) -> int:
    from genrank import mock
    lang = args.language
    snap = mock.build_raw_payloads(n_categories=args.mock_categories, weeks=args.mock_weeks)
    week_start = snap["week_start"]
    snap_dir = Path(args.mock_out) if args.mock_out else (config.FIXTURES_DIR / f"mock-{lang}-{week_start}")
    snap_dir.mkdir(parents=True, exist_ok=True)
    adapter.write_json(snap_dir / "runs.json", snap["runs"])
    adapter.write_json(snap_dir / "categories.json", snap["categories"])
    hdir = snap_dir / "histories"
    hdir.mkdir(exist_ok=True)
    for key, h in snap["histories"].items():
        adapter.write_json(hdir / f"{key}.json", h)
    adapter.save_snapshot_manifest(snap_dir / "manifest.json", {
        "schema": 1, "language": lang, "week_start": week_start,
        "previous_week": snap.get("previous_week"),
        "source": "mock", "fetched_at": adapter.utcnow_iso(),
        "category_total": len(snap["categories"]["categories"]),
        "categories_ranked": len(snap["histories"]),
        "histories_fetched": len(snap["histories"]),
        "complete": True,
    })
    summarize(snap_dir)
    print(f"✓ mock 스냅샷: {snap_dir} ({len(snap['histories'])}개 분야, {len(snap['weeks'])}주)")
    return 0


def main() -> int:
    p = argparse.ArgumentParser(description="GenRank API v2 주간 스냅샷 수집")
    p.add_argument("--language", default=config.LANGUAGE, choices=["ko", "en", "ja"])
    p.add_argument("--week", default=None, help="특정 week_start (기본: 최신 completed 주)")
    p.add_argument("--limit", type=int, default=0, help="이번 실행에서 받을 history 최대 개수 (0=전부)")
    p.add_argument("--spacing", type=float, default=config.DEFAULT_SPACING_SECONDS, help="호출 간격(초)")
    p.add_argument("--max-retries", type=int, default=3)
    p.add_argument("--refresh", action="store_true", help="캐시 무시하고 다시 받기")
    p.add_argument("--data-dir", default=str(config.DATA_DIR))
    p.add_argument("--mock", action="store_true", help="API 없이 mock 스냅샷 생성")
    p.add_argument("--mock-categories", type=int, default=48)
    p.add_argument("--mock-weeks", type=int, default=10)
    p.add_argument("--mock-out", default=None)
    args = p.parse_args()
    return fetch_mock(args) if args.mock else fetch_real(args)


if __name__ == "__main__":
    raise SystemExit(main())
