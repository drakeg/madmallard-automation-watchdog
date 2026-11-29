"""Static pilot page checks: semantic navigation and no third-party asset dependencies."""
from html.parser import HTMLParser
from pathlib import Path
import unittest

SITE = Path(__file__).resolve().parents[1] / "site"


class PageParser(HTMLParser):
    def __init__(self):
        super().__init__()
        self.tags = []
        self.ids = set()
        self.links = []
        self.images_without_alt = []
        self.has_language = False
        self.headings = []

    def handle_starttag(self, tag, attrs):
        attrs = dict(attrs)
        self.tags.append(tag)
        if tag == "html" and attrs.get("lang") == "en":
            self.has_language = True
        if attrs.get("id"):
            self.ids.add(attrs["id"])
        if tag == "a":
            self.links.append(attrs.get("href", ""))
        if tag == "img" and "alt" not in attrs:
            self.images_without_alt.append(attrs)
        if tag in ("h1", "h2", "h3"):
            self.headings.append(tag)


class PilotSiteTests(unittest.TestCase):
    def setUp(self):
        self.html = (SITE / "index.html").read_text()
        self.css = (SITE / "styles.css").read_text()
        self.parsed = PageParser()
        self.parsed.feed(self.html)

    def test_accessible_semantic_structure(self):
        self.assertTrue(self.parsed.has_language)
        self.assertEqual(self.parsed.headings.count("h1"), 1)
        self.assertIn("main", self.parsed.ids)
        self.assertIn("#main", self.parsed.links)
        self.assertFalse(self.parsed.images_without_alt)

    def test_local_styles_and_valid_in_page_links(self):
        self.assertIn('href="styles.css"', self.html)
        self.assertTrue((SITE / "styles.css").is_file())
        for href in self.parsed.links:
            if href.startswith("#"):
                self.assertIn(href[1:], self.parsed.ids)
        self.assertNotIn("http://", self.css)
        self.assertNotIn("@import", self.css)
        self.assertNotIn("<script", self.html.lower())

    def test_demand_and_privacy_disclosures(self):
        self.assertIn("$399", self.html)
        self.assertIn("hypothesis", self.html)
        self.assertIn("GitHub inquiries are public", self.html)
        self.assertIn("no customer purchase", self.html.lower())
        self.assertIn("not included", self.html.lower())


if __name__ == "__main__":
    unittest.main()
