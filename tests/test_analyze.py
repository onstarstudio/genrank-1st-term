"""임기·교체·방어율·접전도 계산 테스트."""
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from genrank import adapter, analyze, mock  # noqa: E402

WEEKS = ["2026-11-22", "2026-11-29", "2026-12-06", "2026-12-13", "2026-12-20"]


def _category(key, name, points, *, version="7.2", questions=5, brands=20, parent=None):
    """points: [(week_idx, entity_idx, rank, score)] — 엔티티 id 는 f'{key}-e{n}'."""
    ent_ids = sorted({f"{key}-e{ei}" for _, ei, _, _ in points})
    entities = [{"id": e, "slug": e, "name": e.upper(), "current_rank": None} for e in ent_ids]
    return {
        "key": key, "name_ko": name, "name_en": key, "name_ja": None, "level": 2,
        "parent_key": parent, "questions": questions, "regional_questions": 0, "brands": brands,
        "leaders": [], "match": None,
    }, {
        "weeks": [{"week_start": WEEKS[i], "methodology_version": version} for i in range(len(WEEKS))],
        "entities": entities,
        "points": [
            {"week_start": WEEKS[i], "entity_id": f"{key}-e{ei}", "rank": rk, "score": sc}
            for i, ei, rk, sc in points
        ],
    }


def _snapshot(cats):
    """cats: [(raw_category, history)] → SnapshotData."""
    categories = {"total": len(cats), "categories": [c for c, _ in cats], "meta": {}}
    histories = {c["key"]: h for c, h in cats}
    runs = {"runs": [{
        "week_start": WEEKS[-1], "scope": "national", "language": "ko", "status": "completed",
        "completed_at": "2026-12-19T16:30:00+00:00", "methodology_version": "7.2",
    }]}
    return adapter.snapshot_from_payloads(
        language="ko", week_start=WEEKS[-1], categories_body=categories,
        histories=histories, runs_body=runs, source="test",
    )


