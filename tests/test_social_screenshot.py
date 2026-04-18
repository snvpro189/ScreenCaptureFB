"""
Unit tests for unified SocialScreenshot API and news extraction helpers.
"""

import shutil
import unittest
from unittest import mock
from pathlib import Path
from social_news_screenshot import CaptureRequest, SocialScreenshot
from src.core.models import CaptureResult
from src.core.orchestrator import CaptureOrchestrator
from src.core.router import resolve_source
from src.news.extractor import NewsExtractor
from src.news.crop_policy import ClipResult
from src.news.dom_heuristic import ArticleHeader, HeaderElement
from src.news.loader import LoadedPage
from src.workflows.news_workflow import NewsWorkflow


class TestRouter(unittest.TestCase):
    def test_resolve_source_auto_facebook(self):
        source = resolve_source("https://www.facebook.com/posts/123", "auto")
        self.assertEqual(source, "facebook")

    def test_resolve_source_auto_news(self):
        source = resolve_source("https://vnexpress.net/article-abc.html", "auto")
        self.assertEqual(source, "news")

    def test_resolve_source_respects_preference(self):
        source = resolve_source("https://www.facebook.com/posts/123", "news")
        self.assertEqual(source, "news")


class TestNewsExtractor(unittest.TestCase):
    def test_extract_hero_prefers_json_ld(self):
        html = """
        <html><head>
          <script type="application/ld+json">
          {
            "@context":"https://schema.org",
            "@type":"NewsArticle",
            "image":["https://cdn.example.com/content/hero.jpg"]
          }
          </script>
          <meta property="og:image" content="https://cdn.example.com/logo.png" />
        </head></html>
        """
        image, source = NewsExtractor.extract_hero_image_url(html)
        self.assertEqual(image, "https://cdn.example.com/content/hero.jpg")
        self.assertEqual(source, "json_ld")

    def test_extract_hero_fallback_meta(self):
        html = """
        <html><head>
          <meta property="og:image" content="https://cdn.example.com/content/meta.jpg" />
        </head></html>
        """
        image, source = NewsExtractor.extract_hero_image_url(html)
        self.assertEqual(image, "https://cdn.example.com/content/meta.jpg")
        self.assertEqual(source, "meta")

    def test_extract_hero_blacklist(self):
        html = """
        <html><head>
          <meta property="og:image" content="https://cdn.example.com/logo.png" />
        </head></html>
        """
        image, source = NewsExtractor.extract_hero_image_url(html)
        self.assertIsNone(image)
        self.assertEqual(source, "none")


class TestOrchestrator(unittest.TestCase):
    def test_capture_routes_to_facebook_workflow(self):
        facebook_workflow = mock.Mock()
        news_workflow = mock.Mock()
        expected = CaptureResult(
            source="facebook",
            original_url="https://www.facebook.com/posts/1",
            normalized_url="https://www.facebook.com/posts/1",
            screenshot_files=["001.png"],
        )
        facebook_workflow.capture.return_value = expected

        orchestrator = CaptureOrchestrator(facebook_workflow, news_workflow)
        request = CaptureRequest(url="https://www.facebook.com/posts/1", source="auto")
        result = orchestrator.capture(request)

        self.assertEqual(result, expected)
        facebook_workflow.capture.assert_called_once()
        news_workflow.capture.assert_not_called()


class TestSocialScreenshot(unittest.TestCase):
    def test_capture_url_builds_request_and_calls_orchestrator(self):
        fake_result = CaptureResult(
            source="news",
            original_url="https://vnexpress.net/a.html",
            normalized_url="https://vnexpress.net/a.html",
            screenshot_files=["001.png"],
            hero_image_url="https://img.example.com/a.jpg",
        )

        with mock.patch("src.social_screenshot.CaptureOrchestrator") as orchestrator_cls:
            orchestrator_cls.return_value.capture.return_value = fake_result
            client = SocialScreenshot(config_file="missing.yaml")
            result = client.capture_url(
                url="https://vnexpress.net/a.html",
                source="auto",
                news_mode="compact",
            )

        self.assertEqual(result, fake_result)
        orchestrator_cls.return_value.capture.assert_called_once()
        called_request = orchestrator_cls.return_value.capture.call_args.args[0]
        self.assertIsInstance(called_request, CaptureRequest)
        self.assertEqual(called_request.news_mode, "compact")

    def test_capture_url_passes_keep_browser_open_flag(self):
        fake_result = CaptureResult(
            source="news",
            original_url="https://vnexpress.net/a.html",
            normalized_url="https://vnexpress.net/a.html",
            screenshot_files=["001.png"],
        )

        with mock.patch("src.social_screenshot.CaptureOrchestrator") as orchestrator_cls:
            orchestrator_cls.return_value.capture.return_value = fake_result
            client = SocialScreenshot(config_file="missing.yaml")
            client.capture_url(
                url="https://vnexpress.net/a.html",
                source="auto",
                keep_browser_open=True,
            )

        called_request = orchestrator_cls.return_value.capture.call_args.args[0]
        self.assertTrue(called_request.keep_browser_open)

    def test_capture_url_passes_news_image_options(self):
        fake_result = CaptureResult(
            source="news",
            original_url="https://vnexpress.net/a.html",
            normalized_url="https://vnexpress.net/a.html",
            screenshot_files=["001.png"],
        )

        with mock.patch("src.social_screenshot.CaptureOrchestrator") as orchestrator_cls:
            orchestrator_cls.return_value.capture.return_value = fake_result
            client = SocialScreenshot(config_file="missing.yaml")
            client.capture_url(
                url="https://vnexpress.net/a.html",
                source="auto",
                download_article_images=False,
                max_article_images=2,
            )

        called_request = orchestrator_cls.return_value.capture.call_args.args[0]
        self.assertFalse(called_request.download_article_images)
        self.assertEqual(called_request.max_article_images, 2)


