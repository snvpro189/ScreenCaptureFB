"""
Core models for unified capture API.
"""

from dataclasses import dataclass, field
from typing import Any, Dict, List, Optional


@dataclass
class CaptureRequest:
    """
    Unified capture request for Facebook and News workflows.
    """

    url: str
    source: str = "auto"  # auto | facebook | news
    output_dir: Optional[str] = None
    use_date_structure: bool = True
    show_address_bar: bool = True
    keep_browser_open: bool = False

    # Facebook options
    include_comments: bool = False
    max_comments: int = 0
    highlight_keywords: Optional[List[str]] = None
    target_comment_id: Optional[str] = None
    target_comment_ids: Optional[List[str]] = None
    highlight_target_comment: Optional[bool] = None
    capture_target_comment_frames: Optional[bool] = None

    # News options
    news_mode: Optional[str] = None  # compact | full_header
    download_article_images: Optional[bool] = None
    max_article_images: Optional[int] = None


@dataclass
class CaptureResult:
    """
    Unified capture result for all workflows.
    """

    source: str
    original_url: str
    normalized_url: str
    screenshot_files: List[str] = field(default_factory=list)
    hero_image_url: Optional[str] = None
    hero_image_source: Optional[str] = None
    hero_image_file: Optional[str] = None
    article_image_urls: List[str] = field(default_factory=list)
    article_image_files: List[str] = field(default_factory=list)
    success: bool = True
    warnings: List[str] = field(default_factory=list)
    meta: Dict[str, Any] = field(default_factory=dict)
