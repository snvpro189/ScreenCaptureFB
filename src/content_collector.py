"""
Module thu thập nội dung từ trang Facebook
"""

import time
import logging
from selenium.webdriver.common.by import By
from selenium.webdriver.support.ui import WebDriverWait
from selenium.webdriver.support import expected_conditions as EC
from selenium.common.exceptions import TimeoutException, NoSuchElementException

from .facebook_dom_handler import FacebookDOMHandler
from .comment_loader import CommentLoader


class ContentCollector:
    """
    Thu thập và tải đầy đủ nội dung bài viết Facebook
    """

    def __init__(self, driver, config: dict = None):
        """
        Khởi tạo ContentCollector

        Tham số:
            driver: Selenium WebDriver instance
            config: Dictionary cấu hình
        """
        self.driver = driver
        self.config = config or {}
        self.logger = logging.getLogger("FacebookScreenshot.ContentCollector")

        # Khởi tạo DOM handler
        selectors = self.config.get('facebook_selectors', {})
        self.dom_handler = FacebookDOMHandler(driver, selectors)

        # Khởi tạo Comment loader
        comment_config = self.config.get('comments', {})
        self.comment_loader = CommentLoader(driver, self.dom_handler, comment_config)

    def load_page(self, url: str, timeout: int = None):
        """
        Tải trang Facebook

        Tham số:
            url: URL cần tải
            timeout: Thời gian chờ tối đa (giây)
        """
        timeout = timeout or self.config.get('capture', {}).get('load_timeout', 30)

        self.logger.info(f"Đang tải trang: {url}")
        self.driver.get(url)

        # Đợi trang tải xong
        try:
            WebDriverWait(self.driver, timeout).until(
                EC.presence_of_element_located((By.TAG_NAME, "body"))
            )
            self.logger.info("Trang đã tải xong")
        except TimeoutException:
            self.logger.warning(f"Timeout khi tải trang sau {timeout} giây")

    def scroll_to_load_content(self, preserve_current_position: bool = False):
        """
        Cuộn trang 1 lượt xuống rồi lên để trigger lazy load ảnh.
        KHÔNG load comment ở đây (chuyển sang screenshot_capture).
        """
        scroll_pause = self.config.get('capture', {}).get('scroll_pause', 2.0)

        self.logger.info("Bắt đầu cuộn trang để trigger lazy load...")

        self.logger.debug("Giữ nguyên popup, làm việc với DOM popup...")

        # Đợi trang render đầy đủ
        time.sleep(3)

        if preserve_current_position:
            self.logger.info(
                "Giữ nguyên vị trí hiện tại vì trang đã tự neo tới target comment, bỏ qua bước cuộn xuống/cuộn lên ban đầu"
            )
            time.sleep(scroll_pause)
            self.logger.info("Hoàn tất lazy load ban đầu")
            return

        # Cuộn xuống cuối
        self.driver.execute_script("""
        var popup = document.querySelector('[role="dialog"]');
        if (popup) {
            var container = popup.querySelector('[style*="overflow"]') ||
                           popup.querySelector('[style*="scroll"]') ||
                           popup;
            container.scrollTop = container.scrollHeight;
        } else {
            window.scrollTo(0, document.body.scrollHeight);
        }
        """)
        self.logger.debug("Đã cuộn xuống cuối")
        time.sleep(scroll_pause)

        # Cuộn về đầu
        self.driver.execute_script("""
        var popup = document.querySelector('[role="dialog"]');
        if (popup) {
            var container = popup.querySelector('[style*="overflow"]') ||
                           popup.querySelector('[style*="scroll"]') ||
                           popup;
            container.scrollTop = 0;
        } else {
            window.scrollTo(0, 0);
        }
        """)
        self.logger.debug("Đã cuộn về đầu")
        time.sleep(2)

        self.logger.info("Hoàn tất lazy load ban đầu")

    def set_comment_filter(self):
        """Gọi CommentLoader.set_filter() để chọn filter bình luận."""
        self.comment_loader.set_filter()

    def focus_target_comment(self, comment_id: str):
        """
        Cố gắng load và tìm bình luận mục tiêu theo comment_id.

        Trả về:
            WebElement của comment mục tiêu hoặc None
        """
        if not comment_id:
            return None

        results = self.focus_target_comments([comment_id])
        return results.get(comment_id)

    def focus_target_comments(self, comment_ids):
        """
        Cố gắng load và tìm nhiều bình luận mục tiêu theo danh sách comment_id.

        Trả về:
            Dict[comment_id, WebElement]
        """
        target_ids = [str(comment_id) for comment_id in (comment_ids or []) if comment_id]
        if not target_ids:
            return {}

        comment_config = self.config.get('comments', {})
        max_attempts = comment_config.get('target_search_max_attempts', 12)
        wait_time = comment_config.get('wait_after_click', 2.0)
        debug_config = comment_config.get('target_debug', {})
        debug_enabled = debug_config.get('enabled', False)
        max_text_length = debug_config.get('max_text_length', 240)
        max_html_length = debug_config.get('max_html_length', 600)
        found_elements = {}

        self.logger.info("Đang tìm %s comment mục tiêu", len(target_ids))

        for attempt in range(max_attempts):
            remaining_ids = [comment_id for comment_id in target_ids if comment_id not in found_elements]
            matched_details = self.dom_handler.find_target_comment_details(
                remaining_ids,
                max_text_length=max_text_length,
                max_html_length=max_html_length,
            )

            for comment_id, detail in (matched_details or {}).items():
                element = detail.get('element') if detail else None
                if not element:
                    continue
                found_elements[comment_id] = element
                self._log_target_comment_debug(
                    comment_id=comment_id,
                    detail=detail,
                    attempt=attempt + 1,
                    enabled=debug_enabled
                )

            if len(found_elements) == len(target_ids):
                break

            interacted = self._expand_comment_search_once()
            self._scroll_search_area()

            if interacted:
                time.sleep(wait_time)
            else:
                time.sleep(0.5)

        for comment_id, element in found_elements.items():
            try:
                self.driver.execute_script(
                    "arguments[0].scrollIntoView({block: 'center', inline: 'nearest'});",
                    element
                )
                time.sleep(0.2)
            except Exception:
                self.logger.debug("Không thể scroll tới comment mục tiêu %s", comment_id)

        missing_ids = [comment_id for comment_id in target_ids if comment_id not in found_elements]
        if missing_ids:
            self.logger.warning(
                "Không tìm thấy %s comment mục tiêu sau %s lần thử: %s",
                len(missing_ids),
                max_attempts,
                ", ".join(missing_ids)
            )
        else:
            self.logger.info("Đã tìm thấy đủ %s comment mục tiêu", len(found_elements))

        return found_elements

    def _log_target_comment_debug(self, comment_id: str, detail: dict,
                                  attempt: int, enabled: bool):
        """
        Log debug chi tiết cho target comment đã match.
        """
        if not detail:
            return

        rect = detail.get('rect') or {}
        self.logger.info(
            "Target comment match [%s] lần %s: href=%s rect=(top=%s,left=%s,width=%s,height=%s) articles=%s",
            comment_id,
            attempt,
            detail.get('matched_href', ''),
            round(rect.get('top', 0), 2),
            round(rect.get('left', 0), 2),
            round(rect.get('width', 0), 2),
            round(rect.get('height', 0), 2),
            detail.get('article_count', 0)
        )
        self.logger.info(
            "Target comment anchor text [%s]: %s",
            comment_id,
            detail.get('anchor_text', '')
        )
        self.logger.info(
            "Target comment innerText preview [%s]: %s",
            comment_id,
            detail.get('inner_text_preview', '')
        )

        if enabled:
            self.logger.info(
                "Target comment outerHTML preview [%s]: %s",
                comment_id,
                detail.get('outer_html_preview', '')
            )

    def _scroll_gradually(self):
        """Cuộn từ từ để kích hoạt lazy loading - ƯU TIÊN cuộn post_container_content"""
        scroll_pause = self.config.get('capture', {}).get('scroll_pause', 2.0)

        # Lấy selector post_container_content từ config
        post_content_xpath = self.config.get('facebook_selectors', {}).get('post_container_content', '')

        # Script tìm và cuộn post content container
        find_container_script = f"""
        // Tìm post content container từ xpath
        var postContentXpath = "{post_content_xpath}";

        if (postContentXpath) {{
            try {{
                var result = document.evaluate(postContentXpath, document, null, XPathResult.FIRST_ORDERED_NODE_TYPE, null);
                var postContent = result.singleNodeValue;

                if (postContent) {{
                    return {{found: true, type: 'post_content', scrollHeight: postContent.scrollHeight}};
                }}
            }} catch(e) {{
                console.log('Lỗi khi tìm post_content:', e);
            }}
        }}

        // Fallback: Tìm popup container
        var popup = document.querySelector('[role="dialog"]');
        if (popup) {{
            var container = popup.querySelector('[style*="overflow"]') ||
                           popup.querySelector('[style*="scroll"]') ||
                           popup;
            return {{found: true, type: 'popup', scrollHeight: container.scrollHeight}};
        }}

        // Fallback: main container
        var main = document.querySelector('div[role="main"]');
        if (main) {{
            return {{found: true, type: 'main', scrollHeight: main.scrollHeight}};
        }}

        return {{found: false, type: 'body', scrollHeight: document.body.scrollHeight}};
        """

        container_info = self.driver.execute_script(find_container_script)
        self.logger.debug(f"Container info: {container_info}")

        last_height = container_info['scrollHeight']
        no_change_count = 0
        max_no_change = 3

        self.logger.debug(f"Bắt đầu cuộn từ từ, chiều cao ban đầu: {last_height}px, container: {container_info['type']}")

        # Script cuộn container
        scroll_script = f"""
        // Thử cuộn post_container_content trước
        var postContentXpath = "{post_content_xpath}";

        if (postContentXpath) {{
            try {{
                var result = document.evaluate(postContentXpath, document, null, XPathResult.FIRST_ORDERED_NODE_TYPE, null);
                var postContent = result.singleNodeValue;

                if (postContent) {{
                    postContent.scrollTop = postContent.scrollHeight;
                    return postContent.scrollHeight;
                }}
            }} catch(e) {{}}
        }}

        // Fallback: popup
        var popup = document.querySelector('[role="dialog"]');
        if (popup) {{
            var container = popup.querySelector('[style*="overflow"]') ||
                           popup.querySelector('[style*="scroll"]') ||
                           popup;
            container.scrollTop = container.scrollHeight;
            return container.scrollHeight;
        }}

        // Fallback: main
        var main = document.querySelector('div[role="main"]');
        if (main) {{
            main.scrollTop = main.scrollHeight;
            return main.scrollHeight;
        }}

        // Fallback: window
        window.scrollTo(0, document.body.scrollHeight);
        return document.body.scrollHeight;
        """

        while no_change_count < max_no_change:
            # Cuộn xuống
            new_height = self.driver.execute_script(scroll_script)
            time.sleep(scroll_pause)

            self.logger.debug(f"Chiều cao sau cuộn: {new_height}px (trước: {last_height}px)")

            if new_height == last_height:
                no_change_count += 1
                self.logger.debug(f"Chiều cao không đổi, lần {no_change_count}/{max_no_change}")
            else:
                no_change_count = 0
                self.logger.debug("Có nội dung mới, tiếp tục cuộn")

            last_height = new_height

        self.logger.info(f"Hoàn tất cuộn trang, chiều cao cuối: {last_height}px")

        # Cuộn về đầu
        self.driver.execute_script(f"""
        var postContentXpath = "{post_content_xpath}";

        if (postContentXpath) {{
            try {{
                var result = document.evaluate(postContentXpath, document, null, XPathResult.FIRST_ORDERED_NODE_TYPE, null);
                var postContent = result.singleNodeValue;
                if (postContent) {{
                    postContent.scrollTop = 0;
                    return;
                }}
            }} catch(e) {{}}
        }}

        var popup = document.querySelector('[role="dialog"]');
        if (popup) {{
            var container = popup.querySelector('[style*="overflow"]') ||
                           popup.querySelector('[style*="scroll"]') ||
                           popup;
            container.scrollTop = 0;
        }} else {{
            window.scrollTo(0, 0);
        }}
        """)
        time.sleep(1)

    def wait_for_images(self, timeout: int = 10):
        """
        Đợi tất cả ảnh tải xong

        Tham số:
            timeout: Thời gian chờ tối đa (giây)
        """
        self.logger.info("Đang đợi ảnh tải xong...")

        try:
            # Đợi các ảnh tải xong bằng JavaScript
            WebDriverWait(self.driver, timeout).until(
                lambda d: d.execute_script(
                    "return Array.from(document.images).every(img => img.complete)"
                )
            )
            self.logger.info("Tất cả ảnh đã tải xong")
        except TimeoutException:
            self.logger.warning("Một số ảnh chưa tải xong sau timeout")

    def get_content_height(self) -> int:
        """
        Lấy chiều cao toàn bộ nội dung - ƯU TIÊN post_container_content

        Trả về:
            Chiều cao tính bằng pixel
        """
        # Lấy selector post_container_content từ config
        post_content_xpath = self.config.get('facebook_selectors', {}).get('post_container_content', '')

        # Script tìm scroll container thực tế
        height_script = f"""
        // Tìm post_container_content trước
        var postContentXpath = "{post_content_xpath}";

        if (postContentXpath) {{
            try {{
                var result = document.evaluate(postContentXpath, document, null, XPathResult.FIRST_ORDERED_NODE_TYPE, null);
                var postContent = result.singleNodeValue;

                if (postContent) {{
                    console.log('Tìm thấy post_content, scrollHeight:', postContent.scrollHeight);
                    return postContent.scrollHeight;
                }}
            }} catch(e) {{
                console.log('Lỗi khi tìm post_content:', e);
            }}
        }}

        // Fallback: Tìm popup container
        var popup = document.querySelector('[role="dialog"]');
        if (popup) {{
            var scrollContainer = popup.querySelector('[style*="overflow"]') ||
                                 popup.querySelector('[style*="scroll"]') ||
                                 popup;
            console.log('Tìm thấy popup, scrollHeight:', scrollContainer.scrollHeight);
            return scrollContainer.scrollHeight;
        }}

        // Fallback: Tìm container chính
        var mainContainer = document.querySelector('div[role="main"]') ||
                           document.querySelector('div[role="feed"]');

        if (mainContainer) {{
            console.log('Tìm thấy main container, scrollHeight:', mainContainer.scrollHeight);
            return mainContainer.scrollHeight;
        }}

        // Fallback cuối: body
        console.log('Dùng body.scrollHeight:', document.body.scrollHeight);
        return document.body.scrollHeight;
        """

        height = self.driver.execute_script(height_script)
        self.logger.debug(f"Chiều cao nội dung: {height}px")
        return height

    def _expand_comment_search_once(self) -> bool:
        """
        Click một số nút load comment/reply để mở rộng phạm vi tìm comment mục tiêu.
        """
        selectors = self.config.get('facebook_selectors', {})
        comment_config = self.config.get('comments', {})
        wait_time = comment_config.get('wait_after_click', 2.0)

        xpaths = [
            selectors.get('view_more_comments'),
            selectors.get('view_replies_button'),
            selectors.get('view_more_replies'),
        ]

        clicked = False
        for xpath in xpaths:
            if not xpath:
                continue

            buttons = self.dom_handler.find_elements_safe(xpath)
            for button in buttons[:3]:
                try:
                    self.driver.execute_script(
                        "arguments[0].scrollIntoView({block: 'center', inline: 'nearest'});",
                        button
                    )
                    time.sleep(0.2)
                    self.driver.execute_script("arguments[0].click();", button)
                    clicked = True
                    time.sleep(wait_time)
                except Exception:
                    continue

        return clicked

    def _scroll_search_area(self):
        """
        Cuộn dần xuống để tìm comment mục tiêu ở phần dưới.
        """
        scroll_step = self.config.get('capture', {}).get('scroll_step', 900)
        self.driver.execute_script("""
        var popup = document.querySelector('[role="dialog"]');
        if (popup) {
            var container = popup.querySelector('[style*="overflow"]') ||
                           popup.querySelector('[style*="scroll"]') ||
                           popup;
            container.scrollTop += arguments[0];
        } else {
            window.scrollBy(0, arguments[0]);
        }
        """, scroll_step)
