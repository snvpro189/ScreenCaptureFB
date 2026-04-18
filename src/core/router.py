"""
Source routing for unified capture API.
"""

from urllib.parse import urlparse

FACEBOOK_DOMAINS = {"facebook.com", "m.facebook.com", "mbasic.facebook.com", "fb.com"}


def resolve_source(url: str, preferred_source: str = "auto") -> str:
    """
    Resolve source by preferred option and URL domain.
    """
    source = (preferred_source or "auto").strip().lower()
    if source in {"facebook", "news"}:
        return source

    parsed = urlparse(url or "")
    domain = (parsed.netloc or "").strip().lower()
    if domain.startswith("www."):
        domain = domain[4:]

    if domain in FACEBOOK_DOMAINS:
        return "facebook"

    return "news"
