"""정적 사이트 빌드 테스트 — 감시 패널·GenRank 원문 링크·404·인덱스·sitemap."""
import json
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from genrank import adapter, config, mock, signal, site  # noqa: E402


class SiteBuildTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        raw = mock.build_raw_payloads(n_categories=48, weeks=10)
        cls.snapshot = adapter.snapshot_from_payloads(
            language="ko", week_start=raw["week_start"], categories_body=raw["categories"],
            histories=raw["histories"], runs_body=raw["runs"], source="mock",
        )
        cls.tmp = tempfile.TemporaryDirectory()
        cls.dist = Path(cls.tmp.name) / "dist"
        cls.site_url = "https://example.github.io/genrank-1st-term"
        cls.result = site.build_site(
            cls.snapshot, dist_dir=cls.dist, site_url=cls.site_url,
            generate_cards=False, generate_category_cards=False,
        )
        cls.index_html = (cls.dist / "index.html").read_text(encoding="utf-8")
        cls.week = cls.result["weeks"][-1]
        cls.label = signal.week_label(cls.week)

    @classmethod
    def tearDownClass(cls):
        cls.tmp.cleanup()

    def test_counts_and_core_files(self):
        self.assertEqual(self.result["categories"], 48)
        for rel in ("index.html", "404.html", "next/index.html", "about/index.html",
                    "categories/index.html", "data/index.json", "sitemap.xml", "robots.txt"):
            self.assertTrue((self.dist / rel).exists(), rel)
        self.assertEqual(self.result["pages"], len(list(self.dist.rglob("*.html"))))

    def test_home_has_watch_and_next_panels(self):
        for needle in ('id="watch"', 'id="next"', 'id="watch-search-input"',
                       'id="watch-ics"', 'id="duel-a"', 'id="watch-empty"'):
            self.assertIn(needle, self.index_html)

    def test_home_has_genrank_links_on_rows(self):
        self.assertIn("https://www.genrank.com/ko-kr/c/", self.index_html)
        self.assertIn("https://www.genrank.com/ko-kr/e/", self.index_html)
        self.assertIn(f"https://www.genrank.com/ko-kr/w/{self.label}/c/", self.index_html)
        self.assertIn("↗ GenRank", self.index_html)
        # 교체 뉴스 행마다 분야 원문 링크
        self.assertGreaterEqual(self.index_html.count("↗ GenRank"), 20)

    def test_category_page(self):
        # 첫 번째 분야 페이지 하나를 골라 확인
        first_cat = sorted((self.dist / "c").iterdir())[0]
        key = first_cat.name
        html = (first_cat / "index.html").read_text(encoding="utf-8")
        cat_url = f"https://www.genrank.com/ko-kr/c/{key}"
        self.assertIn(cat_url, html)
        self.assertIn(f"https://www.genrank.com/ko-kr/w/{self.label}/c/{key}", html)
        self.assertIn("https://www.genrank.com/ko-kr/e/", html)
        self.assertIn("GenRank.com", html)
        self.assertIn("↗ GenRank", html)
        self.assertIn("id=\"source\"", html)
        self.assertIn("id=\"timeline\"", html)
        self.assertIn("data-watch-toggle", html)
        self.assertIn("sig sig-", html)
        self.assertNotIn("{{", html)
        self.assertNotIn("grk_", html)

    def test_category_week_links_count(self):
        first_cat = sorted((self.dist / "c").iterdir())[0]
        html = (first_cat / "index.html").read_text(encoding="utf-8")
        # 비교 가능 회차 수만큼 주간 에디션 링크가 타임라인에 있어야 한다(최소 2)
        self.assertGreaterEqual(html.count(f"/ko-kr/w/"), 2)

    def test_index_json_for_client(self):
        data = json.loads((self.dist / "data" / "index.json").read_text(encoding="utf-8"))
        self.assertEqual(data["week_start"], self.week)
        self.assertEqual(data["week_label"], self.label)
        self.assertEqual(len(data["categories"]), 48)
        c = data["categories"][0]
        for field in ("key", "name", "leader", "reign", "gap", "defense", "changed",
                      "pressure", "level", "label", "rate", "weeks", "series", "changes",
                      "url", "genrank", "genrank_week"):
            self.assertIn(field, c)
        self.assertEqual(len(c["series"]), len(c["weeks"]))
        self.assertEqual(len(c["changes"]), len(c["weeks"]))
        self.assertTrue(c["genrank"].startswith("https://www.genrank.com/ko-kr/c/"))
        self.assertIn(f"/ko-kr/w/{self.label}/c/", c["genrank_week"])

    def test_404_page(self):
        html = (self.dist / "404.html").read_text(encoding="utf-8")
        self.assertIn("404", html)
        self.assertIn("왕좌가 없습니다", html)
        self.assertIn("분야 전체 목록", html)
        self.assertIn("출처: GenRank.com", html)

    def test_next_page_and_sitemap(self):
        html = (self.dist / "next" / "index.html").read_text(encoding="utf-8")
        self.assertIn("Who Holds Next?", html)
        self.assertIn("백테스트", html)
        self.assertIn('id="next-filter-input"', html)
        sm = (self.dist / "sitemap.xml").read_text(encoding="utf-8")
        self.assertIn(f"{self.site_url}/next/", sm)
        self.assertIn(f"{self.site_url}/c/", sm)

    def test_about_documents_api_endpoints(self):
        html = (self.dist / "about" / "index.html").read_text(encoding="utf-8")
        for ep in ("/api/v2/runs", "/api/v2/categories", "/categories/{key}/history"):
            self.assertIn(ep, html)
        self.assertIn("id=\"signal\"", html)
        self.assertIn("id=\"api\"", html)
        # 3차: 뉴스·예측단 규칙과 8초 타임아웃 안내
        self.assertIn("id=\"news\"", html)
        self.assertIn("id=\"predict\"", html)
        self.assertIn("응답이 늦어지고 있어요", html)

    def test_news_page(self):
        html = (self.dist / "news" / "index.html").read_text(encoding="utf-8")
        self.assertEqual(html.count('class="block news-fact"'), 8)
        self.assertIn("왕좌 뉴스", html)
        self.assertIn("왕좌 뉴스룸", html)
        self.assertIn("계산", html)
        self.assertIn("출처: GenRank.com", html)
        self.assertIn("https://www.genrank.com/ko-kr/c/", html)
        self.assertIn("백테스트", html)
        self.assertNotIn("{{", html)
        self.assertNotIn("{%", html)

    def test_home_news_and_predict_teasers(self):
        self.assertIn('id="news"', self.index_html)
        self.assertEqual(self.index_html.count('class="news-card"'), 3)
        self.assertIn('id="predict"', self.index_html)
        self.assertIn("왕좌 예측단", self.index_html)
        self.assertIn('id="watch-fallback"', self.index_html)
        self.assertIn('id="watch-error"', self.index_html)

    def test_predict_page(self):
        html = (self.dist / "predict" / "index.html").read_text(encoding="utf-8")
        for needle in ('id="predict-board"', 'id="pred-save"', 'id="pred-model-fill"',
                       'id="pred-share"', 'id="pred-history-list"', 'id="model"',
                       'data-pick="change"', 'data-pick="hold"', 'id="pred-shared"'):
            self.assertIn(needle, html)
        self.assertIn("교체 임박", html)
        self.assertIn("적중률", html)
        data = json.loads((self.dist / "data" / "index.json").read_text(encoding="utf-8"))
        hot = sum(1 for c in data["categories"] if c["level"] == "hot")
        # 슬롯 3개 × (빈 선택 1 + 교체 임박 분야)
        self.assertEqual(html.count('<option value="'), 3 * (hot + 1))
        self.assertNotIn("{{", html)

    def test_index_json_predict_fields(self):
        data = json.loads((self.dist / "data" / "index.json").read_text(encoding="utf-8"))
        self.assertIn("model_history", data)
        self.assertEqual(data["model_history"][-1]["to"], self.week)
        self.assertEqual(sum(t["n"] for t in data["model_history"]),
                         self.result["signal_model"]["total"])
        self.assertEqual(data["next_week"], site.next_week_of(self.week))
        for t in data["model_history"]:
            for k in ("hot", "warn", "calm"):
                self.assertIn(k, t["levels"])
                self.assertIn("rate", t["levels"][k])

    def test_mobile_gallery_and_screenshots_copied(self):
        html = (self.dist / "mobile" / "index.html").read_text(encoding="utf-8")
        self.assertIn("모바일 390×844", html)
        self.assertIn(f"{self.site_url}/screenshots/mobile-home.png", html)
        self.assertTrue((self.dist / "screenshots" / "mobile-home.png").exists())
        self.assertGreaterEqual(self.result["screenshots"], 13)

    def test_sitemap_has_new_pages(self):
        sm = (self.dist / "sitemap.xml").read_text(encoding="utf-8")
        for p in ("/news/", "/predict/", "/mobile/"):
            self.assertIn(f"{self.site_url}{p}", sm)

    def test_no_secret_or_template_leak(self):
        for p in (self.dist / "index.html", self.dist / "404.html",
                  self.dist / "next" / "index.html", self.dist / "news" / "index.html",
                  self.dist / "predict" / "index.html", self.dist / "mobile" / "index.html"):
            text = p.read_text(encoding="utf-8")
            self.assertNotIn("grk_", text)
            self.assertNotIn("{{", text)
            self.assertNotIn("{%", text)


if __name__ == "__main__":
    unittest.main()
