"""
Unified public API for Facebook and News screenshot capture.
"""

import logging
from typing import Any

import yaml

from .core.models import CaptureRequest, CaptureResult
from .core.orchestrator import CaptureOrchestrator
from .workflows.facebook_workflow import FacebookWorkflow
from .workflows.news_workflow import NewsWorkflow
from .utils.logger import setup_logger


class SocialScreenshot:
    """
    Unified screenshot API for social/news URLs.
    """

    def __init__(self, profile_path: str = None, config_file: str = "config.yaml"):
        self.config_file = config_file
        self.config = self._load_config(config_file)

        log_config = self.config.get("logging", {})
        self.logger = setup_logger(
            name="SocialScreenshot",
            level=log_config.get("level", "INFO"),
            log_file=log_config.get("file"),
            console=log_config.get("console", True),
        )
        self.profile_path = profile_path or self.config.get("browser", {}).get("profile_path")

        self.facebook_workflow = FacebookWorkflow(
            profile_path=self.profile_path,
            config_file=self.config_file,
        )
        self.news_workflow = NewsWorkflow(
            config=self.config,
            profile_path=self.profile_path,
        )
        self.orchestrator = CaptureOrchestrator(
            facebook_workflow=self.facebook_workflow,
            news_workflow=self.news_workflow,
        )

    def capture(self, request: CaptureRequest) -> CaptureResult:
        """
        Capture using a unified request object.
        """
        normalized_request = self._ensure_request(request)
        self.logger.info("Bắt đầu capture nguồn=%s URL=%s", normalized_request.source, normalized_request.url)
        result = self.orchestrator.capture(normalized_request)
        self.logger.info(
            "Capture hoàn tất nguồn=%s success=%s số_ảnh=%s",
            result.source,
            result.success,
            len(result.screenshot_files),
        )
        return result

    def capture_url(self, url: str, source: str = "auto", **options: Any) -> CaptureResult:
        """
        Convenience API for URL-only capture calls.
        """
        request = CaptureRequest(url=url, source=source, **options)
        return self.capture(request)

    def _load_config(self, config_file: str) -> dict:
        try:
            with open(config_file, "r", encoding="utf-8") as f:
                loaded = yaml.safe_load(f)
                return loaded or {}
        except FileNotFoundError:
            logging.getLogger("SocialScreenshot").warning(
                "Không tìm thấy config file %s, dùng mặc định", config_file
            )
            return {}
        except Exception as exc:
            logging.getLogger("SocialScreenshot").warning(
                "Không thể đọc config file %s: %s", config_file, str(exc)
            )
            return {}

    def _ensure_request(self, request: Any) -> CaptureRequest:
        if isinstance(request, CaptureRequest):
            return request

        if isinstance(request, dict):
            return CaptureRequest(**request)

        raise TypeError("request phải là CaptureRequest hoặc dict tương ứng")
