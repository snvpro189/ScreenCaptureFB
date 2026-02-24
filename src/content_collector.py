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

    def scroll_to_load_content(self, include_comments: bool = False,
                               max_comments: int = 0):
        """
        Cuộn trang để tải đầy đủ nội dung

        Tham số:
            include_comments: Có tải bình luận không
            max_comments: Số bình luận tối đa (0 = tất cả) - DEPRECATED, dùng config
        """
        scroll_pause = self.config.get('capture', {}).get('scroll_pause', 2.0)

        self.logger.info("Bắt đầu cuộn trang để tải nội dung...")

        # KHÔNG đóng popup - làm việc trực tiếp với popup vì selector đã đúng với popup
        self.logger.debug("Giữ nguyên popup, làm việc với DOM popup...")

        # Đợi trang render đầy đủ
        time.sleep(3)

        # Bước 1: Cuộn xuống cuối popup container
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

        # Bước 2: Cuộn về đầu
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

        # Bước 3: Tải bình luận nếu cần
        if include_comments:
            self.comment_loader.load_comments()

        # Bước 4: Cuộn từ từ để tải lazy loading
        self._scroll_gradually()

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
