"""
Module chuyên xử lý tải bình luận Facebook
"""

import time
import logging
from selenium.webdriver.common.by import By
from selenium.common.exceptions import NoSuchElementException


class CommentLoader:
    """
    Xử lý logic tải bình luận theo cấp độ
    """

    def __init__(self, driver, dom_handler, config: dict):
        """
        Khởi tạo CommentLoader

        Tham số:
            driver: Selenium WebDriver instance
            dom_handler: FacebookDOMHandler instance
            config: Dictionary cấu hình bình luận
        """
        self.driver = driver
        self.dom = dom_handler
        self.config = config
        self.logger = logging.getLogger("FacebookScreenshot.CommentLoader")

    def load_comments(self):
        """
        Hàm chính: Tải bình luận theo cấu hình

        Thứ tự mới:
        1. Load tất cả comment chính 1 lượt để đếm
        2. Quay về đầu trang
        3. Load reply theo thứ tự: Comment 1 → Cấp 1 → Cấp 2, rồi Comment 2...
        """
        if not self.config.get('enabled', True):
            self.logger.info("Thu thập bình luận đã bị tắt")
            return

        self.logger.info("Bắt đầu thu thập bình luận...")

        # Bước 1: Chọn filter
        self._set_filter()

        # Bước 2: Tải TẤT CẢ bình luận chính 1 lượt để đếm
        self._load_all_main_comments()

        # Bước 3: Quay về đầu trang
        self.logger.info("Quay về đầu trang...")
        self.driver.execute_script("window.scrollTo(0, 0);")
        time.sleep(1)

        # Bước 4: Tải reply theo thứ tự từng comment (nếu cần)
        load_level = self.config.get('load_level', 'main_only')

        if load_level != 'main_only':
            self._load_replies_in_order(load_level)

        self.logger.info("Hoàn tất thu thập bình luận")

    def _set_filter(self):
        """Chọn filter bình luận (Tất cả/Mới nhất/Phù hợp nhất)"""
        sort_by = self.config.get('sort_by', 'all')

        if sort_by == 'all':
            filter_key = 'filter_all_comments'
        elif sort_by == 'newest':
            filter_key = 'filter_newest'
        elif sort_by == 'most_relevant':
            filter_key = 'filter_most_relevant'
        else:
            self.logger.warning(f"Filter không hợp lệ: {sort_by}, dùng 'all'")
            filter_key = 'filter_all_comments'

        try:
            # Click nút mở menu sắp xếp
            sort_button_xpath = self.dom.selectors.get('comment_sort_button')
            self.logger.debug(f"Tìm nút sắp xếp với xpath: {sort_button_xpath}")

            sort_button = self.dom.find_element_safe(sort_button_xpath)

            if not sort_button:
                self.logger.warning("Không tìm thấy nút sắp xếp bình luận")
                return

            self.logger.debug("Đã tìm thấy nút sắp xếp, đang click...")
            self.driver.execute_script("arguments[0].click();", sort_button)
            time.sleep(1)

            # Chọn filter
            filter_xpath = self.dom.selectors.get(filter_key)
            self.logger.debug(f"Tìm filter với xpath: {filter_xpath}")

            filter_option = self.dom.find_element_safe(filter_xpath)

            if filter_option:
                self.driver.execute_script("arguments[0].click();", filter_option)
                time.sleep(2)  # Đợi tải lại
                self.logger.info(f"Đã chọn filter: {sort_by}")
            else:
                self.logger.warning(f"Không tìm thấy filter: {sort_by}")

        except Exception as e:
            self.logger.warning(f"Không thể chọn filter: {str(e)}")

    def _load_all_main_comments(self):
        """
        Tải TẤT CẢ bình luận chính 1 lượt để đếm
        (Không quan tâm đến max_main_comments ở bước này)
        """
        max_attempts = self.config.get('max_load_attempts', 100)
        wait_time = self.config.get('wait_after_click', 2.0)

        # Đếm số bình luận chính ban đầu
        initial_count = self._count_comments('main')
        self.logger.info(f"Số bình luận chính ban đầu: {initial_count}")

        view_more_xpath = self.dom.selectors.get('view_more_comments')
        loaded_count = 0

        self.logger.info("Đang tải TẤT CẢ bình luận chính 1 lượt...")

        for attempt in range(max_attempts):
            try:
                # Tìm nút "Xem thêm bình luận"
                button = self.dom.find_element_safe(view_more_xpath)

                if not button:
                    self.logger.info("Không còn nút 'Xem thêm bình luận'")
                    break

                self.logger.debug(f"Click nút 'Xem thêm bình luận' lần {attempt + 1}...")

                # Cuộn đến nút
                self.driver.execute_script(
                    "arguments[0].scrollIntoView({block: 'center'});",
                    button
                )
                time.sleep(0.5)

                # Click
                self.driver.execute_script("arguments[0].click();", button)
                loaded_count += 1

                # Đợi tải
                time.sleep(wait_time)

            except Exception as e:
                self.logger.debug(f"Lỗi: {str(e)}")
                break

        final_count = self._count_comments('main')
        self.logger.info(f"Đã tải {loaded_count} lần, tổng {final_count} bình luận chính")

    def _load_replies_in_order(self, load_level: str):
        """
        Tải reply theo thứ tự: Comment 1 → Cấp 1 → Cấp 2, rồi Comment 2...
        Ghi nhớ biến đếm cho từng cấp theo config
        """
        wait_time = self.config.get('wait_after_click', 2.0)
        max_main = self.config.get('max_main_comments', 0)
        max_level1 = self.config.get('max_level1_replies', 0)
        max_level2 = self.config.get('max_level2_replies', 0)
        # Tìm tất cả bình luận chính
        main_comments = self.dom.find_elements_safe(
            self.dom.selectors.get('comment_main_counter')
        )

        total_main = len(main_comments)
        self.logger.info(f"Tổng số bình luận chính: {total_main}")

        # Giới hạn số comment chính cần xử lý
        if max_main > 0 and total_main > max_main:
            main_comments = main_comments[:max_main]
            self.logger.info(f"Chỉ xử lý {max_main} bình luận chính đầu tiên")

        # Xử lý từng comment chính theo thứ tự
        for i, main_comment in enumerate(main_comments):
            comment_num = i + 1
            self.logger.info(f"--- Xử lý bình luận chính #{comment_num}/{len(main_comments)} ---")

            try:
                # Cuộn đến comment này
                self.driver.execute_script(
                    "arguments[0].scrollIntoView({block: 'center'});",
                    main_comment
                )
                time.sleep(0.3)

                # Bước 1: Load reply cấp 1 cho comment này
                if load_level in ['level_1', 'level_2', 'all']:
                    self._load_level1_for_comment(main_comment, comment_num, max_level1, load_level)

            except Exception as e:
                self.logger.warning(f"Lỗi khi xử lý bình luận #{comment_num}: {str(e)}")
                continue

        self.logger.info("Hoàn tất tải reply theo thứ tự")

    def _load_more_replies_in_comment(self, main_comment_element):
        """
        Tải thêm reply cấp 1 bằng nút "Xem phản hồi khác"
        trong phạm vi MỘT bình luận chính
        """
        wait_time = self.config.get('wait_after_click', 2.0)
        max_level1 = self.config.get('max_level1_replies', 0)
        max_attempts = 20

        for _ in range(max_attempts):
            try:
                # Đếm reply cấp 1 hiện tại
                current_count = self._count_level1_in_comment(main_comment_element)

                # Kiểm tra đã đủ chưa
                if max_level1 > 0 and current_count >= max_level1:
                    self.logger.debug(f"Đã đủ {max_level1} reply cấp 1")
                    break
                # Tìm nút "Xem phản hồi khác" trong bình luận này
                button = self.dom.find_element_safe(
                    ".//span[contains(@class,'html-span')]//span[contains(text(),'View more replies') or contains(text(),'Xem phản hồi khác')]",
                    parent=main_comment_element
                )

                if not button:
                    break

                # Cuộn và click
                self.driver.execute_script(
                    "arguments[0].scrollIntoView({block: 'center'});",
                    button
                )
                time.sleep(0.5)
                self.driver.execute_script("arguments[0].click();", button)
                time.sleep(wait_time)

            except Exception:
                break

    def _load_level2_replies_in_comment(self, main_comment_element, load_level: str):
        """
        Tải reply cấp 2 trong phạm vi MỘT bình luận chính
        """
        wait_time = self.config.get('wait_after_click', 2.0)

        # Tìm tất cả reply cấp 1 trong bình luận chính này
        level1_replies = self.dom.find_elements_safe(
            ".//div[contains(@aria-label,'Phản hồi bình luận của')]",
            parent=main_comment_element
        )

        for level1_reply in level1_replies:
            try:
                # Tìm nút "đã trả lời" trong reply cấp 1 này
                reply_button = self.dom.find_element_safe(
                    ".//div[@role='button']//span[contains(text(),'đã trả lời') or contains(text(),'replied')]",
                    parent=level1_reply
                )

                if not reply_button:
                    continue

                # Cuộn và click
                self.driver.execute_script(
                    "arguments[0].scrollIntoView({block: 'center'});",
                    reply_button
                )
                time.sleep(0.5)
                self.driver.execute_script("arguments[0].click();", reply_button)
                time.sleep(wait_time)

                # Nếu load_level == "all", tải thêm "Xem phản hồi khác"
                if load_level == "all":
                    self._load_more_replies_in_level1(level1_reply)

            except Exception:
                continue
    def _load_more_replies_in_level1(self, level1_reply_element):
        """
        Tải thêm reply cấp 2 bằng nút "Xem phản hồi khác"
        trong phạm vi MỘT reply cấp 1
        """
        wait_time = self.config.get('wait_after_click', 2.0)
        max_level2 = self.config.get('max_level2_replies', 0)
        max_attempts = 20

        for _ in range(max_attempts):
            try:
                # Đếm reply cấp 2 hiện tại
                current_count = self._count_level2_in_reply(level1_reply_element)

                # Kiểm tra đã đủ chưa
                if max_level2 > 0 and current_count >= max_level2:
                    break

                # Tìm nút "Xem phản hồi khác" trong reply cấp 1 này
                button = self.dom.find_element_safe(
                    ".//span[contains(@class,'html-span')]//span[contains(text(),'View more replies') or contains(text(),'Xem phản hồi khác')]",
                    parent=level1_reply_element
                )

                if not button:
                    break

                # Cuộn và click
                self.driver.execute_script(
                    "arguments[0].scrollIntoView({block: 'center'});",
                    button
                )
                time.sleep(0.5)
                self.driver.execute_script("arguments[0].click();", button)
                time.sleep(wait_time)

            except Exception:
                break

    def _load_level1_for_comment(self, main_comment_element, comment_num: int, max_level1: int, load_level: str):
        """
        Tải reply cấp 1 cho MỘT bình luận chính

        Tham số:
            main_comment_element: WebElement của bình luận chính
            comment_num: Số thứ tự bình luận
            max_level1: Giới hạn số reply cấp 1
            load_level: Cấp độ load ('level_1', 'level_2', 'all')
        """
        wait_time = self.config.get('wait_after_click', 2.0)
        # Tìm nút "đã trả lời" trong bình luận chính này
        reply_button = self.dom.find_element_safe(
            ".//div[@role='button']//span[contains(text(),'đã trả lời') or contains(text(),'replied')]",
            parent=main_comment_element
        )

        if not reply_button:
            self.logger.debug(f"  Comment #{comment_num}: Không có reply")
            return

        # Click nút "đã trả lời" để mở reply
        self.driver.execute_script(
            "arguments[0].scrollIntoView({block: 'center'});",
            reply_button
        )
        time.sleep(0.3)
        self.driver.execute_script("arguments[0].click();", reply_button)
        time.sleep(wait_time)

        # Đếm reply cấp 1 sau khi click
        count_level1 = self._count_level1_in_comment(main_comment_element)
        self.logger.info(f"  Comment #{comment_num}: {count_level1} reply cấp 1")

        # Nếu load_level == "all", tải thêm "Xem phản hồi khác"
        if load_level == "all":
            count_level1 = self._load_more_level1_in_comment(main_comment_element, max_level1)
            self.logger.info(f"  Comment #{comment_num}: Tổng {count_level1} reply cấp 1 sau khi load thêm")

        # Bước 2: Load reply cấp 2 cho từng reply cấp 1 (nếu cần)
        if load_level in ['level_2', 'all']:
            self._load_level2_for_comment(main_comment_element, comment_num, load_level)

    def _load_more_level1_in_comment(self, main_comment_element, max_level1: int) -> int:
        """
        Tải thêm reply cấp 1 bằng nút "Xem phản hồi khác"
        trong phạm vi MỘT bình luận chính

        Trả về: Số lượng reply cấp 1 cuối cùng
        """
        wait_time = self.config.get('wait_after_click', 2.0)
        max_attempts = 20

        for _ in range(max_attempts):
            try:
                # Đếm reply cấp 1 hiện tại
                current_count = self._count_level1_in_comment(main_comment_element)

                # Kiểm tra đã đủ chưa
                if max_level1 > 0 and current_count >= max_level1:
                    self.logger.debug(f"    Đã đủ {max_level1} reply cấp 1")
                    break
                # Tìm nút "Xem phản hồi khác" trong bình luận này
                button = self.dom.find_element_safe(
                    ".//span[contains(@class,'html-span')]//span[contains(text(),'View more replies') or contains(text(),'Xem phản hồi khác')]",
                    parent=main_comment_element
                )

                if not button:
                    break

                # Cuộn và click
                self.driver.execute_script(
                    "arguments[0].scrollIntoView({block: 'center'});",
                    button
                )
                time.sleep(0.3)
                self.driver.execute_script("arguments[0].click();", button)
                time.sleep(wait_time)

            except Exception:
                break

        return self._count_level1_in_comment(main_comment_element)

    def _load_level2_for_comment(self, main_comment_element, comment_num: int, load_level: str):
        """
        Tải reply cấp 2 cho TẤT CẢ reply cấp 1 trong MỘT bình luận chính

        Tham số:
            main_comment_element: WebElement của bình luận chính
            comment_num: Số thứ tự bình luận
            load_level: Cấp độ load ('level_2', 'all')
        """
        wait_time = self.config.get('wait_after_click', 2.0)
        max_level2 = self.config.get('max_level2_replies', 0)

        # Tìm tất cả reply cấp 1 trong bình luận chính này
        level1_replies = self.dom.find_elements_safe(
            ".//div[contains(@aria-label,'Phản hồi bình luận của')]",
            parent=main_comment_element
        )

        self.logger.info(f"  Comment #{comment_num}: Xử lý {len(level1_replies)} reply cấp 1 để load cấp 2")
        for j, level1_reply in enumerate(level1_replies):
            reply_num = j + 1

            try:
                # Tìm nút "đã trả lời" trong reply cấp 1 này
                reply_button = self.dom.find_element_safe(
                    ".//div[@role='button']//span[contains(text(),'đã trả lời') or contains(text(),'replied')]",
                    parent=level1_reply
                )

                if not reply_button:
                    continue

                # Cuộn và click
                self.driver.execute_script(
                    "arguments[0].scrollIntoView({block: 'center'});",
                    reply_button
                )
                time.sleep(0.3)
                self.driver.execute_script("arguments[0].click();", reply_button)
                time.sleep(wait_time)

                # Đếm reply cấp 2
                count_level2 = self._count_level2_in_reply(level1_reply)
                self.logger.debug(f"    Reply cấp 1 #{reply_num}: {count_level2} reply cấp 2")

                # Nếu load_level == "all", tải thêm "Xem phản hồi khác"
                if load_level == "all":
                    count_level2 = self._load_more_level2_in_reply(level1_reply, max_level2)
                    self.logger.debug(f"    Reply cấp 1 #{reply_num}: Tổng {count_level2} reply cấp 2 sau khi load thêm")

            except Exception as e:
                self.logger.debug(f"    Lỗi khi xử lý reply cấp 1 #{reply_num}: {str(e)}")
                continue

    def _load_more_level2_in_reply(self, level1_reply_element, max_level2: int) -> int:
        """
        Tải thêm reply cấp 2 bằng nút "Xem phản hồi khác"
        trong phạm vi MỘT reply cấp 1

        Trả về: Số lượng reply cấp 2 cuối cùng
        """
        wait_time = self.config.get('wait_after_click', 2.0)
        max_attempts = 20
        for _ in range(max_attempts):
            try:
                # Đếm reply cấp 2 hiện tại
                current_count = self._count_level2_in_reply(level1_reply_element)

                # Kiểm tra đã đủ chưa
                if max_level2 > 0 and current_count >= max_level2:
                    break

                # Tìm nút "Xem phản hồi khác" trong reply cấp 1 này
                button = self.dom.find_element_safe(
                    ".//span[contains(@class,'html-span')]//span[contains(text(),'View more replies') or contains(text(),'Xem phản hồi khác')]",
                    parent=level1_reply_element
                )

                if not button:
                    break

                # Cuộn và click
                self.driver.execute_script(
                    "arguments[0].scrollIntoView({block: 'center'});",
                    button
                )
                time.sleep(0.5)
                self.driver.execute_script("arguments[0].click();", button)
                time.sleep(wait_time)

            except Exception:
                break

        return self._count_level2_in_reply(level1_reply_element)

    def _count_comments(self, comment_type: str = 'main') -> int:
        """
        Đếm số bình luận theo loại

        Tham số:
            comment_type: 'main', 'level1', 'level2'

        Trả về:
            Số lượng bình luận
        """
        selector_map = {
            'main': 'comment_main_counter',
            'level1': 'comment_level1_counter',
            'level2': 'comment_level2_counter'
        }

        xpath = self.dom.selectors.get(selector_map.get(comment_type))
        if not xpath:
            self.logger.warning(f"Không tìm thấy selector cho comment_type: {comment_type}")
            return 0
        self.logger.debug(f"Đang đếm {comment_type} với xpath: {xpath}")
        comments = self.dom.find_elements_safe(xpath)
        count = len(comments)
        self.logger.debug(f"Tìm thấy {count} element {comment_type}")

        # DEBUG: In ra HTML của element đầu tiên (nếu có)
        if count > 0 and count < 5:
            try:
                sample_html = comments[0].get_attribute('outerHTML')[:200]
                self.logger.debug(f"Sample HTML: {sample_html}...")
            except:
                pass

        return count

    def _count_level1_in_comment(self, main_comment_element) -> int:
        """
        Đếm số reply cấp 1 trong MỘT bình luận chính

        Tham số:
            main_comment_element: WebElement của bình luận chính

        Trả về:
            Số lượng reply cấp 1
        """
        xpath = ".//div[contains(@aria-label,'Phản hồi bình luận của')]"
        replies = self.dom.find_elements_safe(xpath, parent=main_comment_element)
        return len(replies)

    def _count_level2_in_reply(self, level1_reply_element) -> int:
        """
        Đếm số reply cấp 2 trong MỘT reply cấp 1

        Tham số:
            level1_reply_element: WebElement của reply cấp 1

        Trả về:
            Số lượng reply cấp 2
        """
        xpath = ".//div[contains(@aria-label,'đáp lại phản hồi của')]/div[contains(@aria-label,'đáp lại phản hồi của')]"
        replies = self.dom.find_elements_safe(xpath, parent=level1_reply_element)
        return len(replies)
