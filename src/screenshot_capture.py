"""
Module chụp màn hình từng phần — vừa cuộn vừa chụp viewport
"""

import logging
import time
from pathlib import Path
from PIL import Image
import io
from selenium.webdriver.common.by import By


class ScreenshotCapture:
    """
    Chụp màn hình bằng cách cuộn viewport + crop vùng bài viết.
    Nếu include_comments=True, tự động click nút load comment trong khi cuộn.
    """

    def __init__(self, driver, config: dict = None,
                 include_address_bar: bool = True,
                 include_comments: bool = False):
        self.driver = driver
        self.config = config or {}
        self.include_address_bar = include_address_bar
        self.include_comments = include_comments
        self.logger = logging.getLogger("FacebookScreenshot.ScreenshotCapture")

        self.selectors = self.config.get('facebook_selectors', {})
        self.comment_config = self.config.get('comments', {})
        self.capture_config = self.config.get('capture', {})

    # ------------------------------------------------------------------
    # Public
    # ------------------------------------------------------------------

    def capture_full_page(self, output_dir: Path, prefix: str = "") -> list:
        """
        Vòng lặp chính: cuộn + chụp viewport + crop vùng post.
        Trả về danh sách đường dẫn file ảnh.
        """
        self.logger.info("Bắt đầu chụp màn hình (viewport scroll+capture)...")

        scroll_step = self.capture_config.get('scroll_step', 900)
        dpr = self._get_device_pixel_ratio()
        self.logger.info(f"Device pixel ratio: {dpr}")

        # Tìm scroll container và post element
        scroll_container_js = self._find_scroll_container()
        post_element = self._find_post_element()
        crop_bounds = self._get_crop_bounds(post_element, dpr)

        # Cuộn về đầu
        self.driver.execute_script(f"""
            var c = {scroll_container_js};
            if (c) c.scrollTop = 0; else window.scrollTo(0, 0);
        """)
        time.sleep(1)

        captured_files = []
        part_number = 0
        prev_scroll_top = -1

        while True:
            # Nếu include_comments: click nút comment trong viewport hiện tại
            if self.include_comments:
                self._handle_comment_buttons()

            # Chụp viewport
            part_number += 1
            screenshot_png = self.driver.get_screenshot_as_png()
            cropped = self._crop_to_post_area(screenshot_png, crop_bounds)

            filename = f"{prefix}{part_number:03d}.png"
            filepath = output_dir / filename
            cropped.save(str(filepath))
            captured_files.append(str(filepath))
            self.logger.info(f"Chụp phần {part_number} — lưu {filename}")

            # Cuộn xuống scroll_step
            scroll_info = self.driver.execute_script(f"""
                var c = {scroll_container_js};
                if (c) {{
                    var beforeTop = c.scrollTop;
                    c.scrollTop += {scroll_step};
                    return {{scrollTop: c.scrollTop, beforeTop: beforeTop, scrollHeight: c.scrollHeight, clientHeight: c.clientHeight}};
                }} else {{
                    var beforeTop = window.pageYOffset || document.documentElement.scrollTop;
                    window.scrollBy(0, {scroll_step});
                    var afterTop = window.pageYOffset || document.documentElement.scrollTop;
                    return {{scrollTop: afterTop, beforeTop: beforeTop, scrollHeight: document.documentElement.scrollHeight, clientHeight: window.innerHeight}};
                }}
            """)
            time.sleep(0.5)

            new_scroll_top = scroll_info['scrollTop']
            self.logger.debug(
                f"Scroll: before={scroll_info['beforeTop']}, after={new_scroll_top}, "
                f"scrollHeight={scroll_info['scrollHeight']}, clientHeight={scroll_info['clientHeight']}"
            )

            # Nếu scrollTop không đổi → hết nội dung
            if new_scroll_top == prev_scroll_top:
                self.logger.info("scrollTop không đổi — đã hết nội dung")
                break
            prev_scroll_top = new_scroll_top

        self.logger.info(f"Hoàn tất chụp {len(captured_files)} phần")
        return captured_files

    # ------------------------------------------------------------------
    # Private — scroll container & post element
    # ------------------------------------------------------------------

    def _find_scroll_container(self) -> str:
        """
        Trả về đoạn JS expression tìm scroll container.
        Tìm element scrollable lớn nhất trên trang (popup hoặc toàn trang).
        """
        info = self.driver.execute_script("""
            // Tìm TẤT CẢ element scrollable trên trang (không chỉ trong popup)
            var candidates = [];
            var all = document.querySelectorAll('*');
            for (var i = 0; i < all.length; i++) {
                var el = all[i];
                var style = window.getComputedStyle(el);
                var ov = style.overflowY;
                var sh = el.scrollHeight;
                var ch = el.clientHeight;
                // Element thực sự scrollable: có overflow cho phép scroll VÀ nội dung tràn
                if ((ov === 'auto' || ov === 'scroll') && sh > ch && ch > 100) {
                    candidates.push({
                        index: i,
                        tag: el.tagName,
                        scrollHeight: sh,
                        clientHeight: ch,
                        overflowY: ov,
                        role: el.getAttribute('role') || '',
                        className: (el.className || '').substring(0, 60)
                    });
                }
            }

            // Sắp xếp theo scrollHeight giảm dần
            candidates.sort(function(a, b) { return b.scrollHeight - a.scrollHeight; });

            // Kiểm tra popup
            var popup = document.querySelector('[role="dialog"]');
            var hasPopup = !!popup;

            return {
                hasPopup: hasPopup,
                popupSH: popup ? popup.scrollHeight : 0,
                popupCH: popup ? popup.clientHeight : 0,
                windowSH: document.documentElement.scrollHeight,
                windowCH: window.innerHeight,
                candidates: candidates.slice(0, 8)
            };
        """)

        self.logger.info(f"Scroll container scan: hasPopup={info['hasPopup']}, "
                         f"window={info['windowSH']}x{info['windowCH']}, "
                         f"candidates={len(info['candidates'])}")
        for c in info.get('candidates', []):
            self.logger.debug(f"  Candidate: {c['tag']} role={c['role']} "
                              f"SH={c['scrollHeight']} CH={c['clientHeight']} "
                              f"overflow={c['overflowY']} class={c['className']}")

        candidates = info.get('candidates', [])

        if candidates:
            best = candidates[0]
            self.logger.info(
                f"Scroll container: {best['tag']} role={best['role']} "
                f"scrollHeight={best['scrollHeight']}px, clientHeight={best['clientHeight']}px"
            )
            # JS: tìm lại container — element scrollable có scrollHeight lớn nhất
            return """(function(){
                var best = null;
                var bestSH = 0;
                var all = document.querySelectorAll('*');
                for (var i = 0; i < all.length; i++) {
                    var style = window.getComputedStyle(all[i]);
                    var ov = style.overflowY;
                    var sh = all[i].scrollHeight;
                    var ch = all[i].clientHeight;
                    if ((ov === 'auto' || ov === 'scroll') && sh > ch && ch > 100) {
                        if (sh > bestSH) {
                            best = all[i];
                            bestSH = sh;
                        }
                    }
                }
                return best;
            })()"""

        # Không tìm thấy scrollable element → dùng window
        self.logger.info("Scroll container: window (không tìm thấy scrollable element)")
        return "null"

    def _find_post_element(self):
        """Tìm post container element để lấy crop bounds."""
        if self.include_address_bar:
            xpath = self.selectors.get('post_container_full', '//hr/ancestor::div[3]')
        else:
            xpath = self.selectors.get(
                'post_container_content',
                "//hr[contains(@class, 'html-hr')]/ancestor::div[1]/following-sibling::div"
            )

        try:
            element = self.driver.find_element(By.XPATH, xpath)
            self.logger.info(f"Tìm thấy post element: {xpath}")
            return element
        except Exception as e:
            self.logger.error(f"Không tìm thấy post element: {xpath} — {e}")
            raise

    # ------------------------------------------------------------------
    # Private — crop
    # ------------------------------------------------------------------

    def _get_device_pixel_ratio(self) -> float:
        return self.driver.execute_script("return window.devicePixelRatio || 1;")

    def _get_crop_bounds(self, post_element, dpr: float) -> dict:
        """
        Lấy tọa độ crop ngang từ post element.
        Trả về dict {left, right} tính theo pixel ảnh (đã nhân dpr).
        Crop dọc = toàn bộ viewport height.
        """
        rect = self.driver.execute_script("""
            var r = arguments[0].getBoundingClientRect();
            return {left: r.left, width: r.width, right: r.right};
        """, post_element)

        left = int(rect['left'] * dpr)
        right = int(rect['right'] * dpr)

        # Đảm bảo không âm
        left = max(0, left)

        self.logger.info(f"Crop bounds: left={left}px, right={right}px (dpr={dpr})")
        return {'left': left, 'right': right, 'dpr': dpr}

    def _crop_to_post_area(self, screenshot_png: bytes, crop_bounds: dict) -> Image.Image:
        """Crop ảnh viewport xuống chỉ còn vùng post (cắt ngang)."""
        img = Image.open(io.BytesIO(screenshot_png))
        img_width, img_height = img.size

        left = crop_bounds['left']
        right = min(crop_bounds['right'], img_width)

        # Crop: (left, top, right, bottom)
        cropped = img.crop((left, 0, right, img_height))
        return cropped

    # ------------------------------------------------------------------
    # Private — comment buttons
    # ------------------------------------------------------------------

    def _handle_comment_buttons(self):
        """
        Tìm và click các nút load comment nằm trong viewport hiện tại.
        Các nút: "Xem thêm bình luận", "đã trả lời", "Xem phản hồi khác"
        Tôn trọng config: load_level.
        """
        load_level = self.comment_config.get('load_level', 'main_only')
        wait_time = self.comment_config.get('wait_after_click', 2.0)

        # 1. Nút "Xem thêm bình luận" (load thêm comment chính)
        view_more_xpath = self.selectors.get(
            'view_more_comments',
            "//div[@role='button']//span[contains(text(),'Xem thêm bình luận') or contains(text(),'View more comments')]"
        )
        self._click_visible_buttons(view_more_xpath, wait_time, max_clicks=3, label="Xem thêm bình luận")

        # 2. Nút "đã trả lời" (mở reply cấp 1)
        if load_level in ('level_1', 'level_2', 'all'):
            reply_xpath = self.selectors.get(
                'view_replies_button',
                "//div[@role='button']//span[contains(text(),'đã trả lời') or contains(text(),'replied')]"
            )
            self._click_visible_buttons(reply_xpath, wait_time, max_clicks=5, label="đã trả lời")

        # 3. Nút "Xem phản hồi khác" (load thêm reply)
        if load_level in ('level_2', 'all'):
            more_replies_xpath = self.selectors.get(
                'view_more_replies',
                "//span[contains(@class,'html-span')]//span[contains(text(),'View more replies') or contains(text(),'Xem phản hồi khác')]"
            )
            self._click_visible_buttons(more_replies_xpath, wait_time, max_clicks=3, label="Xem phản hồi khác")

    def _click_visible_buttons(self, xpath: str, wait_time: float,
                               max_clicks: int = 3, label: str = ""):
        """
        Tìm tất cả nút khớp xpath, click những nút nằm trong scroll container viewport.
        """
        try:
            buttons = self.driver.find_elements(By.XPATH, xpath)
        except Exception:
            return

        if not buttons:
            return

        clicked = 0
        for btn in buttons:
            if clicked >= max_clicks:
                break
            if self._is_in_scroll_viewport(btn):
                if self._click_button_safe(btn):
                    clicked += 1
                    self.logger.info(f"Click nút [{label}] ({clicked}/{max_clicks})")
                    time.sleep(wait_time)

    def _is_in_scroll_viewport(self, element) -> bool:
        """
        Kiểm tra element có nhìn thấy được trong scroll container không.
        Dùng getBoundingClientRect — nếu element nằm trong vùng hiển thị
        của scroll container (hoặc window) thì trả về True.
        """
        try:
            return self.driver.execute_script("""
                var el = arguments[0];
                var r = el.getBoundingClientRect();

                // Element phải có kích thước > 0
                if (r.width === 0 || r.height === 0) return false;

                // Tìm scroll container gần nhất
                var parent = el.parentElement;
                while (parent) {
                    var ov = window.getComputedStyle(parent).overflowY;
                    if ((ov === 'auto' || ov === 'scroll') && parent.scrollHeight > parent.clientHeight) {
                        var pr = parent.getBoundingClientRect();
                        // Element phải nằm trong vùng hiển thị của container
                        return r.top >= pr.top && r.bottom <= pr.bottom;
                    }
                    parent = parent.parentElement;
                }

                // Fallback: kiểm tra trong window viewport
                return r.top >= 0 && r.bottom <= window.innerHeight;
            """, element)
        except Exception:
            return False

    def _click_button_safe(self, element) -> bool:
        """Click 1 nút an toàn: scrollIntoView + JS click."""
        try:
            self.driver.execute_script(
                "arguments[0].scrollIntoView({block: 'center'});", element
            )
            time.sleep(0.3)
            self.driver.execute_script("arguments[0].click();", element)
            return True
        except Exception as e:
            self.logger.debug(f"Click thất bại: {e}")
            return False
