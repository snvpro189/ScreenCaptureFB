"""
Shared image collection and download pipeline for news workflows.
"""

from dataclasses import dataclass, field
from io import BytesIO
from pathlib import Path
import urllib.error
import urllib.request
from typing import Dict, List, Optional
from urllib.parse import urljoin, urlparse

from PIL import Image

from ..utils.validators import sanitize_filename
from .extractor import NewsExtractor


@dataclass
class NewsImageCandidate:
    url: str
    source: str
    kind: str
    width: int = 0
    height: int = 0
    top: float = 0.0
    selector: str = ""


@dataclass
class CollectedNewsImages:
    hero_image_url: Optional[str] = None
    hero_image_source: Optional[str] = None
    article_image_urls: List[str] = field(default_factory=list)
    hero_candidate: Optional[NewsImageCandidate] = None
    article_candidates: List[NewsImageCandidate] = field(default_factory=list)


@dataclass
class DownloadedNewsImages:
    hero_image_file: Optional[str] = None
    article_image_files: List[str] = field(default_factory=list)


class NewsImageCollector:
    """
    Collect hero and article image URLs using shared DOM and HTML heuristics.
    """

    def collect(self, driver, current_url: str, selector_groups: Dict[str, List[str]],
                header, blacklist_patterns: Optional[List[str]] = None,
                max_article_images: int = 3, min_width: int = 200,
                min_height: int = 150) -> CollectedNewsImages:
        patterns = blacklist_patterns or NewsExtractor.DEFAULT_BLACKLIST
        html = str(getattr(driver, "page_source", "") or "")
        dom_payload = self._collect_dom_candidates(
            driver=driver,
            current_url=current_url,
            selector_groups=selector_groups,
            h1_bottom=float(getattr(getattr(header, "h1", None), "box", {}).get("bottom", 0.0) or 0.0),
            min_width=min_width,
            min_height=min_height,
            blacklist_patterns=patterns,
        )

        dom_hero = self._to_candidate(dom_payload.get("hero"))
        hero_url, hero_source = NewsExtractor.extract_hero_image_url(
            html,
            js_fallback_image=dom_hero.url if dom_hero else None,
            blacklist_patterns=patterns,
        )
        if hero_url:
            hero_url = self._normalize_url(hero_url, current_url)

        hero_candidate = None
        if dom_hero and hero_url and self._same_url(dom_hero.url, hero_url):
            hero_candidate = NewsImageCandidate(
                url=hero_url,
                source=hero_source,
                kind="hero",
                width=dom_hero.width,
                height=dom_hero.height,
                top=dom_hero.top,
                selector=dom_hero.selector,
            )
        elif hero_url:
            hero_candidate = NewsImageCandidate(url=hero_url, source=hero_source, kind="hero")

        article_candidates = []
        seen = set()
        for raw_item in dom_payload.get("article_images", []) or []:
            candidate = self._to_candidate(raw_item)
            if not candidate:
                continue
            if not NewsExtractor.is_allowed_image_url(candidate.url, patterns):
                continue
            if hero_url and self._same_url(candidate.url, hero_url):
                continue
            key = self._dedupe_key(candidate.url)
            if key in seen:
                continue
            seen.add(key)
            article_candidates.append(candidate)
            if len(article_candidates) >= max(0, int(max_article_images or 0)):
                break

        return CollectedNewsImages(
            hero_image_url=hero_url,
            hero_image_source=hero_source if hero_url else None,
            article_image_urls=[item.url for item in article_candidates],
            hero_candidate=hero_candidate,
            article_candidates=article_candidates,
        )

    def _collect_dom_candidates(self, driver, current_url: str, selector_groups: Dict[str, List[str]],
                                h1_bottom: float, min_width: int, min_height: int,
                                blacklist_patterns: List[str]) -> dict:
        payload = driver.execute_script(
            """
            var selectors = arguments[0] || {};
            var currentUrl = arguments[1] || '';
            var h1Bottom = Number(arguments[2] || 0);
            var minWidth = Number(arguments[3] || 200);
            var minHeight = Number(arguments[4] || 150);
            var blacklistPatterns = arguments[5] || [];

            function absUrl(raw) {
                if (!raw) return '';
                try {
                    return new URL(String(raw), currentUrl || document.location.href).href;
                } catch (err) {
                    return String(raw || '').trim();
                }
            }
            function textOf(el) {
                return String((el && (el.innerText || el.textContent || '')) || '')
                    .replace(/\\s+/g, ' ')
                    .trim()
                    .toLowerCase();
            }
            function attrText(el) {
                return [
                    el.tagName || '',
                    el.className || '',
                    el.id || '',
                    el.getAttribute && el.getAttribute('role') || '',
                    el.getAttribute && el.getAttribute('aria-label') || '',
                    el.getAttribute && el.getAttribute('data-testid') || '',
                    el.getAttribute && el.getAttribute('data-component') || ''
                ].join(' ').toLowerCase();
            }
            function visible(el) {
                if (!el) return false;
                var style = window.getComputedStyle(el);
                if (!style) return false;
                if (style.display === 'none' || style.visibility === 'hidden' || Number(style.opacity || 1) === 0) return false;
                var rect = el.getBoundingClientRect();
                return rect.width > 0 && rect.height > 0;
            }
            function resolveH1(container) {
                var scoped = container ? container.querySelectorAll('h1') : [];
                for (var i = 0; i < scoped.length; i++) {
                    if (visible(scoped[i])) return scoped[i];
                }
                var all = document.querySelectorAll('h1');
                for (var j = 0; j < all.length; j++) {
                    if (visible(all[j])) return all[j];
                }
                return null;
            }
            function docBox(el) {
                var rect = el.getBoundingClientRect();
                var scrollY = window.pageYOffset || document.documentElement.scrollTop || 0;
                var scrollX = window.pageXOffset || document.documentElement.scrollLeft || 0;
                return {
                    top: rect.top + scrollY,
                    left: rect.left + scrollX,
                    width: rect.width,
                    height: rect.height
                };
            }
            function imgUrl(el) {
                if (!el) return '';
                var anchor = el.closest('a');
                var value =
                    (anchor && anchor.getAttribute('data-image')) ||
                    el.getAttribute('data-original-3x') ||
                    el.getAttribute('data-original') ||
                    el.currentSrc ||
                    el.src ||
                    el.getAttribute('data-src') ||
                    el.getAttribute('data-original-2x') ||
                    '';
                if (!value) {
                    var srcset = el.getAttribute('srcset') || '';
                    if (srcset) {
                        value = srcset.split(',')[0].trim().split(' ')[0].trim();
                    }
                }
                return absUrl(value);
            }
            function urlSizeLooksTooSmall(raw) {
                try {
                    var parsed = new URL(String(raw || ''), currentUrl || document.location.href);
                    var w = Number(parsed.searchParams.get('w') || 0);
                    var h = Number(parsed.searchParams.get('h') || 0);
                    if (w > 0 && w < minWidth) return true;
                    if (h > 0 && h < minHeight) return true;
                    return false;
                } catch (err) {
                    return false;
                }
            }
            function hasBlacklistedUrl(raw) {
                var lower = String(raw || '').toLowerCase();
                if (!lower || lower.indexOf('data:') === 0) return true;
                for (var i = 0; i < blacklistPatterns.length; i++) {
                    var pattern = blacklistPatterns[i];
                    try {
                        if (new RegExp(pattern, 'i').test(lower)) return true;
                    } catch (err) {
                        if (lower.indexOf(String(pattern || '').toLowerCase()) >= 0) return true;
                    }
                }
                return false;
            }
            function hasNavSignal(el) {
                if (!el) return false;
                var hay = attrText(el);
                return [
                    'nav',
                    'navigation',
                    'menu',
                    'breadcrumb',
                    'breadcrumbs',
                    'tabbar',
                    'toolbar',
                    'topbar'
                ].some(function(token) { return hay.indexOf(token) >= 0; });
            }
            function isExcluded(el) {
                if (!el) return true;
                if (el.closest('header, nav, footer, aside')) return true;
                if (el.closest('.thumb_img, [class*="thumb_"], [class*="thumb-"]')) return true;
                var parent = el.parentElement;
                while (parent) {
                    if (hasNavSignal(parent) && parent.querySelectorAll('a').length > 0) return true;
                    parent = parent.parentElement;
                }
                return false;
            }
            function isAfterAnchor(anchor, el) {
                if (!anchor || !el) return true;
                if (anchor === el) return false;
                var relation = anchor.compareDocumentPosition(el);
                return Boolean(relation & Node.DOCUMENT_POSITION_FOLLOWING);
            }
            function toCandidate(el, source, kind, anchor) {
                var url = imgUrl(el);
                if (!url || hasBlacklistedUrl(url)) return null;
                if (urlSizeLooksTooSmall(url)) return null;
                if (isExcluded(el)) return null;
                var dimsWidth = Number(el.naturalWidth || el.width || el.clientWidth || 0);
                var dimsHeight = Number(el.naturalHeight || el.height || el.clientHeight || 0);
                if (dimsWidth < minWidth || dimsHeight < minHeight) return null;
                var box = docBox(el);
                var top = Number(box.top || 0);
                var afterAnchor = isAfterAnchor(anchor, el);
                if (!afterAnchor) return null;
                if (top > 0 && top + 1 < h1Bottom) return null;
                return {
                    url: url,
                    source: source,
                    kind: kind,
                    width: dimsWidth,
                    height: dimsHeight,
                    top: top,
                    selector: (el.tagName || '').toLowerCase()
                };
            }
            function resolveContainer() {
                var articleSelectors = selectors.article || [];
                for (var i = 0; i < articleSelectors.length; i++) {
                    var found = document.querySelectorAll(articleSelectors[i]);
                    for (var j = 0; j < found.length; j++) {
                        if (visible(found[j])) return found[j];
                    }
                }
                var h1 = document.querySelector('h1');
                if (h1) {
                    var cur = h1.parentElement;
                    while (cur) {
                        var tag = (cur.tagName || '').toLowerCase();
                        var attrs = attrText(cur);
                        var looksLikeArticle = (
                            tag === 'article' ||
                            tag === 'main' ||
                            attrs.indexOf('article_detail') >= 0 ||
                            attrs.indexOf('page-detail') >= 0 ||
                            attrs.indexOf('article_body') >= 0 ||
                            attrs.indexOf('fck_detail') >= 0
                        );
                        var disallowed = tag === 'header' || tag === 'nav' || tag === 'footer';
                        if (looksLikeArticle && !disallowed) return cur;
                        cur = cur.parentElement;
                    }
                }
                return document.body;
            }
            function findHero(container) {
                var anchor = resolveH1(container);
                var heroSelectors = selectors.hero || [];
                for (var i = 0; i < heroSelectors.length; i++) {
                    var nodes = document.querySelectorAll(heroSelectors[i]);
                    for (var j = 0; j < nodes.length; j++) {
                        var candidate = toCandidate(nodes[j], 'selector', 'hero', anchor);
                        if (candidate) return candidate;
                    }
                }

                var fallbackNodes = container.querySelectorAll('figure img, picture img, img');
                var best = null;
                for (var k = 0; k < fallbackNodes.length; k++) {
                    var item = toCandidate(fallbackNodes[k], 'dom', 'hero', anchor);
                    if (!item) continue;
                    if (!best) {
                        best = item;
                        continue;
                    }
                    var bestArea = Number(best.width || 0) * Number(best.height || 0);
                    var nextArea = Number(item.width || 0) * Number(item.height || 0);
                    if (item.top < best.top || (item.top === best.top && nextArea > bestArea)) {
                        best = item;
                    }
                }
                return best;
            }
            function findArticleImages(container) {
                var anchor = resolveH1(container);
                var result = [];
                var nodes = container.querySelectorAll('figure img, picture img, img');
                for (var i = 0; i < nodes.length; i++) {
                    var candidate = toCandidate(nodes[i], 'dom', 'article', anchor);
                    if (candidate) result.push(candidate);
                }
                result.sort(function(a, b) {
                    var aTop = a.top <= 0 ? Number.MAX_SAFE_INTEGER : a.top;
                    var bTop = b.top <= 0 ? Number.MAX_SAFE_INTEGER : b.top;
                    if (aTop !== bTop) return aTop - bTop;
                    return (b.width * b.height) - (a.width * a.height);
                });
                return result;
            }

            var container = resolveContainer();
            return {
                hero: findHero(container),
                article_images: findArticleImages(container)
            };
            """,
            selector_groups or {},
            current_url,
            float(h1_bottom or 0.0),
            int(min_width),
            int(min_height),
            list(blacklist_patterns or []),
        ) or {}
        return payload if isinstance(payload, dict) else {}

    def _to_candidate(self, payload) -> Optional[NewsImageCandidate]:
        if not payload or not isinstance(payload, dict):
            return None
        url = str(payload.get("url") or "").strip()
        if not url:
            return None
        return NewsImageCandidate(
            url=url,
            source=str(payload.get("source") or "").strip() or "dom",
            kind=str(payload.get("kind") or "").strip() or "article",
            width=max(0, int(float(payload.get("width", 0) or 0))),
            height=max(0, int(float(payload.get("height", 0) or 0))),
            top=float(payload.get("top", 0.0) or 0.0),
            selector=str(payload.get("selector") or "").strip(),
        )

    def _normalize_url(self, url: str, current_url: str) -> str:
        return urljoin(current_url or "", str(url or "").strip())

    def _same_url(self, first: str, second: str) -> bool:
        return self._dedupe_key(first) == self._dedupe_key(second)

    def _dedupe_key(self, url: str) -> str:
        parsed = urlparse(str(url or "").strip())
        return parsed._replace(fragment="").geturl()


