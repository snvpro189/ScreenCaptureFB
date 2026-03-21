"""
Legacy compatibility package.

Public imports should prefer `social_news_screenshot`.
"""

from .facebook_screenshot import FacebookScreenshot

__version__ = "1.0.0"
__all__ = ["FacebookScreenshot"]
