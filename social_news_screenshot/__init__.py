"""
Public package for the Social News Screenshot library.
"""

from .facebook_screenshot import FacebookScreenshot
from .social_screenshot import SocialScreenshot, CaptureRequest, CaptureResult

__version__ = "1.0.0"
__all__ = ["FacebookScreenshot", "SocialScreenshot", "CaptureRequest", "CaptureResult"]
