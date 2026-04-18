"""
Crop policy for news screenshots.
"""

from dataclasses import dataclass
from typing import Dict

from .dom_heuristic import ArticleHeader


@dataclass
class ClipResult:
    clip: Dict[str, float]
    is_truncated: bool = False
    strategy: str = "header_clip"


class CropPolicy:
    """
    Compute capture clip for compact/full_header modes.
    """

    COMPACT_MAX_HEIGHT = 900
    FULL_MAX_HEIGHT = 1600
    TOP_PADDING = 56
    BOTTOM_PADDING = 24

    def compute(self, mode: str, header: ArticleHeader, viewport_width: int,
                viewport_height: int = 844) -> ClipResult:
        normalized_mode = (mode or "full_header").strip().lower()
        if normalized_mode not in {"compact", "full_header"}:
            normalized_mode = "full_header"

        if not header.h1 or header.confidence < 0.3:
            return self._smart_viewport_fallback(viewport_width, viewport_height)

        if normalized_mode == "compact":
            return self._compute_compact(header, viewport_width)

        return self._compute_full_header(header, viewport_width)

    def _compute_compact(self, header: ArticleHeader, viewport_width: int) -> ClipResult:
        top = max(0.0, header.h1.box["top"] - self.TOP_PADDING)
        bottom = header.sapo.box["bottom"] if header.sapo else header.h1.box["bottom"]

        bottom += self.BOTTOM_PADDING
        height = max(1.0, bottom - top)
        is_truncated = False
        if height > self.COMPACT_MAX_HEIGHT:
            height = float(self.COMPACT_MAX_HEIGHT)
            is_truncated = True

        return ClipResult(
            clip={"x": 0.0, "y": top, "width": float(viewport_width), "height": height},
            is_truncated=is_truncated,
            strategy="compact_header",
        )

    def _compute_full_header(self, header: ArticleHeader, viewport_width: int) -> ClipResult:
        top = max(0.0, header.h1.box["top"] - self.TOP_PADDING)
        bottom_candidates = [header.h1.box["bottom"]]
        if header.sapo:
            bottom_candidates.append(header.sapo.box["bottom"])

        bottom = max(bottom_candidates) + self.BOTTOM_PADDING
        height = max(1.0, bottom - top)
        is_truncated = False
        if height > self.FULL_MAX_HEIGHT:
            height = float(self.FULL_MAX_HEIGHT)
            is_truncated = True

        return ClipResult(
            clip={"x": 0.0, "y": top, "width": float(viewport_width), "height": height},
            is_truncated=is_truncated,
            strategy="full_header",
        )

    def _smart_viewport_fallback(self, viewport_width: int, viewport_height: int) -> ClipResult:
        top = 60.0
        bottom = float(max(int(viewport_height), 120))
        height = max(1.0, bottom - top)
        return ClipResult(
            clip={"x": 0.0, "y": top, "width": float(viewport_width), "height": height},
            is_truncated=False,
            strategy="smart_viewport_fallback",
        )
