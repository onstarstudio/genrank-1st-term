"""「이번 주 왕좌 뉴스」·전이별 백테스트 테스트 — 모든 수치가 스냅샷에서 계산되는지."""
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from genrank import adapter, analyze, mock, newsroom, signal  # noqa: E402


class NewsroomTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        raw = mock.build_raw_payloads(n_categories=48, weeks=10)
        cls.snapshot = adapter.snapshot_from_payloads(
            language="ko", week_start=raw["week_start"], categories_body=raw["categories"],
            histories=raw["histories"], runs_body=raw["runs"], source="mock",
        )
        cls.digest = analyze.build_weekly_digest(cls.snapshot)
        cls.model = signal.backtest(cls.digest.categories)
        cls.transitions = signal.backtest_by_transition(cls.digest.categories)
        cls.news = newsroom.build_newsroom(cls.digest, cls.model, cls.transitions)
        cls.by_id = {f["id"]: f for f in cls.news["facts"]}

    def test_fact_ids_and_shape(self):
        ids = [f["id"] for f in self.news["facts"]]
        self.assertEqual(ids, ["longest", "dethroned", "debut", "closest",
                               "churn", "steady", "swing", "backtest"])
        for f in self.news["facts"]:
            for field in ("kicker", "stat", "headline", "dek", "calc"):
                self.assertTrue(str(f.get(field, "")).strip(), f"{f['id']}.{field}")
            self.assertNotIn("{{", f["headline"] + f["dek"] + f["calc"])

    def test_deterministic(self):
        again = newsroom.build_newsroom(self.digest, self.model, self.transitions)
        self.assertEqual(again, self.news)

    def test_transition_backtest_matches_totals(self):
        self.assertEqual(sum(t["n"] for t in self.transitions), self.model["total"])
        self.assertEqual(sum(t["flips"] for t in self.transitions), self.model["flips"])
        self.assertEqual(self.transitions[-1]["to"], self.digest.week_start)
        for t in self.transitions:
            self.assertEqual(sum(t["levels"][k]["n"] for k, _ in signal.LEVELS), t["n"])
            self.assertEqual(sum(t["levels"][k]["flips"] for k, _ in signal.LEVELS), t["flips"])
            if t["n"]:
                self.assertEqual(t["rate"], round(t["flips"] / t["n"] * 100.0, 1))

    def test_backtest_fact_uses_model_numbers(self):
        f = self.by_id["backtest"]
        hot = self.model["levels"]["hot"]
        calm = self.model["levels"]["calm"]
        self.assertEqual(f["stat"], f"{hot['rate']}%")
        self.assertIn(f"{self.model['total']:,}", f["dek"])
        self.assertEqual(len(f["rows"]), 3)
        self.assertEqual([r["level"] for r in f["rows"]], ["hot", "warn", "calm"])
        self.assertEqual(f["rows"][0]["value"], f"{hot['rate']}%")
        self.assertEqual(f["rows"][2]["value"], f"{calm['rate']}%")
        last = self.transitions[-1]["levels"]["hot"]
        self.assertIn(f"{last['n']}곳 중 {last['flips']}곳({last['rate']}%)", f["dek"])

    def test_longest_fact_matches_hall_of_fame(self):
        top = self.digest.hall_of_fame[0]
        f = self.by_id["longest"]
        self.assertTrue(f["stat"].startswith(f"{top.reign_weeks}주"))
        self.assertIn(top.name, f["headline"])
        self.assertIn(top.current.leader_name, f["headline"])
        self.assertTrue(f["rows"])
        self.assertEqual(f["rows"][0]["key"], top.key)

    def test_dethroned_fact_matches_changed(self):
        f = self.by_id["dethroned"]
        top = max(self.digest.changed, key=lambda c: c.previous_ruler_reign)
        self.assertIn(top.name, f["headline"])
        self.assertIn(top.current.leader_name, f["headline"])
        # 이번 주 교체 분야만 등장
        changed_keys = {c.key for c in self.digest.changed}
        for r in f["rows"]:
            self.assertIn(r["key"], changed_keys)
        self.assertEqual(len(f["rows"]), min(5, len(self.digest.changed)))

    def test_closest_fact_uses_close_races(self):
        f = self.by_id["closest"]
        top = self.digest.close_races[0]
        self.assertIn(top.name, f["headline"])
        self.assertEqual(f["rows"][0]["key"], top.key)
        self.assertEqual(f["stat"], f"{top.gap_pct:.2f}%" if top.gap_pct < 1 else f"{top.gap_pct:.1f}%")

    def test_steady_fact_counts_leaf_categories(self):
        f = self.by_id["steady"]
        leaves = [c for c in self.digest.categories
                  if c.has_current and c.is_leaf and c.transitions > 0]
        steady = [c for c in leaves if c.defended == c.transitions]
        self.assertTrue(f["stat"].startswith(f"{len(steady)}"))
        self.assertIn(f"말단 분야 {len(leaves)}곳", f["stat_note"])

    def test_debut_rows_are_first_time_leaders(self):
        f = self.by_id["debut"]
        for r in f["rows"]:
            c = next(x for x in self.digest.categories if x.key == r["key"])
            lid = c.current.leader_id
            self.assertFalse(any(wp.leader_id == lid for wp in c.timeline[:-1]))
            self.assertTrue(c.changed_this_week)


if __name__ == "__main__":
    unittest.main()
