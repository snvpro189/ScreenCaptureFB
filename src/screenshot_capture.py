"""
Module chụp màn hình từng phần
"""

import logging
import time
from pathlib import Path
from PIL import Image
import io
from selenium.webdriver.common.by import By


class ScreenshotCapture:
    """
    Chụp màn hình từng phần và lưu file riêng lẻ
    """

    def __init__(self, driver, config: dict = None, include_address_bar: bool = True):
        """
        Khởi tạo ScreenshotCapture

        Tham số:
            driver: Selenium WebDriver instance
            config: Dictionary cấu hình
            include_address_bar: Có chụp thanh địa chỉ không
        """
        self.driver = driver
        self.config = config or {}
        self.include_address_bar = include_address_bar
        self.logger = logging.getLogger("FacebookScreenshot.ScreenshotCapture")

    def capture_full_page(self, output_dir: Path, prefix: str = "") -> list:
        """
        Chụp toàn bộ trang theo từng phần bằng cách vừa cuộn vừa chụp element cụ thể

        Tham số:
            output_dir: Thư mục lưu ảnh
            prefix: Tiền tố tên file

        Trả về:
            Danh sách đường dẫn các file ảnh đã chụp
        """
        self.logger.info("Bắt đầu chụp màn hình toàn bộ trang...")

        # Lấy cấu hình
        scroll_step = self.config.get('scroll_step', 900)
        selectors = self.config.get('facebook_selectors', {})

        # Chọn selector dựa trên include_address_bar
        if self.include_address_bar:
            # Chụp toàn bộ popup (bao gồm thanh địa chỉ nếu có)
            element_xpath = selectors.get('post_container_full', '//hr/ancestor::div[3]')
            self.logger.info("Chế độ: Có thanh địa chỉ - Chụp post_container_full")
        else:
            # Chỉ chụp nội dung bài viết (không có thanh địa chỉ)
            element_xpath = selectors.get('post_container_content',
                                         "//hr[contains(@class, 'html-hr')]/ancestor::div[1]/following-sibling::div")
            self.logger.info("Chế độ: Không thanh địa chỉ - Chụp post_container_content")

        # Tìm element cần chụp
        try:
            element = self.driver.find_element(By.XPATH, element_xpath)
            self.logger.info(f"Đã tìm thấy element với xpath: {element_xpath}")
        except Exception as e:
            self.logger.error(f"Không tìm thấy element với xpath: {element_xpath}")
            self.logger.error(f"Lỗi: {str(e)}")
            raise

        # Cuộn element về đầu (cuộn container chứa element)
        self.driver.execute_script("""
            arguments[0].scrollIntoView({block: 'start', behavior: 'instant'});
        """, element)
        time.sleep(1)

        # Lấy chiều cao thực tế của element
        element_height = element.size['height']
        self.logger.info(f"Chiều cao element: {element_height}px, Scroll step: {scroll_step}px")

        # Tính số phần cần chụp
        if element_height <= scroll_step:
            self.logger.info(f"Chiều cao nhỏ ({element_height}px <= {scroll_step}px), chỉ chụp 1 ảnh")
            num_parts = 1
        else:
            num_parts = int((element_height // scroll_step) + 1)

        self.logger.info(f"Sẽ chụp {num_parts} phần")

        # Danh sách file đã chụp
        captured_files = []

        # Chụp từng phần
        for i in range(num_parts):
            part_number = i + 1

            # Tính vị trí cuộn trong element
            scroll_position = i * scroll_step

            # Cuộn element đến vị trí
            self.driver.execute_script("""
                var element = arguments[0];
                var scrollPos = arguments[1];

                // Tìm scroll container (có thể là element hoặc parent của nó)
                var scrollContainer = element;
                while (scrollContainer && scrollContainer !== document.body) {
                    var overflowY = window.getComputedStyle(scrollContainer).overflowY;
                    if (overflowY === 'auto' || overflowY === 'scroll') {
                        break;
                    }
                    scrollContainer = scrollContainer.parentElement;
                }

                // Cuộn container
                if (scrollContainer && scrollContainer !== document.body) {
                    scrollContainer.scrollTop = scrollPos;
                } else {
                    // Fallback: cuộn window
                    window.scrollTo(0, scrollPos);
                }
            """, element, scroll_position)

            time.sleep(0.5)  # Đợi cuộn xong và render

            self.logger.info(f"Đang chụp phần {part_number}/{num_parts} (vị trí: {scroll_position}px)...")

            # Tên file với số thứ tự
            filename = f"{prefix}{part_number:03d}.png"
            filepath = output_dir / filename

            # Chụp element cụ thể (không cần crop)
            screenshot = element.screenshot_as_png

            # Lưu file
            with open(filepath, 'wb') as f:
                f.write(screenshot)

            captured_files.append(str(filepath))
            self.logger.debug(f"Đã lưu: {filepath}")

        self.logger.info(f"Hoàn tất chụp {len(captured_files)} phần")

        # Cuộn về đầu element
        self.driver.execute_script("""
            arguments[0].scrollIntoView({block: 'start', behavior: 'instant'});
        """, element)

        return captured_files
