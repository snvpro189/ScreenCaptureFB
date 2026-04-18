"""
News extraction helpers (JSON-LD, OpenGraph and fallback image logic).
"""

import json
import re
from html import unescape
from typing import List, Optional, Tuple


class NewsExtractor:
    """
    Extract hero image and basic metadata from page content.
    """

    JSON_LD_SCRIPT_RE = re.compile(
        r"<script[^>]*type=['\"]application/ld\+json['\"][^>]*>(.*?)</script>",
        re.IGNORECASE | re.DOTALL,
    )
    META_TAG_RE = re.compile(r"<meta\s+[^>]*>", re.IGNORECASE)
    ATTR_RE = re.compile(r"([a-zA-Z_:][-a-zA-Z0-9_:.]*)\s*=\s*(['\"])(.*?)\2", re.DOTALL)

    ARTICLE_TYPES = {
        "newsarticle",
        "article",
        "reportagenewsarticle",
        "blogposting",
    }

    DEFAULT_BLACKLIST = [
        r"logo",
        r"icon",
        r"favicon",
        r"sprite",
        r"avatar",
        r"author",
        r"pixel",
        r"tracking",
        r"ads?[\-_/]",
        r"banner[\-_]?ad",
        r"adsbygoogle",
        r"placeholder",
    ]

    @classmethod
    def extract_hero_image_url(cls, html: str, js_fallback_image: Optional[str] = None,
                               blacklist_patterns: Optional[List[str]] = None) -> Tuple[Optional[str], str]:
        """
        Return (hero_image_url, source_tier).
        """
        patterns = blacklist_patterns or cls.DEFAULT_BLACKLIST

        for url in cls.extract_json_ld_images(html):
            if cls.is_allowed_image_url(url, patterns):
                return url, "json_ld"

        for url in cls.extract_meta_images(html):
            if cls.is_allowed_image_url(url, patterns):
                return url, "meta"

        if js_fallback_image and cls.is_allowed_image_url(js_fallback_image, patterns):
            return js_fallback_image, "dom_fallback"

        return None, "none"

    @classmethod
    def extract_json_ld_images(cls, html: str) -> List[str]:
        """
        Extract image urls from JSON-LD blocks with article-like types.
        """
        urls = []
        for raw_block in cls.JSON_LD_SCRIPT_RE.findall(html or ""):
            parsed = cls._safe_json_load(raw_block)
            if parsed is None:
                continue

            candidates = cls._collect_article_nodes(parsed)
            for node in candidates:
                image_value = node.get("image")
                urls.extend(cls._normalize_image_field(image_value))

        return cls._dedupe(urls)

    @classmethod
    def extract_meta_images(cls, html: str) -> List[str]:
        """
        Extract og:image and twitter:image meta tags.
        """
        urls = []
        for tag in cls.META_TAG_RE.findall(html or ""):
            attrs = cls._parse_attrs(tag)
            key = (attrs.get("property") or attrs.get("name") or "").strip().lower()
            if key in {"og:image", "twitter:image"}:
                content = (attrs.get("content") or "").strip()
                if content:
                    urls.append(unescape(content))

        return cls._dedupe(urls)

    @classmethod
    def is_allowed_image_url(cls, url: str, blacklist_patterns: Optional[List[str]] = None) -> bool:
        if not url or not isinstance(url, str):
            return False

        normalized = url.strip()
        if not normalized:
            return False

        lower = normalized.lower()
        if lower.startswith("data:"):
            return False

        patterns = blacklist_patterns or cls.DEFAULT_BLACKLIST
        for pattern in patterns:
            if re.search(pattern, lower):
                return False

        return True

    @classmethod
    def _safe_json_load(cls, text: str):
        payload = (text or "").strip()
        if not payload:
            return None

        payload = payload.replace("\u0000", "").strip()
        try:
            return json.loads(payload)
        except Exception:
            return None

    @classmethod
    def _collect_article_nodes(cls, payload) -> List[dict]:
        nodes = []

        def walk(node):
            if isinstance(node, dict):
                node_type = node.get("@type")
                types = []
                if isinstance(node_type, str):
                    types = [node_type]
                elif isinstance(node_type, list):
                    types = [str(item) for item in node_type]

                normalized_types = {item.strip().lower() for item in types if str(item).strip()}
                if normalized_types.intersection(cls.ARTICLE_TYPES):
                    nodes.append(node)

                if "@graph" in node:
                    walk(node["@graph"])

                for value in node.values():
                    if isinstance(value, (dict, list)):
                        walk(value)

            elif isinstance(node, list):
                for item in node:
                    walk(item)

        walk(payload)
        return nodes

    @classmethod
    def _normalize_image_field(cls, value) -> List[str]:
        urls = []
        if isinstance(value, str):
            urls.append(unescape(value.strip()))
        elif isinstance(value, dict):
            url = value.get("url") or value.get("contentUrl")
            if isinstance(url, str) and url.strip():
                urls.append(unescape(url.strip()))
        elif isinstance(value, list):
            for item in value:
                urls.extend(cls._normalize_image_field(item))
        return urls

    @classmethod
    def _parse_attrs(cls, tag: str) -> dict:
        attrs = {}
        for name, _, value in cls.ATTR_RE.findall(tag or ""):
            attrs[name.lower()] = unescape(value.strip())
        return attrs

    @staticmethod
    def _dedupe(values: List[str]) -> List[str]:
        seen = set()
        result = []
        for value in values:
            cleaned = (value or "").strip()
            if not cleaned:
                continue
            if cleaned in seen:
                continue
            seen.add(cleaned)
            result.append(cleaned)
        return result
