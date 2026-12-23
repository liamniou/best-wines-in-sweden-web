import unittest

from vivino_scraper.scraper import extract_vintage_id, extract_wine_links


class ExtractWineLinksTests(unittest.TestCase):
    def test_keeps_only_vintage_links_and_makes_them_absolute(self):
        html = """
            <a data-testid='vintagePageLink' href='/w/1'>relative</a>
            <a data-testid='vintagePageLink' href='https://www.vivino.com/w/2'>absolute</a>
            <a data-testid='vintagePageLink' href='w/3'>no slash</a>
            <a data-testid='vintagePageLink'>no href</a>
            <a href='/about'>other</a>
        """
        self.assertEqual(extract_wine_links(html), [
            "https://www.vivino.com/w/1",
            "https://www.vivino.com/w/2",
            "https://www.vivino.com/w/3",
        ])


class ExtractVintageIdTests(unittest.TestCase):
    def test_reads_id_from_app_link_meta_tag(self):
        html = "<head><meta name='twitter:app:url:iphone' content='vivino://?vintage_id=42'></head>"
        self.assertEqual(extract_vintage_id(html), "42")

    def test_returns_none_without_meta_tag(self):
        self.assertIsNone(extract_vintage_id("<p>no meta</p>"))


if __name__ == "__main__":
    unittest.main()
