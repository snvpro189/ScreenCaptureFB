"""
Tests for news pipeline modules (adapters + crop policy + detector contract).
"""

from io import BytesIO
from pathlib import Path
import shutil
import unittest
from unittest import mock

from src.news.adapters import get_adapter, merge_selectors, AdapterSelectors
from src.news.crop_policy import CropPolicy
from src.news.dom_heuristic import DOMHeaderDetector, ArticleHeader, HeaderElement
from src.news.image_pipeline import CollectedNewsImages, NewsImageDownloader, NewsImageCollector
from src.news.loader import NewsPageLoader
from PIL import Image


class TestNewsAdapters(unittest.TestCase):
    def test_get_adapter_vnexpress(self):
        adapter = get_adapter("https://vnexpress.net/some-article.html")
        self.assertIsNotNone(adapter)
        self.assertEqual(adapter.__class__.__name__, "VnExpressAdapter")

    def test_merge_selectors_prioritizes_adapter_selectors(self):
        merged = merge_selectors(
            default_selectors={"h1": [], "sapo": [], "time": [], "hero": [], "article": []},
            adapter_selectors=AdapterSelectors(h1=["h1.title-detail"]),
        )
        self.assertEqual(merged["h1"][0], "h1.title-detail")
        self.assertNotIn("h1", merged["h1"])


class TestCropPolicy(unittest.TestCase):
    def setUp(self):
        self.policy = CropPolicy()

    def _header(self):
        return ArticleHeader(
            h1=HeaderElement(selector="h1", text="Title", src=None, box={"top": 120, "bottom": 200, "width": 390, "height": 80}),
            sapo=HeaderElement(selector="p", text="Sapo", src=None, box={"top": 210, "bottom": 300, "width": 390, "height": 90}),
            confidence=0.8,
        )

    def test_compact_is_based_on_h1_and_sapo_only(self):
        clip = self.policy.compute("compact", self._header(), viewport_width=390).clip
        self.assertEqual(clip["x"], 0.0)
        self.assertEqual(clip["y"], 64.0)
        self.assertEqual(clip["height"], 260.0)

    def test_full_header_is_based_on_h1_and_sapo_only(self):
        clip = self.policy.compute("full_header", self._header(), viewport_width=390).clip
        self.assertEqual(clip["y"], 64.0)
        self.assertEqual(clip["height"], 260.0)

    def test_fallback_when_low_confidence(self):
        header = ArticleHeader(confidence=0.1)
        result = self.policy.compute("full_header", header, viewport_width=390, viewport_height=844)
        self.assertEqual(result.strategy, "smart_viewport_fallback")
        self.assertGreater(result.clip["height"], 700)


class TestDOMHeaderDetector(unittest.TestCase):
    def test_detector_maps_payload_to_header(self):
        detector = DOMHeaderDetector()
        driver = mock.Mock()
        driver.execute_script.return_value = {
            "h1": {"selector": "h1", "text": "Title", "src": None, "box": {"x": 0, "y": 100, "width": 390, "height": 80, "top": 100, "left": 0, "right": 390, "bottom": 180}},
            "sapo": {"selector": "p", "text": "Sapo", "src": None, "box": {"x": 0, "y": 190, "width": 390, "height": 60, "top": 190, "left": 0, "right": 390, "bottom": 250}},
            "time": None,
            "article": None,
            "viewportWidth": 390,
        }

        header = detector.detect(driver, {"h1": ["h1"]})
        self.assertIsNotNone(header.h1)
        self.assertIn("h1", header.elements_found)
        self.assertGreater(header.confidence, 0.3)


class TestNewsPageLoader(unittest.TestCase):
    def test_common_cleanup_injects_nav_hiding_logic(self):
        loader = NewsPageLoader()
        driver = mock.Mock()

        loader._inject_common_cleanup_css(driver)

        self.assertEqual(driver.execute_script.call_count, 2)
        cleanup_script = driver.execute_script.call_args_list[1].args[0]
        self.assertIn("NAV_KEYWORDS", cleanup_script)
        self.assertIn("querySelectorAll('a')", cleanup_script)
        self.assertIn("tagName || '').toLowerCase() === 'nav'", cleanup_script)


class TestNewsImageCollector(unittest.TestCase):
    def test_collect_dedupes_hero_and_limits_article_images(self):
        collector = NewsImageCollector()
        driver = mock.Mock()
        driver.page_source = """
        <html><head>
          <script type="application/ld+json">
          {"@type":"NewsArticle","image":["https://cdn.example.com/hero.jpg"]}
          </script>
        </head></html>
        """
        driver.execute_script.return_value = {
            "hero": {
                "url": "https://cdn.example.com/hero.jpg",
                "source": "dom",
                "kind": "hero",
                "width": 1200,
                "height": 800,
                "top": 300,
                "selector": "img",
            },
            "article_images": [
                {
                    "url": "https://cdn.example.com/hero.jpg",
                    "source": "dom",
                    "kind": "article",
                    "width": 1200,
                    "height": 800,
                    "top": 300,
                    "selector": "img",
                },
                {
                    "url": "https://cdn.example.com/article-1.jpg",
                    "source": "dom",
                    "kind": "article",
                    "width": 900,
                    "height": 600,
                    "top": 500,
                    "selector": "img",
                },
                {
                    "url": "https://cdn.example.com/article-2.jpg",
                    "source": "dom",
                    "kind": "article",
                    "width": 900,
                    "height": 600,
                    "top": 900,
                    "selector": "img",
                },
            ],
        }

        header = ArticleHeader(
            h1=HeaderElement(selector="h1", text="Title", src=None, box={"bottom": 220}),
            confidence=0.8,
        )

        result = collector.collect(
            driver=driver,
            current_url="https://vnexpress.net/a.html",
            selector_groups={"article": [], "hero": []},
            header=header,
            max_article_images=1,
        )

        self.assertEqual(result.hero_image_url, "https://cdn.example.com/hero.jpg")
        self.assertEqual(result.hero_image_source, "json_ld")
        self.assertEqual(result.article_image_urls, ["https://cdn.example.com/article-1.jpg"])


