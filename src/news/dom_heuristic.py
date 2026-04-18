"""
DOM heuristic detector for article header regions.
"""

from dataclasses import dataclass, field
from typing import Dict, List, Optional


@dataclass
class HeaderElement:
    selector: str
    text: str
    src: Optional[str]
    box: Dict[str, float]


@dataclass
class ArticleHeader:
    h1: Optional[HeaderElement] = None
    sapo: Optional[HeaderElement] = None
    time: Optional[HeaderElement] = None
    hero: Optional[HeaderElement] = None
    article: Optional[HeaderElement] = None
    bounding_box: Optional[Dict[str, float]] = None
    elements_found: List[str] = field(default_factory=list)
    confidence: float = 0.0


class DOMHeaderDetector:
    """
    Detect article header elements and compute a bounding region.
    """

    def detect(self, driver, selector_groups: Dict[str, List[str]]) -> ArticleHeader:
        result = ArticleHeader()
        selectors = self._merge_selector_groups(selector_groups)

        payload = driver.execute_script(
            """
            var selectors = arguments[0];
            function textOf(el) {
                return (el && (el.innerText || el.textContent || '') || '')
                    .replace(/\\s+/g, ' ')
                    .trim();
            }
            function directTextOf(el) {
                if (!el || !el.childNodes) return '';
                var parts = [];
                for (var i = 0; i < el.childNodes.length; i++) {
                    var node = el.childNodes[i];
                    if (node.nodeType === Node.TEXT_NODE) {
                        var value = (node.textContent || '').replace(/\\s+/g, ' ').trim();
                        if (value) parts.push(value);
                    }
                }
                return parts.join(' ').replace(/\\s+/g, ' ').trim();
            }
            function normalized(value) {
                return String(value || '').replace(/\\s+/g, ' ').trim().toLowerCase();
            }
            function toBox(el) {
                var rect = el.getBoundingClientRect();
                var scrollY = window.pageYOffset || document.documentElement.scrollTop || 0;
                var scrollX = window.pageXOffset || document.documentElement.scrollLeft || 0;
                return {
                    x: rect.left + scrollX,
                    y: rect.top + scrollY,
                    width: rect.width,
                    height: rect.height,
                    top: rect.top + scrollY,
                    left: rect.left + scrollX,
                    right: rect.right + scrollX,
                    bottom: rect.bottom + scrollY
                };
            }
            function visible(el) {
                if (!el) return false;
                var style = window.getComputedStyle(el);
                if (!style) return false;
                if (style.display === 'none' || style.visibility === 'hidden') return false;
                var rect = el.getBoundingClientRect();
                return rect.width > 0 && rect.height > 0;
            }
            function firstStrictH1() {
                function pick(nodes, scopeLabel) {
                    for (var i = 0; i < nodes.length; i++) {
                        var h1 = nodes[i];
                        if (!visible(h1)) continue;
                        if (h1.querySelector('a')) continue;

                        var direct = directTextOf(h1);
                        var inner = textOf(h1);
                        if (direct.length < 10) continue;
                        if (normalized(direct) !== normalized(inner)) continue;

                        return {
                            selector: 'h1(strict_direct_text:' + scopeLabel + ')',
                            text: direct,
                            src: null,
                            box: toBox(h1)
                        };
                    }
                    return null;
                }

                var articleSelectors = selectors['article'] || [];
                for (var s = 0; s < articleSelectors.length; s++) {
                    var containers = document.querySelectorAll(articleSelectors[s]);
                    for (var c = 0; c < containers.length; c++) {
                        var container = containers[c];
                        if (!visible(container)) continue;
                        var scoped = container.querySelectorAll('h1');
                        var picked = pick(scoped, articleSelectors[s]);
                        if (picked) return picked;
                    }
                }

                return pick(document.querySelectorAll('h1'), 'document');
            }
            function firstMatch(group) {
                if (group === 'h1') {
                    var strictH1 = firstStrictH1();
                    return strictH1;
                }

                var list = selectors[group] || [];
                for (var i = 0; i < list.length; i++) {
                    var nodes = document.querySelectorAll(list[i]);
                    for (var n = 0; n < nodes.length; n++) {
                        var node = nodes[n];
                        if (!visible(node)) continue;
                        var text = textOf(node);
                        if (group === 'h1' && text.length < 10) continue;
                        if (group === 'hero') {
                            var src = node.currentSrc || node.src || '';
                            if (!src) continue;
                            if ((node.naturalWidth || 0) < 200 || (node.naturalHeight || 0) < 120) continue;
                            return {selector: list[i], text: text, src: src, box: toBox(node)};
                        }
                        return {selector: list[i], text: text, src: null, box: toBox(node)};
                    }
                }
                return null;
            }

            return {
                h1: firstMatch('h1'),
                sapo: firstMatch('sapo'),
                time: firstMatch('time'),
                hero: null,
                article: firstMatch('article'),
                viewportWidth: window.innerWidth || document.documentElement.clientWidth || 390
            };
            """,
            selectors,
        ) or {}

        result.h1 = self._to_element(payload.get("h1"))
        result.sapo = self._to_element(payload.get("sapo"))
        result.time = self._to_element(payload.get("time"))
        result.hero = None
        result.article = self._to_element(payload.get("article"))

        if result.h1:
            result.elements_found.append("h1")
        if result.sapo:
            result.elements_found.append("sapo")
        if result.time:
            result.elements_found.append("time")
        if result.article:
            result.elements_found.append("article")

        result.confidence = self._compute_confidence(result)
        result.bounding_box = self._compute_bounding_box(result, float(payload.get("viewportWidth", 390) or 390))
        return result

    def _merge_selector_groups(self, custom_groups: Dict[str, List[str]]) -> Dict[str, List[str]]:
        keys = ["h1", "sapo", "time", "hero", "article"]
        merged = {key: [] for key in keys}

        for key in keys:
            values = (custom_groups or {}).get(key, [])
            for value in values or []:
                cleaned = str(value or "").strip()
                if cleaned and cleaned not in merged[key]:
                    merged[key].append(cleaned)

        return merged

    def _to_element(self, payload) -> Optional[HeaderElement]:
        if not payload:
            return None
        box = payload.get("box") or {}
        if float(box.get("width", 0) or 0) <= 0 or float(box.get("height", 0) or 0) <= 0:
            return None
        return HeaderElement(
            selector=str(payload.get("selector") or ""),
            text=str(payload.get("text") or "").strip(),
            src=payload.get("src"),
            box={k: float(v) for k, v in box.items()},
        )

    def _compute_confidence(self, header: ArticleHeader) -> float:
        score = 0.0
        if header.h1:
            score += 0.4
        if header.sapo:
            score += 0.2
        if header.time:
            score += 0.1
        if header.article:
            score += 0.1
        return min(1.0, score)

    def _compute_bounding_box(self, header: ArticleHeader, viewport_width: float) -> Optional[Dict[str, float]]:
        if not header.h1:
            return None

        top_candidates = [header.h1.box["top"]]
        if header.time:
            top_candidates.append(header.time.box["top"])

        bottom_candidates = [header.h1.box["bottom"]]
        if header.sapo:
            bottom_candidates.append(header.sapo.box["bottom"])

        top = max(0.0, min(top_candidates) - 10.0)
        bottom = max(bottom_candidates)
        height = max(1.0, bottom - top)

        return {
            "x": 0.0,
            "y": top,
            "width": max(1.0, viewport_width),
            "height": height,
            "top": top,
            "bottom": bottom,
        }
