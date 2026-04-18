"""
Site adapters for news capture workflow.
"""

from dataclasses import dataclass, field
from typing import Dict, List, Optional
from urllib.parse import urlparse


@dataclass
class AdapterSelectors:
    h1: List[str] = field(default_factory=list)
    sapo: List[str] = field(default_factory=list)
    time: List[str] = field(default_factory=list)
    hero: List[str] = field(default_factory=list)
    article: List[str] = field(default_factory=list)


class BaseNewsAdapter:
    """
    Base adapter interface.
    """

    domain_patterns: List[str] = []

    def pre_cleanup_script(self) -> Optional[str]:
        return None

    def post_cleanup_script(self) -> Optional[str]:
        return None

    def selectors(self) -> AdapterSelectors:
        return AdapterSelectors()


class VnExpressAdapter(BaseNewsAdapter):
    domain_patterns = ["vnexpress.net"]

    def pre_cleanup_script(self) -> Optional[str]:
        return """
            document.querySelectorAll('.header_ads_498, .ads_wrapper, #adsTop')
                .forEach(function(el){ el.remove(); });
        """

    def selectors(self) -> AdapterSelectors:
        return AdapterSelectors(
            h1=["h1.title-detail"],
            sapo=["p.short_intro", "p.description"],
            time=[".date"],
            hero=["article.fck_detail picture img"],
            article=["article#article_detail", ".article_body", "article.section.article_detail.page-detail.detail-photo"],
        )


class TuoiTreAdapter(BaseNewsAdapter):
    domain_patterns = ["tuoitre.vn"]

    def pre_cleanup_script(self) -> Optional[str]:
        return """
            document.querySelectorAll('#sticker-header, .VCSortableIn498')
                .forEach(function(el){ el.remove(); });
        """

    def selectors(self) -> AdapterSelectors:
        return AdapterSelectors(
            h1=["h1.detail-title"],
            sapo=["h2.detail-sapo"],
            time=["time"],
            hero=[".detail-content figure img"],
            article=[".detail-content"],
        )


class ThanhNienAdapter(BaseNewsAdapter):
    domain_patterns = ["thanhnien.vn"]

    def selectors(self) -> AdapterSelectors:
        return AdapterSelectors(
            h1=["h1.detail__title"],
            sapo=["div.detail__summary"],
            time=["time"],
            hero=["div.detail__content figure img"],
            article=["div.detail__content"],
        )


class VietnamNetAdapter(BaseNewsAdapter):
    domain_patterns = ["vietnamnet.vn"]

    def selectors(self) -> AdapterSelectors:
        return AdapterSelectors(
            h1=["h1.content-detail-title"],
            sapo=["h2.sapo"],
            time=["time"],
            hero=[".maincontent figure img"],
            article=[".maincontent"],
        )


class DanTriAdapter(BaseNewsAdapter):
    domain_patterns = ["dantri.com.vn", "dantri.vn"]

    def selectors(self) -> AdapterSelectors:
        return AdapterSelectors(
            h1=["h1.title-page"],
            sapo=["h2.singular-sapo"],
            time=["time"],
            hero=[".singular-content figure img"],
            article=[".singular-container"],
        )


ADAPTERS = [
    VnExpressAdapter(),
    TuoiTreAdapter(),
    ThanhNienAdapter(),
    VietnamNetAdapter(),
    DanTriAdapter(),
]


def get_adapter(url: str) -> Optional[BaseNewsAdapter]:
    parsed = urlparse(url or "")
    domain = (parsed.netloc or "").lower()
    if domain.startswith("www."):
        domain = domain[4:]

    for adapter in ADAPTERS:
        for pattern in adapter.domain_patterns:
            normalized = pattern.lower()
            if domain == normalized or domain.endswith(f".{normalized}"):
                return adapter

    return None


def merge_selectors(default_selectors: Dict[str, List[str]],
                    adapter_selectors: Optional[AdapterSelectors]) -> Dict[str, List[str]]:
    """
    Merge adapter selectors into default selector groups.
    """
    if adapter_selectors is None:
        return default_selectors

    merged = {key: list(values or []) for key, values in (default_selectors or {}).items()}
    adapter_map = {
        "h1": adapter_selectors.h1,
        "sapo": adapter_selectors.sapo,
        "time": adapter_selectors.time,
        "hero": adapter_selectors.hero,
        "article": adapter_selectors.article,
    }
    for key, values in adapter_map.items():
        existing = merged.get(key, [])
        for value in values or []:
            cleaned = str(value or "").strip()
            if cleaned and cleaned not in existing:
                existing.insert(0, cleaned)
        merged[key] = existing

    return merged
