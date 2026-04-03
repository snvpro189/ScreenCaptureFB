"""
Module xử lý DOM Facebook - Tách riêng để dễ bảo trì
"""

import logging
from selenium.webdriver.common.by import By
from selenium.common.exceptions import NoSuchElementException


class FacebookDOMHandler:
    """
    Xử lý các thao tác với DOM Facebook
    """
    
    def __init__(self, driver, selectors: dict):
        """
        Khởi tạo FacebookDOMHandler
        
        Tham số:
            driver: Selenium WebDriver instance
            selectors: Dictionary chứa các selector từ config
        """
        self.driver = driver
        self.selectors = selectors
        self.logger = logging.getLogger("FacebookScreenshot.DOMHandler")
    
    def get_post_container(self, include_title: bool = False):
        """
        Lấy container bài viết
        
        Tham số:
            include_title: Có bao gồm tiêu đề "Bài viết của..." không
        
        Trả về:
            WebElement của container bài viết
        """
        xpath = (self.selectors.get('post_container_full') if include_title 
                else self.selectors.get('post_container_content'))
        
        try:
            return self.driver.find_element(By.XPATH, xpath)
        except NoSuchElementException:
            self.logger.warning(f"Không tìm thấy container bài viết")
            return None
    
    def find_element_safe(self, xpath: str, parent=None):
        """
        Tìm element an toàn (không throw exception)
        
        Tham số:
            xpath: XPath selector
            parent: Element cha (None = tìm từ driver)
        
        Trả về:
            WebElement hoặc None
        """
        try:
            if parent:
                return parent.find_element(By.XPATH, xpath)
            else:
                return self.driver.find_element(By.XPATH, xpath)
        except NoSuchElementException:
            return None

    def find_elements_safe(self, xpath: str, parent=None):
        """
        Tìm nhiều elements an toàn

        Tham số:
            xpath: XPath selector
            parent: Element cha (None = tìm từ driver)

        Trả về:
            List các WebElement (rỗng nếu không tìm thấy)
        """
        try:
            if parent:
                return parent.find_elements(By.XPATH, xpath)
            else:
                return self.driver.find_elements(By.XPATH, xpath)
        except Exception:
            return []

    def find_target_comment_element(self, comment_id: str):
        """
        Tìm element bình luận mục tiêu dựa trên comment_id/reply_comment_id trong DOM.

        Trả về:
            WebElement hoặc None
        """
        if not comment_id:
            return None

        results = self.find_target_comment_elements([comment_id])
        return results.get(str(comment_id))

    @staticmethod
    def _build_find_target_comment_details_script() -> str:
        """Tạo script JS tìm comment container hẹp nhất thay vì ôm cả post."""
        return """
        var ids = arguments[0] || [];
        var maxTextLength = arguments[1] || 240;
        var maxHtmlLength = arguments[2] || 600;

        function decodeHref(href) {
            try {
                return decodeURIComponent(href || '');
            } catch (e) {
                return href || '';
            }
        }

        function parseHrefInfo(rawHref, depth) {
            if (!rawHref) return null;
            if ((depth || 0) > 2) return null;
            try {
                var url = new URL(rawHref, window.location.origin);
                var nextUrl = url.searchParams.get('next') || '';
                var nested = nextUrl ? parseHrefInfo(nextUrl, (depth || 0) + 1) : null;
                return {
                    href: url.href,
                    pathname: (url.pathname || '').toLowerCase(),
                    hostname: (url.hostname || '').toLowerCase(),
                    commentId: url.searchParams.get('comment_id') || (nested ? nested.commentId : null),
                    replyCommentId: url.searchParams.get('reply_comment_id') || (nested ? nested.replyCommentId : null),
                    next: nextUrl,
                    nestedHref: nested ? nested.href : ''
                };
            } catch (e) {
                return null;
            }
        }

        function isLoginHref(info) {
            if (!info) return false;
            return (
                info.pathname.indexOf('/login') !== -1 ||
                info.pathname.indexOf('/checkpoint') !== -1 ||
                info.pathname.indexOf('/recover') !== -1
            );
        }

        function isMatchingCommentHref(info, commentId) {
            if (!info) return false;
            if (isLoginHref(info)) return false;
            if (info.hostname.indexOf('facebook.com') === -1 && info.hostname.indexOf('fb.com') === -1) {
                return false;
            }
            return (
                String(info.commentId || '') === commentId ||
                String(info.replyCommentId || '') === commentId
            );
        }

        function compactText(value, limit) {
            return String(value || '').replace(/\\s+/g, ' ').trim().slice(0, limit);
        }

        function rectToObject(rect) {
            if (!rect) return null;
            return {
                top: rect.top,
                bottom: rect.bottom,
                left: rect.left,
                right: rect.right,
                width: rect.width,
                height: rect.height
            };
        }

        function unionRects(a, b) {
            if (!a) return b ? rectToObject(b) : null;
            if (!b) return rectToObject(a);
            return {
                top: Math.min(a.top, b.top),
                bottom: Math.max(a.bottom, b.bottom),
                left: Math.min(a.left, b.left),
                right: Math.max(a.right, b.right),
                width: Math.max(a.right, b.right) - Math.min(a.left, b.left),
                height: Math.max(a.bottom, b.bottom) - Math.min(a.top, b.top)
            };
        }

        function isExcludedContainer(node) {
            if (!node || node === document.body || node === document.documentElement) {
                return true;
            }

            var tag = String(node.tagName || '').toLowerCase();
            var role = String(node.getAttribute && node.getAttribute('role') || '').toLowerCase();

            if (tag === 'a' || tag === 'button' || tag === 'svg' || tag === 'path') {
                return true;
            }

            return (
                role === 'button' ||
                role === 'dialog' ||
                role === 'main' ||
                role === 'banner' ||
                role === 'navigation'
            );
        }

        function countMatchingCommentAnchors(root, commentId, limit) {
            if (!root || !root.querySelectorAll) return 0;

            var maxCount = limit || 999;
            var anchors = root.querySelectorAll('a[href]');
            var count = 0;

            for (var i = 0; i < anchors.length; i++) {
                var hrefInfo = parseHrefInfo(decodeHref(anchors[i].getAttribute('href')), 0);
                if (!isMatchingCommentHref(hrefInfo, commentId)) continue;
                count += 1;
                if (count >= maxCount) break;
            }

            return count;
        }

        function inspectCommentCandidate(node, commentId, depth, viewportWidth, viewportHeight) {
            if (!node || isExcludedContainer(node) || !node.getBoundingClientRect) {
                return null;
            }

            var rect = node.getBoundingClientRect();
            if (!rect || rect.width < 180 || rect.height < 32) {
                return null;
            }

            var descendantArticleCount = node.querySelectorAll ? node.querySelectorAll('div[role="article"]').length : 0;
            var commentLinkCount = countMatchingCommentAnchors(node, commentId, 8);
            var textLength = compactText(node.innerText || node.textContent, 2400).length;
            var role = String(node.getAttribute && node.getAttribute('role') || '').toLowerCase();
            var tag = String(node.tagName || '').toLowerCase();
            var tightEnough = (
                rect.width >= Math.min(220, viewportWidth * 0.3) &&
                rect.height >= 48 &&
                rect.height <= viewportHeight * 0.78 &&
                descendantArticleCount <= 1 &&
                commentLinkCount <= 3 &&
                textLength <= 2200
            );

            var score = 0;
            score += Math.max(0, 320 - (depth * 36));
            score += Math.max(0, 720 - Math.min(rect.height, 720)) * 0.45;
            score += Math.min(rect.width, viewportWidth) * 0.18;

            if (tag === 'li') {
                score += 80;
            }
            if (role === 'article') {
                score += 35;
            }
            if (rect.height <= viewportHeight * 0.66) {
                score += 140;
            }
            if (rect.height > viewportHeight * 0.9) {
                score -= 900;
            }
            if (rect.width > viewportWidth * 0.98) {
                score -= 180;
            }

            score -= descendantArticleCount * 260;
            if (commentLinkCount > 1) {
                score -= (commentLinkCount - 1) * 140;
            }
            if (textLength > 1200) {
                score -= Math.min(220, (textLength - 1200) * 0.08);
            }

            return {
                element: node,
                rect: rect,
                tight: tightEnough,
                score: score,
                depth: depth,
                comment_link_count: commentLinkCount,
                descendant_article_count: descendantArticleCount
            };
        }

        function findAnchorMetaRect(container, anchor, containerRect) {
            if (!container || !anchor || !containerRect) return null;

            var current = anchor;
            var best = null;
            while (current && current !== container) {
                if (!current.getBoundingClientRect) {
                    current = current.parentElement;
                    continue;
                }

                var rect = current.getBoundingClientRect();
                if (
                    rect &&
                    rect.width > 0 &&
                    rect.height > 0 &&
                    rect.width <= containerRect.width * 0.55 &&
                    rect.height <= 36
                ) {
                    best = rectToObject(rect);
                }
                current = current.parentElement;
            }

            return best;
        }

        function findMainContentRect(container, anchor, containerRect, anchorRect) {
            if (!container || !containerRect || !container.querySelectorAll) return null;

            var descendants = container.querySelectorAll('div, span, li, ul');
            var best = null;
            var bestScore = -Infinity;

            for (var i = 0; i < descendants.length; i++) {
                var node = descendants[i];
                if (!node || node === anchor || !node.getBoundingClientRect) continue;
                if (node.querySelector && node.querySelector('a[href*="/login/"]')) continue;

                var rect = node.getBoundingClientRect();
                if (!rect || rect.width < 80 || rect.height < 20) continue;
                if (rect.width > containerRect.width * 0.82) continue;
                if (rect.height > Math.max(containerRect.height * 0.92, 180)) continue;

                var text = compactText(node.innerText || node.textContent, 400);
                if (!text || text.length < 8) continue;

                var score = 0;
                score += Math.min(rect.width, 320) * 0.8;
                score += Math.min(rect.height, 140) * 2.1;
                score += Math.min(text.length, 120) * 2.4;

                if (anchorRect) {
                    var verticalDistance = Math.abs(rect.bottom - anchorRect.top);
                    score -= Math.min(220, verticalDistance * 1.1);
                    if (rect.top <= anchorRect.top && rect.bottom >= anchorRect.top - 6) {
                        score += 80;
                    }
                }

                if (node.contains && node.contains(anchor)) {
                    score -= 120;
                }
                if (rect.width > containerRect.width * 0.68) {
                    score -= (rect.width - (containerRect.width * 0.68)) * 1.4;
                }

                if (score > bestScore) {
                    best = rectToObject(rect);
                    bestScore = score;
                }
            }

            return best;
        }

        function applyFocusRectMetadata(container, containerRect, focusRect) {
            if (!container || !container.setAttribute || !containerRect) return;

            var attrs = [
                'data-fb-target-focus-top',
                'data-fb-target-focus-right',
                'data-fb-target-focus-bottom',
                'data-fb-target-focus-left',
                'data-fb-target-focus-width',
                'data-fb-target-focus-height'
            ];

            for (var i = 0; i < attrs.length; i++) {
                container.removeAttribute(attrs[i]);
            }

            if (!focusRect) return;

            var relativeTop = Math.max(0, focusRect.top - containerRect.top);
            var relativeLeft = Math.max(0, focusRect.left - containerRect.left);
            var relativeRight = Math.min(containerRect.width, focusRect.right - containerRect.left);
            var relativeBottom = Math.min(containerRect.height, focusRect.bottom - containerRect.top);
            var relativeWidth = Math.max(1, relativeRight - relativeLeft);
            var relativeHeight = Math.max(1, relativeBottom - relativeTop);

            container.setAttribute('data-fb-target-focus-top', String(relativeTop));
            container.setAttribute('data-fb-target-focus-right', String(relativeRight));
            container.setAttribute('data-fb-target-focus-bottom', String(relativeBottom));
            container.setAttribute('data-fb-target-focus-left', String(relativeLeft));
            container.setAttribute('data-fb-target-focus-width', String(relativeWidth));
            container.setAttribute('data-fb-target-focus-height', String(relativeHeight));
        }

        function findFocusedCommentRect(container, anchor) {
            if (!container || !container.getBoundingClientRect) return null;

            var containerRect = rectToObject(container.getBoundingClientRect());
            var anchorRect = anchor && anchor.getBoundingClientRect ? rectToObject(anchor.getBoundingClientRect()) : null;
            var mainRect = findMainContentRect(container, anchor, containerRect, anchorRect);
            var metaRect = findAnchorMetaRect(container, anchor, containerRect);
            var focusRect = unionRects(mainRect, metaRect);

            if (!focusRect) return null;

            focusRect.top = Math.max(containerRect.top, focusRect.top);
            focusRect.left = Math.max(containerRect.left, focusRect.left);
            focusRect.right = Math.min(containerRect.right, focusRect.right);
            focusRect.bottom = Math.min(containerRect.bottom, focusRect.bottom);
            focusRect.width = Math.max(1, focusRect.right - focusRect.left);
            focusRect.height = Math.max(1, focusRect.bottom - focusRect.top);

            if (focusRect.width <= 0 || focusRect.height <= 0) {
                return null;
            }

            applyFocusRectMetadata(container, containerRect, focusRect);
            return focusRect;
        }

        function findNearestCommentContainer(anchor, commentId) {
            var current = anchor ? anchor.parentElement : null;
            var viewportHeight = window.innerHeight || 1080;
            var viewportWidth = window.innerWidth || 1920;
            var best = null;
            var bestScore = -Infinity;
            var depth = 0;

            while (current && current !== document.body && current !== document.documentElement) {
                var candidate = inspectCommentCandidate(
                    current,
                    commentId,
                    depth,
                    viewportWidth,
                    viewportHeight
                );

                if (candidate) {
                    if (candidate.tight) {
                        return candidate;
                    }
                    if (candidate.score > bestScore) {
                        best = candidate;
                        bestScore = candidate.score;
                    }
                }

                current = current.parentElement;
                depth += 1;
            }

            return best;
        }

        var result = {};
        var anchors = document.querySelectorAll('a[href]');

        for (var i = 0; i < ids.length; i++) {
            var commentId = String(ids[i] || '');
            if (!commentId) continue;

            for (var j = 0; j < anchors.length; j++) {
                var decodedHref = decodeHref(anchors[j].getAttribute('href'));
                var hrefInfo = parseHrefInfo(decodedHref, 0);

                if (isMatchingCommentHref(hrefInfo, commentId)) {
                    var candidate = findNearestCommentContainer(anchors[j], commentId);
                    if (candidate && candidate.element) {
                        var container = candidate.element;
                        var rect = candidate.rect || container.getBoundingClientRect();
                        var focusRect = findFocusedCommentRect(container, anchors[j]);
                        result[commentId] = {
                            element: container,
                            matched_href: hrefInfo.href,
                            anchor_text: compactText(anchors[j].innerText || anchors[j].textContent, 160),
                            rect: {
                                top: rect.top,
                                left: rect.left,
                                width: rect.width,
                                height: rect.height,
                                right: rect.right,
                                bottom: rect.bottom
                            },
                            focus_rect: focusRect,
                            inner_text_preview: compactText(container.innerText || container.textContent, maxTextLength),
                            outer_html_preview: compactText(container.outerHTML, maxHtmlLength),
                            candidate_depth: candidate.depth || 0,
                            comment_link_count: candidate.comment_link_count || 0,
                            descendant_article_count: candidate.descendant_article_count || 0,
                            article_count: (container.matches && container.matches('div[role="article"]') ? 1 : 0) +
                                container.querySelectorAll('div[role="article"]').length
                        };
                        break;
                    }
                }
            }
        }

        return result;
        """

    def find_target_comment_details(self, comment_ids, max_text_length: int = 240,
                                    max_html_length: int = 600):
        """
        Tìm nhiều target comments và trả về cả element lẫn thông tin debug.

        Trả về:
            Dict[comment_id, {element, matched_href, anchor_text, rect,
                              inner_text_preview, outer_html_preview, article_count}]
        """
        if not comment_ids:
            return {}

        try:
            return self.driver.execute_script(
                self._build_find_target_comment_details_script(),
                list(comment_ids),
                max_text_length,
                max_html_length
            )
        except Exception:
            return {}

    def find_target_comment_elements(self, comment_ids):
        """
        Tìm nhiều element bình luận mục tiêu theo danh sách comment_id.

        Logic:
        1. Tìm thẻ a có href chứa comment_id/reply_comment_id
        2. Từ thẻ đó đi lên ancestor gần nhất có chứa div[role="article"]
        """
        details = self.find_target_comment_details(comment_ids)
        return {
            comment_id: detail.get('element')
            for comment_id, detail in (details or {}).items()
            if detail and detail.get('element')
        }
