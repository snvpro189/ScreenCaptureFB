"""
Public wrapper for unified SocialScreenshot API.
"""

from src.social_screenshot import SocialScreenshot
from src.core.models import CaptureRequest, CaptureResult

__all__ = ["SocialScreenshot", "CaptureRequest", "CaptureResult"]
