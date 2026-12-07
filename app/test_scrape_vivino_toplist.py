import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

import httpx

from scrape_vivino_toplist import download_image, extract_toplist_cards


class DownloadImageTests(unittest.IsolatedAsyncioTestCase):
    async def test_rejects_rating_svg_without_overwriting_bottle(self):
        with tempfile.TemporaryDirectory() as directory:
            destination = Path(directory) / "bottle.png"
            destination.write_bytes(b"existing bottle")
            transport = httpx.MockTransport(
                lambda request: httpx.Response(
                    200, headers={"Content-Type": "image/svg+xml"},
                    content=b'<svg xmlns="http://www.w3.org/2000/svg"><path/></svg>',
                )
            )
            client = httpx.AsyncClient(transport=transport)
            with patch("scrape_vivino_toplist.httpx.AsyncClient", return_value=client):
                self.assertFalse(await download_image("https://example.com/star.svg", destination))
            self.assertEqual(destination.read_bytes(), b"existing bottle")

    async def test_rejects_non_png_payload_with_png_content_type(self):
        with tempfile.TemporaryDirectory() as directory:
            destination = Path(directory) / "bottle.png"
            transport = httpx.MockTransport(
                lambda request: httpx.Response(
                    200, headers={"Content-Type": "image/png"}, content=b"<html>Error</html>",
                )
            )
            client = httpx.AsyncClient(transport=transport)
            with patch("scrape_vivino_toplist.httpx.AsyncClient", return_value=client):
                self.assertFalse(await download_image("https://example.com/bottle.png", destination))
            self.assertFalse(destination.exists())

    async def test_downloads_protocol_relative_png(self):
        png = bytes.fromhex(
            "89504e470d0a1a0a0000000d4948445200000001000000010804000000b51c0c02"
            "0000000b4944415478da6364f80f00010501012718e3660000000049454e44ae426082"
        )
        with tempfile.TemporaryDirectory() as directory:
            destination = Path(directory) / "bottle.png"
            transport = httpx.MockTransport(
                lambda request: httpx.Response(
                    200, headers={"Content-Type": "image/png"}, content=png,
                )
            )
            client = httpx.AsyncClient(transport=transport)
            with patch("scrape_vivino_toplist.httpx.AsyncClient", return_value=client):
                self.assertTrue(await download_image("//images.vivino.com/thumbs/bottle.png", destination))
            self.assertEqual(destination.read_bytes(), png)


class ExtractToplistCardsTests(unittest.IsolatedAsyncioTestCase):
    async def test_loads_lazy_bottles_and_ignores_stars_flags_and_other_cards(self):
        from camoufox.async_api import AsyncCamoufox

        async with AsyncCamoufox(headless=True) as browser:
            page = await browser.new_page(viewport={"width": 800, "height": 200})
            await page.route("https://images.vivino.com/**", lambda route: route.abort())
            html = """
                <style>a { display: block; height: 250px; }</style>
                <a data-testid="vintagePageLink" href="https://www.vivino.com/w/1">
                    #1 First wine
                    <span style="background-image: url(https://web-common.vivino.com/assets/rating/star_10.svg)"></span>
                    <img src="https://images.vivino.com/thumbs/first_pb_x300.png">
                </a>
                <a data-testid="vintagePageLink" href="https://www.vivino.com/w/3" id="lazy">
                    #3 Lazy wine
                    <span style="background-image: url(https://web-common.vivino.com/assets/rating/star_10.svg)"></span>
                </a>
                <a data-testid="vintagePageLink" href="https://www.vivino.com/w/4">
                    #4 No bottle
                    <img src="https://web-common.vivino.com/assets/countryFlags/FR-48.png">
                    <span style="background-image: url(https://web-common.vivino.com/assets/rating/star_10.svg)"></span>
                </a>
                <script>
                    const lazy = document.getElementById('lazy');
                    const observer = new IntersectionObserver(entries => {
                        if (entries.some(entry => entry.isIntersecting)) {
                            const bottle = document.createElement('span');
                            bottle.style.backgroundImage = 'url(//images.vivino.com/thumbs/lazy_pb_x300.png)';
                            lazy.appendChild(bottle);
                            observer.disconnect();
                        }
                    });
                    observer.observe(lazy);
                </script>
            """
            await page.route("https://fixture.test/", lambda route: route.fulfill(body=html, content_type="text/html"))
            await page.goto("https://fixture.test/")
            cards = await extract_toplist_cards(page)
            await page.close()
        self.assertEqual([card["rank"] for card in cards], [1, 3, 4])
        self.assertEqual(
            [card["image_url"] for card in cards],
            [
                "https://images.vivino.com/thumbs/first_pb_x300.png",
                "https://images.vivino.com/thumbs/lazy_pb_x300.png",
                None,
            ],
        )


class GenerateMissingImageTests(unittest.TestCase):
    def test_generates_toplist_when_unmatched_wine_has_null_image(self):
        import static_site_generator as generator

        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            data = root / "data"
            data.mkdir()
            for name in ("wines", "matches"):
                (data / f"{name}.json").write_text("[]")
            (data / "stats.json").write_text("{}")
            (data / "toplists.json").write_text(json.dumps([{
                "id": "missing-image",
                "name": "Missing image list",
                "category": "budget",
                "wines": [],
                "scraped_wines": [{
                    "rank": 1,
                    "winery": "Winery",
                    "name": "Wine",
                    "rating": 3.8,
                    "local_image": None,
                    "vivino_image_url": None,
                }],
            }]))
            output = root / "site"
            with patch.object(generator, "DATA_DIR", data), patch.object(generator, "OUTPUT_DIR", output):
                generator.generate_static_site()
            html = (output / "toplist" / "missing-image.html").read_text()
            self.assertIn("No image available", html)
            self.assertIn("Winery", html)


if __name__ == "__main__":
    unittest.main()
