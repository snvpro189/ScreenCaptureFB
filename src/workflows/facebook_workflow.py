"""
Facebook workflow adapter for unified capture orchestrator.
"""

from typing import Optional

from ..core.interfaces import CaptureWorkflow
from ..core.models import CaptureRequest, CaptureResult
from ..facebook_screenshot import FacebookScreenshot
from ..url_parser import URLParser


class FacebookWorkflow(CaptureWorkflow):
    """
    Wrap existing FacebookScreenshot class in unified workflow contract.
    """

    def __init__(self, profile_path: Optional[str] = None, config_file: str = "config.yaml"):
        self.profile_path = profile_path
        self.config_file = config_file

    def name(self) -> str:
        return "facebook"

    def capture(self, request: CaptureRequest) -> CaptureResult:
        parser = URLParser()
        normalized_url = request.url
        parse_warnings = []
        try:
            normalized_url = parser.parse(request.url).get("normalized_url", request.url)
        except Exception as exc:
            parse_warnings.append(f"url_parse_warning: {str(exc)}")

        capturer = FacebookScreenshot(
            profile_path=self.profile_path,
            config_file=self.config_file
        )
        files = capturer.capture(
            url=request.url,
            include_comments=request.include_comments,
            max_comments=request.max_comments,
            show_address_bar=request.show_address_bar,
            highlight_keywords=request.highlight_keywords,
            target_comment_id=request.target_comment_id,
            target_comment_ids=request.target_comment_ids,
            highlight_target_comment=request.highlight_target_comment,
            capture_target_comment_frames=request.capture_target_comment_frames,
            output_dir=request.output_dir,
            use_date_structure=request.use_date_structure,
        )

        return CaptureResult(
            source="facebook",
            original_url=request.url,
            normalized_url=normalized_url,
            screenshot_files=list(files or []),
            hero_image_url=None,
            success=True,
            warnings=parse_warnings,
            meta={"screenshot_count": len(files or [])},
        )
