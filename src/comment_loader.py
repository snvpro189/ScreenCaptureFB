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
        self.set_filter()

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

    def set_filter(self):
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
            # Click nút mở menu sắp xếp. Facebook thay layout thường xuyên nên
            # thử nhiều xpath fallback thay vì phụ thuộc một selector cứng.
            sort_button_xpaths = self._build_sort_button_xpaths()
            self.logger.debug("Tìm nút sắp xếp với %s xpath fallback", len(sort_button_xpaths))

            sort_button = self._find_first_matching_element(sort_button_xpaths)

            if not sort_button:
                self.logger.info("Không tìm thấy nút sắp xếp bình luận, giữ nguyên thứ tự mặc định")
                return

            self.logger.debug("Đã tìm thấy nút sắp xếp, đang click...")
            self.driver.execute_script("arguments[0].click();", sort_button)
            time.sleep(1)

            # Chọn filter
            filter_xpaths = self._build_filter_option_xpaths(filter_key)
            self.logger.debug("Tìm filter '%s' với %s xpath fallback", filter_key, len(filter_xpaths))

            filter_option = self._find_first_matching_element(filter_xpaths)

            if filter_option:
                self.driver.execute_script("arguments[0].click();", filter_option)
                time.sleep(2)  # Đợi tải lại
                self.logger.info(f"Đã chọn filter: {sort_by}")
            else:
                self.logger.warning(f"Không tìm thấy filter: {sort_by}")

        except Exception as e:
            self.logger.warning(f"Không thể chọn filter: {str(e)}")

    def _find_first_matching_element(self, xpaths):
        """Tìm element đầu tiên khớp trong danh sách xpath fallback."""
        for xpath in xpaths or []:
            normalized = str(xpath or "").strip()
            if not normalized:
                continue
            element = self.dom.find_element_safe(normalized)
            if element:
                return element
        return None

    def _build_sort_button_xpaths(self):
        configured = str(self.dom.selectors.get('comment_sort_button') or "").strip()
        candidates = [
            configured,
            "//div[@role='button' and (@aria-label='Phù hợp nhất' or @aria-label='Most relevant' or @aria-label='Tất cả bình luận' or @aria-label='All comments' or @aria-label='Mới nhất' or @aria-label='Newest')]",
            "//div[@role='button'][.//span[contains(normalize-space(.), 'Phù hợp nhất') or contains(normalize-space(.), 'Most relevant') or contains(normalize-space(.), 'Tất cả bình luận') or contains(normalize-space(.), 'All comments') or contains(normalize-space(.), 'Mới nhất') or contains(normalize-space(.), 'Newest')]]",
            "//span[contains(normalize-space(.), 'Phù hợp nhất') or contains(normalize-space(.), 'Most relevant') or contains(normalize-space(.), 'Tất cả bình luận') or contains(normalize-space(.), 'All comments') or contains(normalize-space(.), 'Mới nhất') or contains(normalize-space(.), 'Newest')]/ancestor::*[@role='button'][1]",
        ]
        return self._dedupe_xpaths(candidates)

    def _build_filter_option_xpaths(self, filter_key: str):
        configured = str(self.dom.selectors.get(filter_key) or "").strip()
        option_labels = {
            'filter_all_comments': ['Tất cả bình luận', 'All comments'],
            'filter_newest': ['Mới nhất', 'Newest'],
            'filter_most_relevant': ['Phù hợp nhất', 'Most relevant'],
        }
        labels = option_labels.get(filter_key, [])
        label_predicate = " or ".join(
            [f"contains(normalize-space(.), '{label}')" for label in labels]
        )
        candidates = [configured]
        if label_predicate:
            candidates.extend([
                f"//div[@role='menu']//span[{label_predicate}]/ancestor::*[@role='menuitem'][1]",
                f"//div[@role='menu']//span[{label_predicate}]/ancestor::div[@role='button'][1]",
                f"//span[{label_predicate}]/ancestor::*[@role='menuitem'][1]",
                f"//span[{label_predicate}]/ancestor::div[@role='button'][1]",
            ])
        return self._dedupe_xpaths(candidates)

    @staticmethod
    def _dedupe_xpaths(candidates):
        result = []
        for xpath in candidates or []:
            normalized = str(xpath or "").strip()
            if normalized and normalized not in result:
                result.append(normalized)
        return result

    def _load_all_main_comments(self):
        """
        Tải bình luận chính cho đến khi đạt max_main_comments hoặc hết nút
        """
        max_attempts = self.config.get('max_load_attempts', 100)
        wait_time = self.config.get('wait_after_click', 2.0)
        max_main = self.config.get('max_main_comments', 0)

        # Đếm số bình luận chính ban đầu
        initial_count = self._count_comments('main')
        self.logger.info(f"Số bình luận chính ban đầu: {initial_count}")

        view_more_xpath = self.dom.selectors.get('view_more_comments')
        loaded_count = 0

        if max_main > 0:
            self.logger.info(f"Đang tải bình luận chính (tối đa {max_main})...")
        else:
            self.logger.info("Đang tải TẤT CẢ bình luận chính...")

        for attempt in range(max_attempts):
            try:
                # Kiểm tra đã đủ chưa
                current_count = self._count_comments('main')
                if max_main > 0 and current_count >= max_main:
                    self.logger.info(f"Đã đủ {max_main} bình luận chính")
                    break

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
        reply_button_xpath = self.dom.selectors.get('view_replies_button')
        reply_button = self.dom.find_element_safe(
            reply_button_xpath,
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
        more_replies_xpath = self.dom.selectors.get('view_more_replies')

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
                    more_replies_xpath,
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
        Tìm lại level1_replies mỗi lần loop để tránh StaleElementReferenceException

        Tham số:
            main_comment_element: WebElement của bình luận chính
            comment_num: Số thứ tự bình luận
            load_level: Cấp độ load ('level_2', 'all')
        """
        wait_time = self.config.get('wait_after_click', 2.0)
        max_level2 = self.config.get('max_level2_replies', 0)
        level1_counter_xpath = self.dom.selectors.get('comment_level1_counter')
        reply_button_xpath = self.dom.selectors.get('view_replies_button')

        # Đếm tổng số reply cấp 1 ban đầu
        initial_level1_count = len(self.dom.find_elements_safe(
            level1_counter_xpath,
            parent=main_comment_element
        ))
        self.logger.info(f"  Comment #{comment_num}: Xử lý {initial_level1_count} reply cấp 1 để load cấp 2")

        # Loop theo index thay vì cache list
        reply_num = 0
        while True:
            try:
                # Tìm lại tất cả reply cấp 1 mỗi lần loop (tránh stale element)
                level1_replies = self.dom.find_elements_safe(
                    level1_counter_xpath,
                    parent=main_comment_element
                )

                # Nếu đã xử lý hết
                if reply_num >= len(level1_replies):
                    break

                level1_reply = level1_replies[reply_num]
                reply_num += 1

                # Tìm nút "đã trả lời" trong reply cấp 1 này
                reply_button = self.dom.find_element_safe(
                    reply_button_xpath,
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
        more_replies_xpath = self.dom.selectors.get('view_more_replies')

        for _ in range(max_attempts):
            try:
                # Đếm reply cấp 2 hiện tại
                current_count = self._count_level2_in_reply(level1_reply_element)

                # Kiểm tra đã đủ chưa
                if max_level2 > 0 and current_count >= max_level2:
                    break

                # Tìm nút "Xem phản hồi khác" trong reply cấp 1 này
                button = self.dom.find_element_safe(
                    more_replies_xpath,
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
        xpath = self.dom.selectors.get('comment_level1_counter')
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
        xpath = self.dom.selectors.get('comment_level2_counter')
        replies = self.dom.find_elements_safe(xpath, parent=level1_reply_element)
        return len(replies)
