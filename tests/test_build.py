import glob
import os
import sys
import unittest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "scripts"))
import build  # noqa: E402


class TestSite(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.pages = build.build()
        cls.html = {}
        for p in glob.glob(os.path.join(build.OUT, "**", "index.html"), recursive=True):
            with open(p, encoding="utf-8") as f:
                cls.html[p] = f.read()

    def test_no_rakuten(self):
        # 楽天の材料・リンクを使わない（楽天のリンクと分けたサイト）
        for p, h in self.html.items():
            self.assertNotIn("rakuten", h.lower(), p)
            self.assertNotIn("楽天", h, p)

    def test_noindex_until_launch(self):
        site = build.load(os.path.join(ROOT, "data", "site.json"))
        for p, h in self.html.items():
            self.assertEqual('name="robots" content="noindex"' in h, not site["launched"], p)

    def test_only_ready_inns(self):
        for a in glob.glob(os.path.join(ROOT, "data", "areas", "*.json")):
            area = build.load(a)
            for y in area["inns"]:
                page = os.path.join(build.OUT, area["slug"], y["slug"], "index.html")
                self.assertEqual(os.path.exists(page), y.get("status") == "ready", y["slug"])
                if y.get("status") == "ready":
                    for k in ("name", "where", "lead", "google", "good", "caveat", "solo", "access"):
                        self.assertTrue(y.get(k), f'{y["slug"]}: {k}')

    def test_footer_on_every_page(self):
        for p, h in self.html.items():
            self.assertIn("Japanese-language reviews on Google Maps", h, p)


if __name__ == "__main__":
    unittest.main()


class TestPhotos(unittest.TestCase):
    def test_photos_exist_without_metadata(self):
        # 写真は site/ にあり、撮影場所などの情報（Exif）を消してある
        for a in glob.glob(os.path.join(ROOT, "data", "areas", "*.json")):
            area = build.load(a)
            for y in [area] + area["inns"]:
                if not y.get("photo"):
                    continue
                ph = area["photos"][y["photo"]]
                path = os.path.join(ROOT, "site", ph["file"])
                self.assertTrue(os.path.exists(path), path)
                self.assertTrue(ph.get("alt") and ph.get("caption"), y["slug"])
                with open(path, "rb") as f:
                    self.assertNotIn(b"Exif", f.read(), path)
