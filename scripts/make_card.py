#!/usr/bin/env python3
"""공유 카드 이미지 한 장 만들기.

    python3 scripts/make_card.py weekly   --out out/week.png
    python3 scripts/make_card.py category services-health-dental --out out/dental.png
    python3 scripts/make_card.py hof      --out out/hof.png
    ... --portrait   (1080×1350 세로 카드, X·스레드용)

스냅샷은 최신 실제 스냅샷(data/snapshots/ko/…)을 쓰고, 없거나 --mock 이면 mock 을 쓴다.
"""
from __future__ import annotations

import argparse
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from genrank import adapter, analyze, cards, config, mock  # noqa: E402


def _load(args):
    if args.snapshot_dir:
        return adapter.load_snapshot(Path(args.snapshot_dir))
    base = config.DATA_DIR / "snapshots" / args.language
    if not args.mock and base.exists():
        cands = sorted(d for d in base.iterdir() if (d / "manifest.json").exists())
        if cands:
            return adapter.load_snapshot(cands[-1])
    raw = mock.build_raw_payloads(n_categories=48, weeks=10)
    return adapter.snapshot_from_payloads(
        language=args.language, week_start=raw["week_start"],
        categories_body=raw["categories"], histories=raw["histories"],
        runs_body=raw["runs"], source="mock",
    )


def main() -> int:
    p = argparse.ArgumentParser(description="「1위의 임기」 공유 카드 이미지 생성")
    p.add_argument("kind", choices=["weekly", "category", "hof"])
    p.add_argument("key", nargs="?", help="category 카드의 분야 key")
    p.add_argument("--out", required=True)
    p.add_argument("--portrait", action="store_true")
    p.add_argument("--mock", action="store_true")
    p.add_argument("--snapshot-dir", default=None)
    p.add_argument("--language", default=config.LANGUAGE)
    args = p.parse_args()

    snap = _load(args)
    digest = analyze.build_weekly_digest(snap)
    size = config.CARD_PORTRAIT_SIZE if args.portrait else config.CARD_OG_SIZE
    out = Path(args.out)

    if args.kind == "weekly":
        cards.make_weekly_card(digest, out, size=size)
    elif args.kind == "hof":
        cards.make_hof_card(digest, out, size=size)
    else:
        if not args.key:
            p.error("category 카드에는 분야 key 가 필요합니다")
        cat = next((c for c in digest.categories if c.key == args.key), None)
        if not cat:
            p.error(f"분야를 찾지 못했습니다: {args.key}")
        cards.make_category_card(cat, out, size=size)
    print(f"✓ {out}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