class NewsImageDownloader:
    """
    Download collected news images with browser headers/cookies when possible.
    """

    CONTENT_TYPE_EXTENSION = {
        "image/jpeg": ".jpg",
        "image/jpg": ".jpg",
        "image/png": ".png",
        "image/webp": ".webp",
        "image/gif": ".gif",
        "image/avif": ".avif",
    }

    def download(self, driver, save_path: Path, collected: CollectedNewsImages,
                 should_download: bool, max_size_mb: float = 5.0, timeout: int = 20,
                 min_width: int = 200, min_height: int = 150,
                 warnings: Optional[List[str]] = None) -> DownloadedNewsImages:
        warnings = warnings if warnings is not None else []
        if not should_download:
            return DownloadedNewsImages()

        result = DownloadedNewsImages()
        if collected.hero_image_url:
            result.hero_image_file = self._download_one(
                driver=driver,
                url=collected.hero_image_url,
                save_path=save_path,
                stem="hero_001",
                max_size_mb=max_size_mb,
                timeout=timeout,
                min_width=min_width,
                min_height=min_height,
                warnings=warnings,
                warning_prefix="hero",
            )

        for index, url in enumerate(collected.article_image_urls, start=1):
            downloaded = self._download_one(
                driver=driver,
                url=url,
                save_path=save_path,
                stem=f"article_{index:03d}",
                max_size_mb=max_size_mb,
                timeout=timeout,
                min_width=min_width,
                min_height=min_height,
                warnings=warnings,
                warning_prefix="article_image",
            )
            if downloaded:
                result.article_image_files.append(downloaded)

        return result

    def _download_one(self, driver, url: str, save_path: Path, stem: str,
                      max_size_mb: float, timeout: int, min_width: int, min_height: int,
                      warnings: List[str], warning_prefix: str) -> Optional[str]:
        try:
            headers = self._build_headers(driver, url)
            request = urllib.request.Request(url, headers=headers)
            max_bytes = max(1, int(float(max_size_mb or 0.0) * 1024 * 1024))

            with urllib.request.urlopen(request, timeout=max(1, int(timeout or 20))) as response:
                content_type = str(response.headers.get("Content-Type") or "").split(";")[0].strip().lower()
                if not content_type.startswith("image/"):
                    warnings.append(f"{warning_prefix}_download_not_image")
                    return None

                content_length = response.headers.get("Content-Length")
                if content_length and int(content_length) > max_bytes:
                    warnings.append(f"{warning_prefix}_download_too_large")
                    return None

                data = self._read_limited(response, max_bytes=max_bytes)
                if data is None:
                    warnings.append(f"{warning_prefix}_download_too_large")
                    return None

            data, content_type = self._normalize_download_format(
                data=data,
                content_type=content_type,
                warnings=warnings,
                warning_prefix=warning_prefix,
            )
            if not self._has_minimum_dimensions(data, min_width=min_width, min_height=min_height):
                warnings.append(f"{warning_prefix}_download_too_small")
                return None

            extension = self._guess_extension(url, content_type)
            filename = sanitize_filename(f"{stem}{extension}") or f"{stem}{extension}"
            filepath = save_path / filename
            with open(filepath, "wb") as f:
                f.write(data)
            return str(filepath)

        except urllib.error.HTTPError:
            warnings.append(f"{warning_prefix}_download_http_error")
        except urllib.error.URLError:
            warnings.append(f"{warning_prefix}_download_url_error")
        except Exception:
            warnings.append(f"{warning_prefix}_download_failed")
        return None

    def _build_headers(self, driver, url: str) -> Dict[str, str]:
        headers = {
            "Accept": "image/jpeg,image/png,image/*,*/*;q=0.8",
            "Referer": str(getattr(driver, "current_url", "") or url or ""),
        }

        try:
            user_agent = driver.execute_script("return navigator.userAgent") or ""
            if user_agent:
                headers["User-Agent"] = str(user_agent)
        except Exception:
            pass

        try:
            cookies = driver.get_cookies() or []
            if isinstance(cookies, list):
                cookie_header = "; ".join(
                    f"{item.get('name')}={item.get('value')}"
                    for item in cookies
                    if item.get("name") and item.get("value") is not None
                )
                if cookie_header:
                    headers["Cookie"] = cookie_header
        except Exception:
            pass

        return headers

    def _normalize_download_format(self, data: bytes, content_type: str,
                                   warnings: List[str], warning_prefix: str) -> tuple[bytes, str]:
        normalized = str(content_type or "").strip().lower()
        if normalized not in {"image/webp", "image/avif"}:
            return data, normalized

        converted = self._convert_to_jpeg(data)
        if converted:
            warnings.append(f"{warning_prefix}_converted_to_jpg")
            return converted, "image/jpeg"

        return data, normalized

    def _convert_to_jpeg(self, data: bytes) -> Optional[bytes]:
        try:
            with Image.open(BytesIO(data)) as image:
                frame = image.convert("RGBA") if image.mode not in {"RGB", "RGBA"} else image.copy()
                if frame.mode == "RGBA":
                    background = Image.new("RGB", frame.size, (255, 255, 255))
                    background.paste(frame, mask=frame.getchannel("A"))
                    output_image = background
                else:
                    output_image = frame.convert("RGB")

                buffer = BytesIO()
                output_image.save(buffer, format="JPEG", quality=95)
                return buffer.getvalue()
        except Exception:
            return None

    def _read_limited(self, response, max_bytes: int) -> Optional[bytes]:
        chunks = []
        total = 0
        while True:
            chunk = response.read(64 * 1024)
            if not chunk:
                break
            total += len(chunk)
            if total > max_bytes:
                return None
            chunks.append(chunk)
        return b"".join(chunks)

    def _has_minimum_dimensions(self, data: bytes, min_width: int, min_height: int) -> bool:
        try:
            with Image.open(BytesIO(data)) as image:
                width, height = image.size
                return width >= max(1, int(min_width or 1)) and height >= max(1, int(min_height or 1))
        except Exception:
            return False

    def _guess_extension(self, url: str, content_type: str) -> str:
        if content_type in self.CONTENT_TYPE_EXTENSION:
            return self.CONTENT_TYPE_EXTENSION[content_type]

        path = urlparse(str(url or "").strip()).path.lower()
        for extension in [".jpg", ".jpeg", ".png", ".webp", ".gif", ".avif"]:
            if path.endswith(extension):
                return ".jpg" if extension == ".jpeg" else extension
        return ".jpg"
