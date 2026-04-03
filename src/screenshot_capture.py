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

    REEL_URL_MARKERS = ("/reel/", "/reels/")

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

    def capture_full_page(self, output_dir: Path, prefix: str = "",
                          target_elements: dict = None,
                          target_capture_only: bool = False) -> list:
        """
        Vòng lặp chính: cuộn + chụp viewport + crop vùng post.
        Trả về danh sách đường dẫn file ảnh.
        """
        self.logger.info("Bắt đầu chụp màn hình (viewport scroll+capture)...")

        scroll_step = self.capture_config.get('scroll_step', 900)
        dpr = self._get_device_pixel_ratio()
        self.logger.info(f"Device pixel ratio: {dpr}")
        capture_context = self._resolve_capture_context()

        # Tìm scroll container và post element
        scroll_container_js = self._find_scroll_container()
        post_element = self._find_post_element(capture_context=capture_context)
        crop_bounds = self._get_crop_bounds(
            post_element,
            dpr,
            capture_context=capture_context,
        )

        if target_capture_only and target_elements:
            return self._capture_target_groups(
                output_dir=output_dir,
                prefix=prefix,
                crop_bounds=crop_bounds,
                scroll_container_js=scroll_container_js,
                target_elements=target_elements,
            )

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

            if capture_context.get('is_reel') and part_number >= int(capture_context.get('max_frames', 1) or 1):
                self.logger.info(
                    "Đã đủ %s frame cho reels, dừng capture để tránh cuộn sang reel khác",
                    int(capture_context.get('max_frames', 1) or 1),
                )
                break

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

    def _capture_target_groups(self, output_dir: Path, prefix: str, crop_bounds: dict,
                               scroll_container_js: str, target_elements: dict) -> list:
        """
        Chỉ chụp các viewport chứa comment mục tiêu, và gom nhiều comment gần nhau
        vào cùng một ảnh nếu chúng lọt chung một khung nhìn.
        """
        target_positions = self._get_target_positions(scroll_container_js, target_elements)
        if not target_positions:
            self.logger.warning("Không có vị trí target comment hợp lệ, fallback sang full-page capture")
            return self.capture_full_page(output_dir, prefix, target_elements=None, target_capture_only=False)

        groups = self._group_target_positions(target_positions)
        self.logger.info("Đã gom %s comment mục tiêu thành %s khung hình", len(target_positions), len(groups))

        captured_files = []
        for index, group in enumerate(groups, start=1):
            self._scroll_to_target_group(scroll_container_js, group)
            time.sleep(0.5)

            screenshot_png = self.driver.get_screenshot_as_png()
            cropped = self._crop_to_target_group_frame(
                screenshot_png=screenshot_png,
                crop_bounds=crop_bounds,
                group=group,
                target_elements=target_elements,
            )

            filename = f"{prefix}{index:03d}.png"
            filepath = output_dir / filename
            cropped.save(str(filepath))
            captured_files.append(str(filepath))
            self.logger.info(
                "Chụp nhóm target %s — lưu %s (%s)",
                index,
                filename,
                ", ".join(group['comment_ids'])
            )

        self.logger.info("Hoàn tất chụp %s khung target comment", len(captured_files))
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

    def _find_post_element(self, capture_context: dict = None):
        """Tìm post container element để lấy crop bounds."""
        capture_context = capture_context or {}
        primary_xpath = (
            self.selectors.get('post_container_full', '//hr/ancestor::div[3]')
            if self.include_address_bar
            else self.selectors.get(
                'post_container_content',
                "//hr[contains(@class, 'html-hr')]/ancestor::div[1]/following-sibling::div"
            )
        )
        fallback_xpaths = self._build_post_xpath_fallbacks(
            primary_xpath,
            capture_context=capture_context,
        )

        for xpath in fallback_xpaths:
            try:
                elements = self.driver.find_elements(By.XPATH, xpath)
            except Exception as exc:
                self.logger.debug(f"Lỗi khi thử xpath {xpath}: {exc}")
                continue

            visible_elements = []
            for element in elements:
                try:
                    rect = self.driver.execute_script("""
                        var r = arguments[0].getBoundingClientRect();
                        return {width: r.width, height: r.height, top: r.top, left: r.left};
                    """, element)
                except Exception:
                    continue
                if (rect or {}).get('width', 0) >= 180 and (rect or {}).get('height', 0) >= 120:
                    visible_elements.append((element, rect))

            if not visible_elements:
                continue

            visible_elements.sort(
                key=lambda item: (
                    -float(item[1].get('width', 0) * item[1].get('height', 0)),
                    abs(float(item[1].get('top', 0))),
                    abs(float(item[1].get('left', 0))),
                )
            )
            self.logger.info(f"Tìm thấy post element bằng xpath fallback: {xpath}")
            return visible_elements[0][0]

        element = self._find_post_element_via_js(capture_context=capture_context)
        if element is not None:
            self.logger.info("Tìm thấy post element bằng heuristic JS fallback")
            return element

        self.logger.info("Không tìm thấy post element phù hợp, fallback sang full viewport")
        return None

    def _build_post_xpath_fallbacks(self, primary_xpath: str, capture_context: dict = None) -> list:
        """Tạo danh sách xpath fallback cho nhiều layout Facebook khác nhau."""
        capture_context = capture_context or {}
        candidates = []
        for xpath in [
            self.selectors.get('reel_container_main', "//div[@role='main'][1]")
            if capture_context.get('is_reel') else None,
            "(//div[@role='main'])[1]" if capture_context.get('is_reel') else None,
            primary_xpath,
            self.selectors.get('post_container_content'),
            self.selectors.get('post_container_full'),
            "//div[@role='article']",
            "(//div[@role='main']//div[@role='article'])[1]",
            "(//div[contains(@data-pagelet, 'FeedUnit')])[1]",
            "(//div[contains(@data-pagelet, 'TahoeVideo')])[1]",
            "(//div[@role='dialog']//div[@role='article'])[1]",
            "(//div[@role='feed']//div[@role='article'])[1]",
        ]:
            normalized = str(xpath or "").strip()
            if normalized and normalized not in candidates:
                candidates.append(normalized)
        return candidates

    def _find_post_element_via_js(self, capture_context: dict = None):
        """Fallback cuối: lấy container lớn nhất giống post trong viewport."""
        capture_context = capture_context or {}
        try:
            return self.driver.execute_script("""
                var selectors = arguments[0] || [];

                var best = null;
                var bestScore = 0;
                for (var s = 0; s < selectors.length; s++) {
                    var nodes = document.querySelectorAll(selectors[s]);
                    for (var i = 0; i < nodes.length; i++) {
                        var rect = nodes[i].getBoundingClientRect();
                        if (!rect || rect.width < 180 || rect.height < 120) continue;
                        var score = rect.width * rect.height;
                        if (rect.top < -window.innerHeight || rect.top > window.innerHeight * 1.5) {
                            score = score * 0.5;
                        }
                        if (score > bestScore) {
                            best = nodes[i];
                            bestScore = score;
                        }
                    }
                    if (best) return best;
                }
                return null;
            """, self._build_post_js_selectors(capture_context=capture_context))
        except Exception as exc:
            self.logger.debug(f"JS fallback tìm post element thất bại: {exc}")
            return None

    def _build_post_js_selectors(self, capture_context: dict = None) -> list:
        """Tạo danh sách CSS selector heuristic cho nhiều layout Facebook khác nhau."""
        capture_context = capture_context or {}
        selectors = []
        if capture_context.get('is_reel'):
            selectors.extend([
                'div[role="main"]',
                'main[role="main"]',
            ])
        selectors.extend([
            'div[role="article"]',
            'div[data-pagelet*="FeedUnit"]',
            'div[role="main"] div[data-pagelet]',
            'div[role="dialog"] div[role="article"]',
        ])
        unique_selectors = []
        for selector in selectors:
            normalized = str(selector or '').strip()
            if normalized and normalized not in unique_selectors:
                unique_selectors.append(normalized)
        return unique_selectors

    def _resolve_capture_context(self) -> dict:
        """Xác định loại nội dung để chọn selector/crop phù hợp."""
        current_url = str(getattr(self.driver, 'current_url', '') or '')
        normalized_url = current_url.lower()

        if not normalized_url:
            try:
                normalized_url = str(self.driver.execute_script(
                    "return window.location.href || '';"
                ) or '').lower()
            except Exception:
                normalized_url = ""

        is_reel = self._looks_like_reel_url(normalized_url)
        right_extra = float(self.capture_config.get('reel_right_extra', 30) or 0)
        max_frames = max(1, int(self.capture_config.get('reel_max_frames', 1) or 1))
        context = {
            'current_url': current_url or normalized_url,
            'is_reel': is_reel,
            'reel_right_extra': max(0.0, right_extra),
            'max_frames': max_frames,
        }
        if is_reel:
            self.logger.info(
                "Phát hiện layout reels, ưu tiên crop theo role=main, nới phải %.1fpx, giới hạn %s frame",
                context['reel_right_extra'],
                context['max_frames'],
            )
        return context

    @classmethod
    def _looks_like_reel_url(cls, url: str) -> bool:
        """Nhận diện URL reel/reels để dùng layout crop riêng."""
        normalized = str(url or '').strip().lower()
        if not normalized:
            return False
        return any(marker in normalized for marker in cls.REEL_URL_MARKERS)

    # ------------------------------------------------------------------
    # Private — crop
    # ------------------------------------------------------------------

    def _get_device_pixel_ratio(self) -> float:
        return self.driver.execute_script("return window.devicePixelRatio || 1;")

    def _get_crop_bounds(self, post_element, dpr: float, capture_context: dict = None) -> dict:
        """
        Lấy tọa độ crop theo khung post/dialog thực tế để bỏ phần thừa.
        """
        capture_context = capture_context or {}
        if post_element is None:
            viewport = self.driver.execute_script("""
                return {
                    width: window.innerWidth || document.documentElement.clientWidth || 1920,
                    height: window.innerHeight || document.documentElement.clientHeight || 1080
                };
            """) or {}
            viewport_width = max(1, int(float(viewport.get('width', 1920))))
            viewport_height = max(1, int(float(viewport.get('height', 1080))))
            right = int(viewport_width * dpr)
            bottom = int(viewport_height * dpr)
            self.logger.info(
                "Crop bounds fallback full viewport: left=0px, right=%spx, top=0px, bottom=%spx (dpr=%s)",
                right,
                bottom,
                dpr
            )
            return {'left': 0, 'right': right, 'top': 0, 'bottom': bottom, 'dpr': dpr}

        rect = self.driver.execute_script("""
            var r = arguments[0].getBoundingClientRect();
            var dialog = document.querySelector('[role="dialog"]');
            var dialogRect = null;
            if (dialog) {
                var dr = dialog.getBoundingClientRect();
                if (dr.width > 200 && dr.height > 200) {
                    dialogRect = {
                        top: dr.top,
                        right: dr.right,
                        bottom: dr.bottom,
                        left: dr.left,
                        width: dr.width,
                        height: dr.height
                    };
                }
            }
            return {
                left: r.left,
                width: r.width,
                right: r.right,
                top: r.top,
                bottom: r.bottom,
                viewportWidth: window.innerWidth || document.documentElement.clientWidth || r.right,
                dialog: dialogRect
            };
        """, post_element)

        effective_left = rect['left']
        effective_right = rect['right']
        effective_top = max(0, rect.get('top', 0))
        effective_bottom = rect.get('bottom', 0)

        dialog_rect = rect.get('dialog') or {}
        if dialog_rect:
            effective_left = min(effective_left, dialog_rect.get('left', effective_left))
            effective_right = max(effective_right, dialog_rect.get('right', effective_right))
            effective_top = max(0, dialog_rect.get('top', effective_top))
            effective_bottom = max(effective_bottom, dialog_rect.get('bottom', effective_bottom))

        if capture_context.get('is_reel'):
            right_extra = float(capture_context.get('reel_right_extra', 0) or 0)
            viewport_width = max(float(rect.get('viewportWidth', effective_right) or effective_right), 1.0)
            effective_right = min(viewport_width, effective_right + right_extra)

        left = int(effective_left * dpr)
        right = int(effective_right * dpr)
        top = int(effective_top * dpr)
        bottom = int(effective_bottom * dpr)

        left = max(0, left)
        top = max(0, top)

        self.logger.info(
            "Crop bounds: left=%spx, right=%spx, top=%spx, bottom=%spx (dpr=%s)",
            left,
            right,
            top,
            bottom,
            dpr
        )
        return {'left': left, 'right': right, 'top': top, 'bottom': bottom, 'dpr': dpr}

    def _crop_to_post_area(self, screenshot_png: bytes, crop_bounds: dict) -> Image.Image:
        """Crop ảnh viewport xuống khung post/dialog thực tế."""
        img = Image.open(io.BytesIO(screenshot_png))
        img_width, img_height = img.size

        left = crop_bounds['left']
        right = min(crop_bounds['right'], img_width)
        top = min(max(0, crop_bounds.get('top', 0)), img_height)
        bottom = min(max(top + 1, crop_bounds.get('bottom', img_height)), img_height)

        cropped = img.crop((left, top, right, bottom))
        return cropped

    def _crop_to_target_group_frame(self, screenshot_png: bytes, crop_bounds: dict,
                                    group: dict, target_elements: dict) -> Image.Image:
        """
        Crop riêng khung quanh target group để ảnh không giữ toàn bộ viewport.
        """
        img = Image.open(io.BytesIO(screenshot_png))
        img_width, img_height = img.size

        dpr = max(crop_bounds.get('dpr', 1), 1)
        viewport_width_css = img_width / dpr
        viewport_height_css = img_height / dpr

        group_bounds = self._get_group_viewport_bounds(group, target_elements)
        horizontal_bounds = self._calculate_target_horizontal_bounds(
            viewport_width=viewport_width_css,
            default_left=crop_bounds['left'] / dpr,
            default_right=min(crop_bounds['right'], img_width) / dpr,
            group_bounds=group_bounds,
        )
        vertical_bounds = self._calculate_target_vertical_bounds(
            viewport_height=viewport_height_css,
            default_top=crop_bounds.get('top', 0) / dpr,
            default_bottom=min(crop_bounds.get('bottom', img_height), img_height) / dpr,
            group_bounds=group_bounds,
        )

        left = max(0, int(horizontal_bounds['left'] * dpr))
        right = min(img_width, int(horizontal_bounds['right'] * dpr))
        top = max(0, int(vertical_bounds['top'] * dpr))
        bottom = min(img_height, int(vertical_bounds['bottom'] * dpr))

        self.logger.debug(
            "Target crop bounds for %s: left=%s right=%s top=%s bottom=%s "
            "(viewportHeightCss=%.2f, groupBounds=%s)",
            ",".join(group.get('comment_ids', [])),
            left,
            right,
            top,
            bottom,
            viewport_height_css,
            group_bounds,
        )

        return img.crop((left, top, right, bottom))

    def _calculate_target_horizontal_bounds(self, viewport_width: float,
                                            default_left: float, default_right: float,
                                            group_bounds: dict = None) -> dict:
        """
        Tính vùng crop ngang cho target frame.
        Mặc định giữ nguyên chiều ngang của post để không cắt cụt bố cục bài viết.
        """
        viewport_width = max(float(viewport_width or 0), 1.0)
        default_left = max(0.0, float(default_left or 0.0))
        default_right = min(viewport_width, float(default_right or viewport_width))
        keep_post_width = bool(self.capture_config.get('target_frame_keep_post_width', True))

        if keep_post_width or not group_bounds:
            return {'left': default_left, 'right': default_right}

        side_margin = float(self.capture_config.get('target_frame_side_margin', 48))
        group_left = max(0.0, float(group_bounds.get('left', default_left)))
        group_right = min(viewport_width, float(group_bounds.get('right', default_right)))
        left = max(0.0, group_left - side_margin)
        right = min(viewport_width, group_right + side_margin)

        if right <= left:
            return {'left': default_left, 'right': default_right}

        return {'left': left, 'right': right}

    def _get_group_viewport_bounds(self, group: dict, target_elements: dict) -> dict:
        """
        Lấy bounding box hiện tại của cả nhóm target trong viewport.
        """
        elements = [
            target_elements[comment_id]
            for comment_id in group.get('comment_ids', [])
            if comment_id in (target_elements or {})
        ]
        if not elements:
            return None

        try:
            bounds = self.driver.execute_script("""
                var elements = arguments[0] || [];
                var bounds = null;

                function readNumberAttr(node, name) {
                    var raw = node.getAttribute(name);
                    if (raw === null || raw === undefined || raw === '') return null;
                    var value = parseFloat(raw);
                    return Number.isFinite(value) ? value : null;
                }

                function getEffectiveRect(node) {
                    var rect = node.getBoundingClientRect();
                    if (!rect || rect.width <= 0 || rect.height <= 0) return null;

                    var focusTop = readNumberAttr(node, 'data-fb-target-focus-top');
                    var focusRight = readNumberAttr(node, 'data-fb-target-focus-right');
                    var focusBottom = readNumberAttr(node, 'data-fb-target-focus-bottom');
                    var focusLeft = readNumberAttr(node, 'data-fb-target-focus-left');

                    if (
                        focusTop !== null &&
                        focusRight !== null &&
                        focusBottom !== null &&
                        focusLeft !== null &&
                        focusRight > focusLeft &&
                        focusBottom > focusTop
                    ) {
                        return {
                            top: rect.top + focusTop,
                            bottom: rect.top + focusBottom,
                            left: rect.left + focusLeft,
                            right: rect.left + focusRight,
                            width: focusRight - focusLeft,
                            height: focusBottom - focusTop
                        };
                    }

                    return {
                        top: rect.top,
                        bottom: rect.bottom,
                        left: rect.left,
                        right: rect.right,
                        width: rect.width,
                        height: rect.height
                    };
                }

                for (var i = 0; i < elements.length; i++) {
                    var rect = getEffectiveRect(elements[i]);
                    if (!rect || rect.width <= 0 || rect.height <= 0) continue;

                    if (!bounds) {
                        bounds = {
                            top: rect.top,
                            bottom: rect.bottom,
                            left: rect.left,
                            right: rect.right
                        };
                        continue;
                    }

                    bounds.top = Math.min(bounds.top, rect.top);
                    bounds.bottom = Math.max(bounds.bottom, rect.bottom);
                    bounds.left = Math.min(bounds.left, rect.left);
                    bounds.right = Math.max(bounds.right, rect.right);
                }

                if (!bounds) return null;
                bounds.height = bounds.bottom - bounds.top;
                bounds.width = bounds.right - bounds.left;
                return bounds;
            """, elements)
        except Exception as exc:
            self.logger.debug(
                "Không thể lấy viewport bounds cho nhóm %s: %s",
                ",".join(group.get('comment_ids', [])),
                str(exc)
            )
            return None

        return bounds

    def _calculate_target_vertical_bounds(self, viewport_height: float,
                                          default_top: float = 0.0,
                                          default_bottom: float = None,
                                          group_bounds: dict = None) -> dict:
        """
        Tính vùng crop dọc để target nằm gần giữa khung và không bị cắt cụt.
        """
        viewport_height = max(float(viewport_height or 0), 1.0)
        default_top = max(0.0, float(default_top or 0.0))
        default_bottom = (
            min(viewport_height, float(default_bottom))
            if default_bottom is not None else viewport_height
        )
        margin = float(self.capture_config.get('target_frame_margin', 40))
        min_height = float(self.capture_config.get('target_frame_min_height', 420))

        if not group_bounds:
            return {'top': default_top, 'bottom': max(default_top + 1.0, default_bottom)}

        group_top = max(0.0, float(group_bounds.get('top', 0.0)))
        group_bottom = min(viewport_height, float(group_bounds.get('bottom', viewport_height)))
        group_height = max(1.0, group_bottom - group_top)
        desired_height = min(
            viewport_height,
            max(group_height + (margin * 2.0), min_height)
        )
        group_center = (group_top + group_bottom) / 2.0
        top = group_center - (desired_height / 2.0)
        bottom = top + desired_height

        if top < default_top:
            bottom = min(default_bottom, bottom + (default_top - top))
            top = default_top

        if bottom > default_bottom:
            top = max(default_top, top - (bottom - default_bottom))
            bottom = default_bottom

        return {'top': top, 'bottom': bottom}

    def _get_target_positions(self, scroll_container_js: str, target_elements: dict) -> list:
        """
        Tính vị trí tuyệt đối của các comment mục tiêu trong scroll container.
        """
        positions = []
        for comment_id, element in (target_elements or {}).items():
            try:
                position = self.driver.execute_script(f"""
                    var el = arguments[0];
                    var c = {scroll_container_js};
                    var rect = el.getBoundingClientRect();

                    if (c) {{
                        var cr = c.getBoundingClientRect();
                        return {{
                            commentId: arguments[1],
                            top: c.scrollTop + (rect.top - cr.top),
                            bottom: c.scrollTop + (rect.bottom - cr.top),
                            height: rect.height,
                            clientHeight: c.clientHeight,
                            scrollHeight: c.scrollHeight,
                            containerTop: cr.top
                        }};
                    }}

                    var pageTop = window.pageYOffset || document.documentElement.scrollTop || 0;
                    return {{
                        commentId: arguments[1],
                        top: pageTop + rect.top,
                        bottom: pageTop + rect.bottom,
                        height: rect.height,
                        clientHeight: window.innerHeight,
                        scrollHeight: document.documentElement.scrollHeight,
                        containerTop: 0
                    }};
                """, element, str(comment_id))
            except Exception as exc:
                self.logger.debug("Không thể lấy vị trí comment %s: %s", comment_id, str(exc))
                continue

            if not position:
                continue
            positions.append(position)

        positions.sort(key=lambda item: item['top'])
        return positions

    def _group_target_positions(self, positions: list) -> list:
        """
        Gom các comment mục tiêu vào cùng một viewport nếu chiều cao nhóm vừa khung.
        """
        if not positions:
            return []

        groups = []
        margin = self.capture_config.get('target_frame_margin', 40)
        client_height = positions[0]['clientHeight']
        usable_height = max(100, client_height - (margin * 2))

        current_group = {
            'comment_ids': [positions[0]['commentId']],
            'top': positions[0]['top'],
            'bottom': positions[0]['bottom'],
            'clientHeight': client_height,
            'scrollHeight': positions[0]['scrollHeight'],
        }

        for position in positions[1:]:
            proposed_top = min(current_group['top'], position['top'])
            proposed_bottom = max(current_group['bottom'], position['bottom'])

            if proposed_bottom - proposed_top <= usable_height:
                current_group['comment_ids'].append(position['commentId'])
                current_group['top'] = proposed_top
                current_group['bottom'] = proposed_bottom
                current_group['scrollHeight'] = max(current_group['scrollHeight'], position['scrollHeight'])
            else:
                groups.append(current_group)
                current_group = {
                    'comment_ids': [position['commentId']],
                    'top': position['top'],
                    'bottom': position['bottom'],
                    'clientHeight': position['clientHeight'],
                    'scrollHeight': position['scrollHeight'],
                }

        groups.append(current_group)
        return groups

    def _scroll_to_target_group(self, scroll_container_js: str, group: dict):
        """
        Cuộn đến vị trí đẹp để nhóm target nằm trong viewport hiện tại.
        """
        margin = self.capture_config.get('target_frame_margin', 40)
        client_height = group['clientHeight']
        scroll_height = group['scrollHeight']
        group_height = group['bottom'] - group['top']
        max_scroll_top = max(0, int(scroll_height - client_height))
        group_center = (group['top'] + group['bottom']) / 2

        if group_height < client_height:
            desired_top = int(group_center - (client_height / 2))
        else:
            desired_top = int(group['top'] - margin)

        desired_top = min(desired_top, max_scroll_top)
        desired_top = max(0, desired_top)

        self.driver.execute_script(f"""
            var c = {scroll_container_js};
            if (c) {{
                c.scrollTop = arguments[0];
            }} else {{
                window.scrollTo(0, arguments[0]);
            }}
        """, desired_top)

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
