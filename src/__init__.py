"""
Legacy compatibility package.

Public imports should prefer `social_news_screenshot`.
"""

from .facebook_screenshot import FacebookScreenshot
from .social_screenshot import SocialScreenshot
from .core.models import CaptureRequest, CaptureResult

__version__ = "1.0.0"
__all__ = ["FacebookScreenshot", "SocialScreenshot", "CaptureRequest", "CaptureResult"]
