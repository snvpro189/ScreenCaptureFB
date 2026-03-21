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

        script = """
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

        function parseHrefInfo(rawHref) {
            if (!rawHref) return null;
            try {
                var url = new URL(rawHref, window.location.origin);
                return {
                    href: url.href,
                    pathname: (url.pathname || '').toLowerCase(),
                    hostname: (url.hostname || '').toLowerCase(),
                    commentId: url.searchParams.get('comment_id'),
                    replyCommentId: url.searchParams.get('reply_comment_id'),
                    next: url.searchParams.get('next') || ''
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

        function findNearestCommentContainer(anchor) {
            var current = anchor;
            while (current && current !== document.body) {
                try {
                    if (current.matches && current.matches('div[role="article"]')) {
                        return current;
                    }
                } catch (e) {}
                current = current.parentElement;
            }
            return null;
        }

        var result = {};
        var anchors = document.querySelectorAll('a[href]');

        for (var i = 0; i < ids.length; i++) {
            var commentId = String(ids[i] || '');
            if (!commentId) continue;

            for (var j = 0; j < anchors.length; j++) {
                var decodedHref = decodeHref(anchors[j].getAttribute('href'));
                var hrefInfo = parseHrefInfo(decodedHref);

                if (isMatchingCommentHref(hrefInfo, commentId)) {
                    var container = findNearestCommentContainer(anchors[j]);
                    if (container) {
                        var rect = container.getBoundingClientRect();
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
                            inner_text_preview: compactText(container.innerText || container.textContent, maxTextLength),
                            outer_html_preview: compactText(container.outerHTML, maxHtmlLength),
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

        try:
            return self.driver.execute_script(
                script,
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