class TestNewsWorkflow(unittest.TestCase):
    _ONE_BY_ONE_PNG = (
        "iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAQAAAC1HAwCAAAAC0lEQVR42mP8"
        "/w8AAgMBgJ/lxQAAAABJRU5ErkJggg=="
    )
    _TMP_ROOT = Path(".tmp") / "unit-tests"

    def test_apply_news_device_profile_calls_mobile_emulation(self):
        workflow = NewsWorkflow(config={})
        driver = mock.Mock()
        warnings = []

        workflow._apply_news_device_profile(
            driver=driver,
            news_config={
                "viewport_width": 390,
                "viewport_height": 844,
                "device_scale_factor": 3,
                "enable_mobile_emulation": True,
            },
            warnings=warnings,
        )

        driver.set_window_size.assert_called_once_with(390, 844)
        self.assertGreaterEqual(driver.execute_cdp_cmd.call_count, 3)
        self.assertEqual(warnings, [])

    def test_to_viewport_clip_clamps_height_to_single_viewport(self):
        workflow = NewsWorkflow(config={})
        clip = workflow._to_viewport_clip(
            clip={"x": 0, "y": 1200, "width": 390, "height": 1600},
            viewport_width=390,
            viewport_height=844,
            page_height=1500,
        )
        self.assertEqual(clip["width"], 390.0)
        self.assertEqual(clip["height"], 844.0)
        self.assertEqual(clip["y"], 656.0)

    def test_capture_with_clip_prefers_cdp_in_viewport_only_mode(self):
        workflow = NewsWorkflow(config={})
        driver = mock.Mock()
        driver.execute_cdp_cmd.return_value = {
            "data": self._ONE_BY_ONE_PNG,
        }
        warnings = []

        tmpdir = self._TMP_ROOT / "capture_with_clip"
        shutil.rmtree(tmpdir, ignore_errors=True)
        tmpdir.mkdir(parents=True, exist_ok=True)
        try:
            output = workflow._capture_with_clip(
                driver=driver,
                save_path=tmpdir,
                mode="full_header",
                prefix="",
                clip={"x": 0.0, "y": 104.0, "width": 390.0, "height": 844.0},
                viewport_only=True,
                warnings=warnings,
            )

            self.assertTrue(Path(output).exists())
            driver.execute_cdp_cmd.assert_called_once()
            driver.execute_script.assert_not_called()
            self.assertEqual(warnings, [])
        finally:
            shutil.rmtree(tmpdir, ignore_errors=True)

    def test_capture_respects_keep_browser_open_flag(self):
        workflow = NewsWorkflow(config={"news": {"viewport_only": True}, "output": {"base_dir": "screenshots"}})
        driver = mock.Mock()
        runtime = mock.Mock()
        runtime.start.return_value = driver
        runtime.stop = mock.Mock()

        header = ArticleHeader(
            h1=HeaderElement(
                selector="h1",
                text="Title",
                src=None,
                box={"x": 0.0, "y": 120.0, "width": 390.0, "height": 80.0, "top": 120.0, "left": 0.0, "right": 390.0, "bottom": 200.0},
            ),
            confidence=0.4,
            elements_found=["h1"],
        )

        tmpdir = self._TMP_ROOT / "keep_browser_open"
        shutil.rmtree(tmpdir, ignore_errors=True)
        tmpdir.mkdir(parents=True, exist_ok=True)
        try:
            with mock.patch("src.workflows.news_workflow.BrowserRuntime", return_value=runtime), \
                    mock.patch.object(workflow, "_apply_news_device_profile"), \
                    mock.patch.object(workflow.loader, "load", return_value=LoadedPage(normalized_url="https://vnexpress.net/a.html", load_duration_ms=10)), \
                    mock.patch.object(workflow, "_get_viewport_metrics", return_value=(390, 844)), \
                    mock.patch.object(workflow.detector, "detect", return_value=header), \
                    mock.patch.object(workflow.crop_policy, "compute", return_value=ClipResult(clip={"x": 0.0, "y": 64.0, "width": 390.0, "height": 260.0}, strategy="full_header")), \
                    mock.patch.object(workflow, "_get_page_height", return_value=1600), \
                    mock.patch.object(workflow, "_capture_with_clip", return_value=str(tmpdir / "full_header_001.png")):
                result = workflow.capture(
                    CaptureRequest(
                        url="https://vnexpress.net/a.html",
                        source="news",
                        keep_browser_open=True,
                        output_dir=str(tmpdir),
                    )
                )

            self.assertTrue(result.success)
            self.assertTrue(result.meta["browser_kept_open"])
            runtime.stop.assert_not_called()
        finally:
            shutil.rmtree(tmpdir, ignore_errors=True)

    def test_capture_populates_news_image_fields(self):
        workflow = NewsWorkflow(
            config={
                "news": {
                    "viewport_only": True,
                    "download_article_images": True,
                    "max_article_images": 3,
                },
                "output": {"base_dir": "screenshots"},
            }
        )
        driver = mock.Mock()
        runtime = mock.Mock()
        runtime.start.return_value = driver

        header = ArticleHeader(
            h1=HeaderElement(
                selector="h1",
                text="Title",
                src=None,
                box={"x": 0.0, "y": 120.0, "width": 390.0, "height": 80.0, "top": 120.0, "left": 0.0, "right": 390.0, "bottom": 200.0},
            ),
            confidence=0.4,
            elements_found=["h1"],
        )

        tmpdir = self._TMP_ROOT / "news_images_fields"
        shutil.rmtree(tmpdir, ignore_errors=True)
        tmpdir.mkdir(parents=True, exist_ok=True)
        try:
            with mock.patch("src.workflows.news_workflow.BrowserRuntime", return_value=runtime), \
                    mock.patch.object(workflow, "_apply_news_device_profile"), \
                    mock.patch.object(workflow.loader, "load", return_value=LoadedPage(normalized_url="https://vnexpress.net/a.html", load_duration_ms=10)), \
                    mock.patch.object(workflow, "_get_viewport_metrics", return_value=(390, 844)), \
                    mock.patch.object(workflow.detector, "detect", return_value=header), \
                    mock.patch.object(workflow.crop_policy, "compute", return_value=ClipResult(clip={"x": 0.0, "y": 64.0, "width": 390.0, "height": 260.0}, strategy="full_header")), \
                    mock.patch.object(workflow, "_get_page_height", return_value=1600), \
                    mock.patch.object(workflow, "_capture_with_clip", return_value=str(tmpdir / "full_header_001.png")), \
                    mock.patch.object(workflow.image_collector, "collect") as collect_mock, \
                    mock.patch.object(workflow.image_downloader, "download") as download_mock:
                collect_mock.return_value.hero_image_url = "https://cdn.example.com/hero.jpg"
                collect_mock.return_value.hero_image_source = "json_ld"
                collect_mock.return_value.article_image_urls = ["https://cdn.example.com/article-1.jpg"]
                download_mock.return_value.hero_image_file = str(tmpdir / "hero_001.jpg")
                download_mock.return_value.article_image_files = [str(tmpdir / "article_001.jpg")]

                result = workflow.capture(
                    CaptureRequest(
                        url="https://vnexpress.net/a.html",
                        source="news",
                        output_dir=str(tmpdir),
                    )
                )

            self.assertTrue(result.success)
            self.assertEqual(result.hero_image_url, "https://cdn.example.com/hero.jpg")
            self.assertEqual(result.hero_image_source, "json_ld")
            self.assertEqual(result.hero_image_file, str(tmpdir / "hero_001.jpg"))
            self.assertEqual(result.article_image_urls, ["https://cdn.example.com/article-1.jpg"])
            self.assertEqual(result.article_image_files, [str(tmpdir / "article_001.jpg")])
            self.assertEqual(result.meta["article_image_count"], 1)
            self.assertEqual(result.meta["downloaded_article_image_count"], 1)
        finally:
            shutil.rmtree(tmpdir, ignore_errors=True)


if __name__ == "__main__":
    unittest.main()
