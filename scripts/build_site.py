#!/usr/bin/env python3
"""스냅샷 → 정적 사이트(dist/) 빌드.

사용:
    python3 scripts/build_site.py                       # 최신 실제 스냅샷 → dist/
    python3 scripts/build_site.py --mock                # mock 스냅샷 → dist-mock/
    python3 scripts/build_site.py --snapshot-dir data/snapshots/ko/2026-12-20
    python3 scripts/build_site.py --site-url https://내주소 --no-category-cards
"""
from __future__ import annotations

import argparse
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from genrank import adapter, config, mock, site  # noqa: E402


def find_latest_snapshot(language: str, data_dir: Path) -> Path | None:
    base = Path(data_dir) / "snapshots" / language
    if not base.exists():
        return None
    candidates = []
    for d in base.iterdir():
        m = d / "manifest.json"
        if m.exists() and (d / "histories").exists():
            try:
                import json
                man = json.loads(m.read_text(encoding="utf-8"))
            except ValueError:
                continue
            candidates.append((man.get("week_start") or d.name, man.get("complete", False), d))
    if not candidates:
        return None
    candidates.sort(key=lambda t: (t[1], t[0]))
    return candidates[-1][2]


def main() -> int:
    p = argparse.ArgumentParser(description="「1위의 임기」 정적 사이트 빌드")
    p.add_argument("--language", default=config.LANGUAGE, choices=["ko", "en", "ja"])
    p.add_argument("--data-dir", default=str(config.DATA_DIR))
    p.add_argument("--snapshot-dir", default=None)
    p.add_argument("--out", default=None)
    p.add_argument("--site-url", default=None)
    p.add_argument("--mock", action="store_true")
    p.add_argument("--no-cards", action="store_true")
    p.add_argument("--no-category-cards", action="store_true")
    p.add_argument("--no-clean", action="store_true")
    args = p.parse_args()

    t0 = time.time()
    if args.mock:
        raw = mock.build_raw_payloads(n_categories=48, weeks=10)
        snapshot = adapter.snapshot_from_payloads(
            language=args.language, week_start=raw["week_start"],
            categories_body=raw["categories"], histories=raw["histories"],
            runs_body=raw["runs"], source="mock",
        )
        out = Path(args.out) if args.out else config.ROOT / "dist-mock"
    else:
        snap_dir = Path(args.snapshot_dir) if args.snapshot_dir else find_latest_snapshot(args.language, Path(args.data_dir))
        if not snap_dir:
            print("✗ 스냅샷이 없습니다. 먼저 scripts/fetch_snapshot.py 를 실행하거나 --mock 을 붙이세요.")
            return 1
        snapshot = adapter.load_snapshot(snap_dir)
        out = Path(args.out) if args.out else config.DIST_DIR

    result = site.build_site(
        snapshot,
        dist_dir=out,
        site_url=args.site_url or config.SITE_URL,
        generate_cards=not args.no_cards,
        generate_category_cards=not args.no_category_cards,
        clean=not args.no_clean,
    )
    print(f"✓ {result['dist']} · 페이지 {result['pages']} · 분야 {result['categories']} · "
          f"카드 {result['cards']} · 회차 {len(result['weeks'])}주 · sitemap URL {result['urls']} · {time.time()-t0:.1f}s")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