class ReignTest(unittest.TestCase):
    def setUp(self):
        # A: 5주 내내 1위 → 임기 5, 열린 시작(open), 방어 4/4, 교체 없음
        a_raw, a_h = _category("a", "안정", [(i, 0, 1, 100 - i) for i in range(5)] +
                                    [(i, 1, 2, 60 - i) for i in range(5)])
        # B: 3주 X → 2주 Y (지난주에 교체) → 임기 2, 이번 주 교체 아님, 방어 2/4
        b_pts = [(0, 0, 1, 90), (1, 0, 1, 90), (2, 0, 1, 90), (3, 1, 1, 80), (4, 1, 1, 85)] + \
                [(i, 0 if i < 3 else 2, 2, 50) for i in range(5)]
        b_raw, b_h = _category("b", "교체됨", b_pts)
        # C: 4주 X → 이번 주 Z (교체) → previous_ruler_reign 4, changed_this_week
        c_pts = [(0, 0, 1, 70), (1, 0, 1, 70), (2, 0, 1, 70), (3, 0, 1, 70), (4, 1, 1, 65)] + \
                [(i, 0 if i < 4 else 2, 2, 60) for i in range(5)]
        c_raw, c_h = _category("c", "이번주교체", c_pts, questions=1, brands=5)
        # D: 2주만 보관(신규) → basic
        d_raw, d_h = _category("d", "신규", [(3, 0, 1, 50), (4, 0, 1, 55), (3, 1, 2, 40), (4, 1, 2, 45)])
        d_h["weeks"] = d_h["weeks"][-2:]
        d_h["entities"] = d_h["entities"]
        d_pts = [p for p in d_h["points"] if p["week_start"] in WEEKS[-2:]]
        d_h["points"] = d_pts
        self.snap = _snapshot([(a_raw, a_h), (b_raw, b_h), (c_raw, c_h), (d_raw, d_h)])
        self.digest = analyze.build_weekly_digest(self.snap)
        self.by = {c.key: c for c in self.digest.categories}

    def test_stable_reign(self):
        a = self.by["a"]
        self.assertEqual(a.reign_weeks, 5)
        self.assertTrue(a.reign_open_start)
        self.assertFalse(a.changed_this_week)
        self.assertEqual((a.defended, a.transitions), (4, 4))
        self.assertEqual(a.defense_rate, 100.0)
        self.assertEqual(a.longest_reign, 5)
        self.assertEqual(a.timeline[0].leader_name, "A-E0")

    def test_last_week_change_reign(self):
        b = self.by["b"]
        self.assertEqual(b.reign_weeks, 2)
        self.assertFalse(b.reign_open_start)
        self.assertFalse(b.changed_this_week)
        self.assertEqual((b.defended, b.transitions), (3, 4))   # 전이 4번 중 3번 방어(0→1, 1→2, 3→4)
        self.assertEqual(b.defense_rate, 75.0)
        self.assertEqual(b.longest_reign, 3)
        self.assertEqual(b.longest_reign_name, "B-E0")
        self.assertFalse(b.longest_reign_ongoing)

    def test_this_week_change(self):
        c = self.by["c"]
        self.assertTrue(c.changed_this_week)
        self.assertEqual(c.reign_weeks, 1)
        self.assertEqual(c.previous_ruler_name, "C-E0")
        self.assertEqual(c.previous_ruler_reign, 4)
        self.assertEqual((c.defended, c.transitions), (3, 4))
        self.assertEqual(c.longest_reign, 4)
        self.assertTrue(c.longest_reign_ongoing is False)

    def test_depth_mode_for_new_category(self):
        d = self.by["d"]
        self.assertEqual(d.depth.depth, 2)
        self.assertEqual(d.depth.mode, "basic")
        self.assertEqual(d.reign_weeks, 2)
        self.assertTrue(d.reign_open_start)

    def test_gap_pct(self):
        # C 최신 주: 1위 65, 2위 60 → (65-60)/65*100
        c = self.by["c"]
        self.assertAlmostEqual(c.gap_pct, (65 - 60) / 65 * 100.0, places=6)
        # A 최신 주: 1위 96(100-4), 2위 56(60-4)
        self.assertAlmostEqual(self.by["a"].gap_pct, (96 - 56) / 96 * 100.0, places=6)

    def test_weekly_aggregate(self):
        dg = self.digest
        self.assertEqual(dg.total, 4)
        self.assertEqual(dg.with_current, 4)
        self.assertEqual([c.key for c in dg.changed], ["c"])
        self.assertEqual(len(dg.defended_list), 3)  # a, b, d (d 는 prev 가 있다: basic 이라도)
        self.assertAlmostEqual(dg.defense_rate, 3 / 4 * 100.0, places=6)
        self.assertEqual(dg.depth_modes["basic"], 1)

    def test_close_races_filter(self):
        # C 는 questions=1, brands=5 → 접전 목록에서 제외(설정: 질문 2개 이상·브랜드 10개 이상)
        keys = [c.key for c in self.digest.close_races]
        self.assertNotIn("c", keys)
        self.assertIn("a", keys)

    def test_brand_aggregate(self):
        brands = self.digest.changed_brands()
        self.assertEqual(len(brands), 1)
        self.assertEqual(brands[0]["name"], "C-E1")
        self.assertEqual(len(brands[0]["categories"]), 1)
        fallen = self.digest.fallen_brands()
        self.assertEqual(fallen[0]["name"], "C-E0")
        self.assertEqual(fallen[0]["max_reign"], 4)

    def test_previous_week_digest_archive(self):
        prev = analyze.build_weekly_digest(self.snap, week="2026-12-13")
        # 12-13 주에는 B 가 교체된 주(3→4), C 는 아직 교체 전
        self.assertEqual([c.key for c in prev.changed], ["b"])
        self.assertEqual(prev.week_start, "2026-12-13")
        self.assertTrue(prev.previous_week is None or isinstance(prev.previous_week, str))


class MockSnapshotTest(unittest.TestCase):
    def test_mock_builds_and_analyzes(self):
        raw = mock.build_raw_payloads(n_categories=48, weeks=10)
        snap = adapter.snapshot_from_payloads(
            language="ko", week_start=raw["week_start"], categories_body=raw["categories"],
            histories=raw["histories"], runs_body=raw["runs"], source="mock",
        )
        self.assertEqual(len(snap.categories), 48)
        dg = analyze.build_weekly_digest(snap)
        self.assertEqual(dg.total, 48)
        self.assertEqual(dg.with_current, 48)
        self.assertGreater(len(dg.changed), 0)        # recent_change 시나리오
        self.assertGreater(len(dg.close_races), 0)    # close 시나리오
        self.assertEqual(dg.depth_modes.get("full"), 48)
        self.assertEqual(analyze.weeks_with_data(snap)[0], "2026-10-25")

    def test_mock_is_deterministic(self):
        a = mock.build_raw_payloads(n_categories=8, weeks=10, seed=1)
        b = mock.build_raw_payloads(n_categories=8, weeks=10, seed=1)
        self.assertEqual(a["histories"], b["histories"])


if __name__ == "__main__":
    unittest.main()
