"""history 깊이 자동 감지 테스트."""
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from genrank import depth  # noqa: E402


def _hist(versions):
    """[(week_start, version), ...] → history 응답 모양."""
    return {"weeks": [{"week_start": w, "methodology_version": v} for w, v in versions]}


class EraTest(unittest.TestCase):
    def test_continuous_4_to_7(self):
        for v in ("4.0", "4.3", "5.1", "6.1", "6.2", "7.0", "7.2", "v7.2"):
            self.assertEqual(depth.era_of(v), "era-4-7", v)

    def test_later_major_is_new_era(self):
        self.assertEqual(depth.era_of("8.0"), "era-8")
        self.assertEqual(depth.era_of("3.9"), "era-3")
        self.assertNotEqual(depth.era_of("8.0"), depth.era_of("7.2"))

    def test_null_or_garbage(self):
        self.assertIsNone(depth.era_of(None))
        self.assertIsNone(depth.era_of(""))
        self.assertIsNone(depth.era_of("abc"))


class ModeTest(unittest.TestCase):
    def test_thresholds(self):
        self.assertEqual(depth.mode_for(4), "full")
        self.assertEqual(depth.mode_for(9), "full")
        self.assertEqual(depth.mode_for(3), "basic")
        self.assertEqual(depth.mode_for(2), "basic")
        self.assertEqual(depth.mode_for(1), "minimal")
        self.assertEqual(depth.mode_for(0), "none")


class DetectDepthTest(unittest.TestCase):
    def test_empty(self):
        d = depth.detect_depth({})
        self.assertEqual(d.mode, "none")
        self.assertEqual(d.depth, 0)
        self.assertIsNone(d.latest_week)
        self.assertIsNone(d.previous_week)

    def test_real_shape_ten_weeks_with_unversioned_first(self):
        """2026-12-20 기준 실제 응답 모양: 10주 보관, 첫 주(10-18)는 버전 null → 비교 가능 9주."""
        weeks = [
            ("2026-10-18", None), ("2026-10-25", "4.0"), ("2026-11-01", "4.2"), ("2026-11-08", "4.2"),
            ("2026-11-15", "4.3"), ("2026-11-22", "4.3"), ("2026-11-29", "4.3"),
            ("2026-12-06", "7.0"), ("2026-12-13", "7.1"), ("2026-12-20", "7.2"),
        ]
        d = depth.detect_depth(_hist(weeks))
        self.assertEqual(d.total_weeks, 10)
        self.assertEqual(d.depth, 9)
        self.assertEqual(d.mode, "full")
        self.assertEqual(d.latest_week, "2026-12-20")
        self.assertEqual(d.previous_week, "2026-12-13")
        self.assertEqual(d.unversioned_weeks, ("2026-10-18",))
        self.assertEqual(d.comparable_weeks[0], "2026-10-25")
        self.assertEqual(d.comparable_weeks[-1], "2026-12-20")
        self.assertFalse(d.truncated)
        self.assertTrue(any("methodology_version" in n for n in d.notes))

    def test_new_category_three_weeks_is_basic(self):
        """2026-12-06 에 처음 생긴 분야(실제 places-dining-* 모양) → 3주, basic."""
        weeks = [("2026-12-06", "7.0"), ("2026-12-13", "7.1"), ("2026-12-20", "7.2")]
        d = depth.detect_depth(_hist(weeks))
        self.assertEqual(d.depth, 3)
        self.assertEqual(d.mode, "basic")

    def test_major_break_cuts_series(self):
        weeks = [
            ("2026-01-04", "4.3"), ("2026-01-11", "4.3"),
            ("2026-01-18", "8.0"), ("2026-01-25", "8.1"), ("2026-02-01", "8.2"),
        ]
        d = depth.detect_depth(_hist(weeks))
        self.assertEqual(d.depth, 3)
        self.assertEqual(d.comparable_weeks, ("2026-01-18", "2026-01-25", "2026-02-01"))
        self.assertEqual(d.break_weeks, ("2026-01-04", "2026-01-11"))

    def test_version_gap_in_middle_stops_series(self):
        weeks = [("2026-01-04", "4.3"), ("2026-01-11", None), ("2026-01-18", "4.3"), ("2026-01-25", "4.3")]
        d = depth.detect_depth(_hist(weeks))
        self.assertEqual(d.depth, 2)
        self.assertEqual(d.comparable_weeks, ("2026-01-18", "2026-01-25"))
        self.assertEqual(d.unversioned_weeks, ("2026-01-11",))
        self.assertEqual(d.disconnected_weeks, ("2026-01-04",))
        self.assertEqual(d.break_weeks, ())

    def test_truncated_at_cap(self):
        weeks = [(f"2024-01-{i:02d}", "7.0") for i in range(1, 32)] + \
                [(f"2024-02-{i:02d}", "7.1") for i in range(1, 29)] + \
                [(f"2024-03-{i:02d}", "7.2") for i in range(1, 32)] + \
                [(f"2024-04-{i:02d}", "7.2") for i in range(1, 15)]
        self.assertEqual(len(weeks), 104)
        d = depth.detect_depth(_hist(weeks))
        self.assertTrue(d.truncated)
        self.assertEqual(d.depth, 104)
        self.assertTrue(any("104" in n for n in d.notes))

    def test_single_week_minimal(self):
        d = depth.detect_depth(_hist([("2026-12-20", "7.2")]))
        self.assertEqual(d.depth, 1)
        self.assertEqual(d.mode, "minimal")
        self.assertIsNone(d.previous_week)

    def test_as_dict_roundtrip(self):
        d = depth.detect_depth(_hist([("2026-12-13", "7.1"), ("2026-12-20", "7.2")]))
        s = d.as_dict()
        self.assertEqual(s["depth"], 2)
        self.assertEqual(s["mode"], "basic")
        self.assertEqual(s["comparable_weeks"], ["2026-12-13", "2026-12-20"])


if __name__ == "__main__":
    unittest.main()