class _FakeResponse:
    def __init__(self, payload: bytes, content_type: str = "image/png"):
        self._stream = BytesIO(payload)
        self.headers = {
            "Content-Type": content_type,
            "Content-Length": str(len(payload)),
        }

    def read(self, size: int = -1) -> bytes:
        return self._stream.read(size)

    def __enter__(self):
        return self

    def __exit__(self, exc_type, exc, tb):
        return False


class TestNewsImageDownloader(unittest.TestCase):
    _TMP_ROOT = Path(".tmp") / "unit-tests" / "news-images"

    def _png_bytes(self, width: int = 400, height: int = 300) -> bytes:
        image = Image.new("RGB", (width, height), color=(255, 0, 0))
        buffer = BytesIO()
        image.save(buffer, format="PNG")
        return buffer.getvalue()

    def _webp_bytes(self, width: int = 400, height: int = 300) -> bytes:
        image = Image.new("RGB", (width, height), color=(255, 0, 0))
        buffer = BytesIO()
        image.save(buffer, format="WEBP")
        return buffer.getvalue()

    def test_download_saves_hero_and_article_files(self):
        downloader = NewsImageDownloader()
        driver = mock.Mock()
        driver.current_url = "https://vnexpress.net/a.html"
        driver.execute_script.return_value = "TestAgent"
        driver.get_cookies.return_value = [{"name": "sid", "value": "abc"}]
        collected = CollectedNewsImages(
            hero_image_url="https://cdn.example.com/hero.png",
            article_image_urls=["https://cdn.example.com/article-1.png"],
        )

        tmpdir = self._TMP_ROOT / "download"
        shutil.rmtree(tmpdir, ignore_errors=True)
        tmpdir.mkdir(parents=True, exist_ok=True)
        try:
            with mock.patch(
                "src.news.image_pipeline.urllib.request.urlopen",
                side_effect=lambda *args, **kwargs: _FakeResponse(self._png_bytes()),
            ):
                result = downloader.download(
                    driver=driver,
                    save_path=tmpdir,
                    collected=collected,
                    should_download=True,
                    warnings=[],
                )

            self.assertTrue(Path(result.hero_image_file).exists())
            self.assertEqual(len(result.article_image_files), 1)
            self.assertTrue(Path(result.article_image_files[0]).exists())
        finally:
            shutil.rmtree(tmpdir, ignore_errors=True)

    def test_build_headers_prefers_jpeg_over_webp(self):
        downloader = NewsImageDownloader()
        driver = mock.Mock()
        driver.current_url = "https://vnexpress.net/a.html"
        driver.execute_script.return_value = "TestAgent"
        driver.get_cookies.return_value = []

        headers = downloader._build_headers(driver, "https://cdn.example.com/a.jpg")

        self.assertIn("image/jpeg", headers["Accept"])
        self.assertNotIn("image/webp", headers["Accept"])

    def test_download_converts_webp_to_jpg_when_server_still_returns_webp(self):
        downloader = NewsImageDownloader()
        driver = mock.Mock()
        driver.current_url = "https://vnexpress.net/a.html"
        driver.execute_script.return_value = "TestAgent"
        driver.get_cookies.return_value = []
        collected = CollectedNewsImages(
            hero_image_url="https://cdn.example.com/hero.jpg",
            article_image_urls=[],
        )

        tmpdir = self._TMP_ROOT / "download-webp-convert"
        shutil.rmtree(tmpdir, ignore_errors=True)
        tmpdir.mkdir(parents=True, exist_ok=True)
        try:
            warnings = []
            with mock.patch(
                "src.news.image_pipeline.urllib.request.urlopen",
                return_value=_FakeResponse(self._webp_bytes(), content_type="image/webp"),
            ):
                result = downloader.download(
                    driver=driver,
                    save_path=tmpdir,
                    collected=collected,
                    should_download=True,
                    warnings=warnings,
                )

            self.assertTrue(result.hero_image_file.endswith(".jpg"))
            self.assertTrue(Path(result.hero_image_file).exists())
            self.assertIn("hero_converted_to_jpg", warnings)
        finally:
            shutil.rmtree(tmpdir, ignore_errors=True)


if __name__ == "__main__":
    unittest.main()
