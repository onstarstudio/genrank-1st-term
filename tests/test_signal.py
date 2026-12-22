"""흔들리는 왕좌 신호(genrank.signal) 테스트."""
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from genrank import adapter, analyze, mock, signal  # noqa: E402


def _mock_snapshot(n=48, weeks=10):
    raw = mock.build_raw_payloads(n_categories=n, weeks=weeks)
    return adapter.snapshot_from_payloads(
        language="ko", week_start=raw["week_start"], categories_body=raw["categories"],
        histories=raw["histories"], runs_body=raw["runs"], source="mock",
    )


class WeekLabelTest(unittest.TestCase):
    def test_known_labels_match_genrank_edition_urls(self):
        # GenRank.com 실제 에디션 URL 에서 확인한 값(2026-12-22 검증)
        self.assertEqual(signal.week_label("2026-12-20"), "2026-52")
        self.assertEqual(signal.week_label("2026-12-13"), "2026-51")
        self.assertEqual(signal.week_label("2026-10-25"), "2026-44")
        self.assertEqual(signal.week_label("2026-11-01"), "2026-45")

    def test_bad_input(self):
        self.assertEqual(signal.week_label(None), "-")
        self.assertEqual(signal.week_label("not-a-date"), "-")


class PressureTest(unittest.TestCase):
    def test_gap_defense_reign_direction(self):
        # 격차가 작을수록, 방어율이 낮을수록, 새 왕(임기 짧을수록)일수록 점수가 높다
        self.assertGreater(signal.pressure(0.1, 50, 1), signal.pressure(20.0, 50, 1))
        self.assertGreater(signal.pressure(5.0, 20, 3), signal.pressure(5.0, 90, 3))
        self.assertGreater(signal.pressure(5.0, 50, 1), signal.pressure(5.0, 50, 5))
        self.assertGreater(signal.pressure(5.0, 50, 2), signal.pressure(5.0, 50, 3))

    def test_bounds(self):
        self.assertEqual(signal.pressure(0.0, 0.0, 1), 90.0)
        self.assertEqual(signal.pressure(100.0, 100.0, 8), 0.0)
        self.assertLessEqual(signal.pressure(0.0, 0.0, 0), 100.0)

    def test_level_thresholds(self):
        self.assertEqual(signal.level_for(55.0), "hot")
        self.assertEqual(signal.level_for(54.9), "warn")
        self.assertEqual(signal.level_for(32.0), "warn")
        self.assertEqual(signal.level_for(31.9), "calm")


class BacktestTest(unittest.TestCase):
    def setUp(self):
        self.snap = _mock_snapshot()
        self.digest = analyze.build_weekly_digest(self.snap)
        self.model = signal.backtest(self.digest.categories)

    def test_counts_add_up(self):
        m = self.model
        self.assertGreater(m["total"], 0)
        self.assertEqual(sum(v["n"] for v in m["levels"].values()), m["total"])
        self.assertEqual(sum(v["flips"] for v in m["levels"].values()), m["flips"])
        for v in m["levels"].values():
            self.assertIsNotNone(v["rate"])
            self.assertGreaterEqual(v["rate"], 0.0)
            self.assertLessEqual(v["rate"], 100.0)
        self.assertAlmostEqual(m["rate"], m["flips"] / m["total"] * 100.0, places=1)

    def test_signal_for_uses_backtest_rate(self):
        for c in self.digest.categories[:10]:
            s = signal.signal_for(c, self.model)
            self.assertIn(s.level, {"hot", "warn", "calm"})
            self.assertEqual(s.rate, self.model["levels"][s.level]["rate"])
            self.assertEqual(s.n, self.model["levels"][s.level]["n"])
            self.assertEqual(s.label, signal.LEVEL_LABEL[s.level])

    def test_no_history_category_is_calm(self):
        snap = _mock_snapshot(n=8, weeks=10)
        dg = analyze.build_weekly_digest(snap)
        m = signal.backtest(dg.categories)
        for c in dg.categories:
            if not c.has_current:
                self.assertEqual(signal.signal_for(c, m).level, "calm")


class SparklineTest(unittest.TestCase):
    def test_svg_contains_polyline_and_points(self):
        snap = _mock_snapshot()
        c = analyze.build_weekly_digest(snap).categories[0]
        svg = signal.gap_trend_svg(c.timeline)
        self.assertTrue(svg.startswith("<svg"))
        self.assertIn("<polyline", svg)
        self.assertIn("aria-label", svg)
        self.assertNotIn("{{", svg)

    def test_too_few_points(self):
        self.assertIn("spark-empty", signal.gap_trend_svg([]))
        snap = _mock_snapshot(n=8, weeks=10)
        dg = analyze.build_weekly_digest(snap)
        self.assertIn("spark-empty", signal.gap_trend_svg(dg.categories[0].timeline[:1]))


if __name__ == "__main__":
    unittest.main()
