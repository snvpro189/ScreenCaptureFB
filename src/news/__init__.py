"""
News extraction helpers.
"""

from .extractor import NewsExtractor
from .loader import NewsPageLoader, LoadedPage
from .dom_heuristic import DOMHeaderDetector, ArticleHeader
from .crop_policy import CropPolicy, ClipResult
from .adapters import BaseNewsAdapter, AdapterSelectors, get_adapter, merge_selectors
from .image_pipeline import (
    CollectedNewsImages,
    DownloadedNewsImages,
    NewsImageCandidate,
    NewsImageCollector,
    NewsImageDownloader,
)

__all__ = [
    "NewsExtractor",
    "NewsPageLoader",
    "LoadedPage",
    "DOMHeaderDetector",
    "ArticleHeader",
    "CropPolicy",
    "ClipResult",
    "BaseNewsAdapter",
    "AdapterSelectors",
    "get_adapter",
    "merge_selectors",
    "CollectedNewsImages",
    "DownloadedNewsImages",
    "NewsImageCandidate",
    "NewsImageCollector",
    "NewsImageDownloader",
]
