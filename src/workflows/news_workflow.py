"""
News workflow for unified capture API.
"""

import base64
import logging
from pathlib import Path
from urllib.parse import urlparse

from ..core.browser_runtime import BrowserRuntime
from ..core.interfaces import CaptureWorkflow
from ..core.models import CaptureRequest, CaptureResult
from ..core.output_manager import OutputManager
from ..news.adapters import get_adapter, merge_selectors
from ..news.crop_policy import CropPolicy
from ..news.dom_heuristic import DOMHeaderDetector
from ..news.image_pipeline import NewsImageCollector, NewsImageDownloader
from ..news.loader import NewsPageLoader


class NewsWorkflow(CaptureWorkflow):
    """
    Capture workflow for news article pages.
    """

    def __init__(self, config: dict = None, profile_path: str = None):
        self.config = config or {}
        self.profile_path = profile_path
        self.logger = logging.getLogger("SocialScreenshot.NewsWorkflow")
        self.default_mobile_user_agent = (
            "Mozilla/5.0 (iPhone; CPU iPhone OS 17_0 like Mac OS X) "
            "AppleWebKit/605.1.15 (KHTML, like Gecko) Version/17.0 "
            "Mobile/15E148 Safari/604.1"
        )
        self.loader = NewsPageLoader()
        self.detector = DOMHeaderDetector()
        self.crop_policy = CropPolicy()
        self.image_collector = NewsImageCollector()
        self.image_downloader = NewsImageDownloader()

    def name(self) -> str:
        return "news"

    def capture(self, request: CaptureRequest) -> CaptureResult:
        browser_config = self.config.get("browser", {})
        session_config = self.config.get("session", {})
        news_config = self.config.get("news", {})
        output_config = self.config.get("output", {})
        output_manager = OutputManager(output_config.get("base_dir", "screenshots"))
        runtime = BrowserRuntime(self.profile_path, browser_config, session_config)

        warnings = []
        screenshot_files = []
        hero_image_url = None
        hero_image_source = None
        hero_image_file = None
        article_image_urls = []
        article_image_files = []
        normalized_url = request.url
        keep_browser_open = bool(request.keep_browser_open or news_config.get("keep_browser_open", False))
        capture_mode = (request.news_mode or news_config.get("default_mode") or "full_header").strip().lower()
        should_download_images = self._should_download_images(request, news_config)
        max_article_images = self._resolve_max_article_images(request, news_config)
        if capture_mode not in {"compact", "full_header"}:
            capture_mode = "full_header"
            warnings.append("invalid_news_mode_fallback_to_full_header")

        folder_name = self._build_folder_name(request.url)
        adapter = get_adapter(request.url)

        try:
            driver = runtime.start(show_address_bar=request.show_address_bar)
            self._apply_news_device_profile(driver, news_config, warnings)

            loaded = self.loader.load(driver, request.url, news_config, adapter=adapter)
            normalized_url = loaded.normalized_url
            warnings.extend(loaded.warnings)

            viewport_width, viewport_height = self._get_viewport_metrics(driver)
            selector_groups = self._resolve_selector_groups(news_config)
            if adapter:
                selector_groups = merge_selectors(selector_groups, adapter.selectors())

            header = self.detector.detect(driver, selector_groups)
            if header.confidence < 0.3:
                warnings.append("low_header_confidence")

            clip_result = self.crop_policy.compute(
                mode=capture_mode,
                header=header,
                viewport_width=viewport_width,
                viewport_height=viewport_height,
            )
            viewport_only = bool(news_config.get("viewport_only", True))
            if viewport_only:
                page_height = self._get_page_height(driver)
                clip_result.clip = self._to_viewport_clip(
                    clip=clip_result.clip,
                    viewport_width=viewport_width,
                    viewport_height=viewport_height,
                    page_height=page_height,
                )
                clip_result.strategy = f"{clip_result.strategy}_viewport_only"
            if clip_result.is_truncated and not viewport_only:
                warnings.append("clip_truncated")

            save_path = output_manager.create_output_path(
                folder_name=folder_name,
                use_date_structure=request.use_date_structure,
                custom_path=request.output_dir,
            )
            try:
                collected_images = self.image_collector.collect(
                    driver=driver,
                    current_url=normalized_url,
                    selector_groups=selector_groups,
                    header=header,
                    blacklist_patterns=self._resolve_image_blacklist(news_config),
                    max_article_images=max_article_images,
                    min_width=int(news_config.get("image_min_width", 200) or 200),
                    min_height=int(news_config.get("image_min_height", 150) or 150),
                )
                hero_image_url = collected_images.hero_image_url
                hero_image_source = collected_images.hero_image_source
                article_image_urls = list(collected_images.article_image_urls)

                downloaded_images = self.image_downloader.download(
                    driver=driver,
                    save_path=save_path,
                    collected=collected_images,
                    should_download=should_download_images,
                    max_size_mb=float(news_config.get("image_max_size_mb", 5.0) or 5.0),
                    timeout=int(news_config.get("image_download_timeout", 20) or 20),
                    min_width=int(news_config.get("image_min_width", 200) or 200),
                    min_height=int(news_config.get("image_min_height", 150) or 150),
                    warnings=warnings,
                )
                hero_image_file = downloaded_images.hero_image_file
                article_image_files = list(downloaded_images.article_image_files)
            except Exception:
                warnings.append("news_image_pipeline_failed")

            screenshot_file = self._capture_with_clip(
                driver=driver,
                save_path=save_path,
                mode=capture_mode,
                prefix=output_config.get("prefix", ""),
                clip=clip_result.clip,
                viewport_only=viewport_only,
                warnings=warnings,
            )
            if screenshot_file:
                screenshot_files.append(screenshot_file)

            return CaptureResult(
                source="news",
                original_url=request.url,
                normalized_url=normalized_url,
                screenshot_files=screenshot_files,
                hero_image_url=hero_image_url,
                hero_image_source=hero_image_source,
                hero_image_file=hero_image_file,
                article_image_urls=article_image_urls,
                article_image_files=article_image_files,
                success=True,
                warnings=warnings,
                meta={
                    "mode": capture_mode,
                    "hero_source": hero_image_source or "none",
                    "header_confidence": header.confidence,
                    "elements_found": header.elements_found,
                    "clip_strategy": clip_result.strategy,
                    "clip": clip_result.clip,
                    "adapter": adapter.__class__.__name__ if adapter else None,
                    "browser_kept_open": keep_browser_open,
                    "image_pipeline_enabled": True,
                    "image_download_enabled": should_download_images,
                    "article_image_count": len(article_image_urls),
                    "downloaded_article_image_count": len(article_image_files),
                    "load_duration_ms": loaded.load_duration_ms,
                },
            )

        except Exception as exc:
            warnings.append(f"capture_error: {str(exc)}")
            return CaptureResult(
                source="news",
                original_url=request.url,
                normalized_url=normalized_url,
                screenshot_files=screenshot_files,
                hero_image_url=hero_image_url,
                hero_image_source=hero_image_source,
                hero_image_file=hero_image_file,
                article_image_urls=article_image_urls,
                article_image_files=article_image_files,
                success=False,
                warnings=warnings,
                meta={
                    "mode": capture_mode,
                    "hero_source": hero_image_source or "none",
                    "browser_kept_open": keep_browser_open,
                    "image_pipeline_enabled": True,
                    "image_download_enabled": should_download_images,
                },
            )
        finally:
            if not keep_browser_open:
                runtime.stop()

    def _capture_with_clip(self, driver, save_path: Path, mode: str, prefix: str,
                           clip: dict, viewport_only: bool, warnings: list) -> str:
        filename = f"{prefix}{mode}_001.png"
        filepath = save_path / filename

        try:
            cdp_result = driver.execute_cdp_cmd(
                "Page.captureScreenshot",
                {
                    "format": "png",
                    "captureBeyondViewport": True,
                    "clip": {
                        "x": float(clip.get("x", 0.0)),
                        "y": float(clip.get("y", 0.0)),
                        "width": float(clip.get("width", 390.0)),
                        "height": float(clip.get("height", 844.0)),
                        "scale": 1.0,
                    },
                },
            )
            data = cdp_result.get("data")
            if data:
                with open(filepath, "wb") as f:
                    f.write(base64.b64decode(data))
                return str(filepath)
        except Exception:
            if viewport_only:
                warnings.append("viewport_only_clip_capture_failed")
            else:
                warnings.append("cdp_clip_capture_failed")

        return ""

    def _resolve_selector_groups(self, news_config: dict) -> dict:
        return {
            "h1": [str(v).strip() for v in news_config.get("h1_selectors", []) if str(v).strip()],
            "sapo": [str(v).strip() for v in news_config.get("sapo_selectors", []) if str(v).strip()],
            "time": [str(v).strip() for v in news_config.get("time_selectors", []) if str(v).strip()],
            "hero": [str(v).strip() for v in news_config.get("hero_selectors", []) if str(v).strip()],
            "article": [str(v).strip() for v in news_config.get("article_selectors", []) if str(v).strip()],
        }

    def _get_viewport_metrics(self, driver) -> tuple[int, int]:
        metrics = driver.execute_script(
            """
            return {
                width: window.innerWidth || document.documentElement.clientWidth || 390,
                height: window.innerHeight || document.documentElement.clientHeight || 844
            };
            """
        ) or {}
        width = max(1, int(float(metrics.get("width", 390))))
        height = max(1, int(float(metrics.get("height", 844))))
        return width, height

    def _get_page_height(self, driver) -> int:
        try:
            value = driver.execute_script(
                "return Math.max(document.body.scrollHeight, document.documentElement.scrollHeight, window.innerHeight || 0);"
            )
            return max(1, int(float(value or 1)))
        except Exception:
            return 1

    def _to_viewport_clip(self, clip: dict, viewport_width: int, viewport_height: int,
                          page_height: int) -> dict:
        y = max(0.0, float(clip.get("y", 0.0)))
        max_y = max(0.0, float(page_height - viewport_height))
        y = min(y, max_y)
        return {
            "x": 0.0,
            "y": y,
            "width": float(viewport_width),
            "height": float(viewport_height),
        }

    def _build_folder_name(self, url: str) -> str:
        parsed = urlparse(url or "")
        host = (parsed.netloc or "news").replace(".", "_")
        path = (parsed.path or "").strip("/")
        if path:
            path = path.replace("/", "_")
            name = f"{host}_{path}"
        else:
            name = host
        return OutputManager.normalize_folder_name(name, default_name="news_capture")

    def _should_download_images(self, request: CaptureRequest, news_config: dict) -> bool:
        if request.download_article_images is not None:
            return bool(request.download_article_images)
        return bool(news_config.get("download_article_images", True))

    def _resolve_max_article_images(self, request: CaptureRequest, news_config: dict) -> int:
        if request.max_article_images is not None:
            return max(0, int(request.max_article_images))
        return max(0, int(news_config.get("max_article_images", 3) or 3))

    def _resolve_image_blacklist(self, news_config: dict) -> list[str]:
        custom = [str(item).strip() for item in news_config.get("image_blacklist", []) if str(item).strip()]
        if custom:
            return custom
        return [str(item).strip() for item in news_config.get("hero_image_blacklist", []) if str(item).strip()]

    def _apply_news_device_profile(self, driver, news_config: dict, warnings: list):
        viewport_width = int(news_config.get("viewport_width", 390))
        viewport_height = int(news_config.get("viewport_height", 844))
        device_scale_factor = float(news_config.get("device_scale_factor", 3))
        enable_mobile_emulation = bool(news_config.get("enable_mobile_emulation", True))
        mobile_user_agent = (
            str(news_config.get("mobile_user_agent") or "").strip()
            or self.default_mobile_user_agent
        )

        try:
            driver.set_window_size(viewport_width, viewport_height)
        except Exception:
            warnings.append("set_window_size_failed")

        if not enable_mobile_emulation:
            return

        try:
            driver.execute_cdp_cmd("Network.enable", {})
            driver.execute_cdp_cmd("Network.setUserAgentOverride", {"userAgent": mobile_user_agent})
            driver.execute_cdp_cmd(
                "Emulation.setDeviceMetricsOverride",
                {
                    "width": viewport_width,
                    "height": viewport_height,
                    "deviceScaleFactor": device_scale_factor,
                    "mobile": True,
                },
            )
            driver.execute_cdp_cmd("Emulation.setTouchEmulationEnabled", {"enabled": True})
        except Exception:
            warnings.append("mobile_emulation_failed")
