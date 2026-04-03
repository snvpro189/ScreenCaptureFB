"""
Module xử lý giao diện trang Facebook
"""

import logging
from selenium.common.exceptions import JavascriptException


class UIProcessor:
    """
    Xử lý giao diện: ẩn phần tử thừa, highlight từ khóa
    """
    
    def __init__(self, driver, config: dict = None):
        """
        Khởi tạo UIProcessor
        
        Tham số:
            driver: Selenium WebDriver instance
            config: Dictionary cấu hình
        """
        self.driver = driver
        self.config = config or {}
        self.logger = logging.getLogger("FacebookScreenshot.UIProcessor")
    
    def hide_unnecessary_elements(self):
        """
        Ẩn các phần tử không cần thiết (sidebar, quảng cáo, chat...)
        """
        self.logger.info("Đang ẩn các phần tử không cần thiết...")
        
        # CSS để ẩn các phần tử
        hide_css = """
        /* Ẩn sidebar bên phải */
        div[role="complementary"] { display: none !important; }
        
        /* Ẩn thanh điều hướng trên */
        div[role="banner"] { display: none !important; }
        
        /* Ẩn thanh menu bên trái */
        div[role="navigation"] { display: none !important; }
        
        /* Ẩn chat box */
        div[role="region"][aria-label*="Messenger"] { display: none !important; }
        div[role="region"][aria-label*="Chat"] { display: none !important; }
        
        /* Ẩn quảng cáo */
        div[data-pagelet*="FeedUnit"] { display: none !important; }
        """
        
        try:
            # Inject CSS vào trang
            self.driver.execute_script(f"""
                var style = document.createElement('style');
                style.innerHTML = `{hide_css}`;
                document.head.appendChild(style);
            """)
            self.logger.info("Đã ẩn các phần tử thành công")
        except JavascriptException as e:
            self.logger.error(f"Lỗi khi ẩn phần tử: {str(e)}")
    
    def highlight_keywords(self, keywords: list):
        """
        Tô sáng các từ khóa trong nội dung
        
        Tham số:
            keywords: Danh sách từ khóa cần highlight
        """
        if not keywords:
            self.logger.info("Không có từ khóa cần highlight")
            return
        
        self.logger.info(f"Đang highlight {len(keywords)} từ khóa...")
        
        # Lấy màu từ config
        bg_color = self.config.get('background_color', '#FFFF00')
        text_color = self.config.get('text_color', '#000000')
        
        # JavaScript để highlight từ khóa
        highlight_script = """
        function highlightKeywords(keywords, bgColor, textColor) {
            // Hàm đệ quy để duyệt qua tất cả text nodes
            function walkTextNodes(node) {
                if (node.nodeType === 3) { // Text node
                    return [node];
                }
                
                var textNodes = [];
                for (var i = 0; i < node.childNodes.length; i++) {
                    textNodes = textNodes.concat(walkTextNodes(node.childNodes[i]));
                }
                return textNodes;
            }
            
            // Lấy tất cả text nodes trong body
            var textNodes = walkTextNodes(document.body);
            
            keywords.forEach(function(keyword) {
                var regex = new RegExp('(' + keyword + ')', 'gi');

                textNodes.forEach(function(node) {
                    if (node.nodeValue && regex.test(node.nodeValue)) {
                        var span = document.createElement('span');
                        span.innerHTML = node.nodeValue.replace(regex,
                            '<mark style="background-color: ' + bgColor + '; color: ' + textColor + ';">$1</mark>'
                        );
                        node.parentNode.replaceChild(span, node);
                    }
                });
            });
        }
        
        highlightKeywords(arguments[0], arguments[1], arguments[2]);
        """
        
        try:
            self.driver.execute_script(highlight_script, keywords, bg_color, text_color)
            self.logger.info(f"Đã highlight thành công {len(keywords)} từ khóa")
        except JavascriptException as e:
            self.logger.error(f"Lỗi khi highlight từ khóa: {str(e)}")

    def highlight_target_comment(self, comment_element):
        """
        Vẽ khung nhạt để làm nổi bật bình luận mục tiêu trong ảnh chụp.

        Tham số:
            comment_element: WebElement của comment cần highlight
        """
        if not comment_element:
            self.logger.warning("Không có comment element để highlight")
            return

        target_config = self.config.get('target_comment', {})
        border_color = target_config.get('border_color', 'rgba(255, 255, 255, 0.95)')
        background_color = target_config.get('background_color', 'transparent')
        border_width = target_config.get('border_width', 2)
        border_radius = target_config.get('border_radius', 14)
        box_shadow = target_config.get('box_shadow', 'none')
        padding_x = target_config.get('padding_x', target_config.get('padding', 5))
        padding_y = target_config.get('padding_y', target_config.get('padding', 5))
        debug_style = target_config.get('debug', {})

        if debug_style.get('enabled', False):
            border_color = debug_style.get('border_color', 'rgba(255, 64, 64, 0.95)')
            background_color = debug_style.get('background_color', 'transparent')
            border_width = debug_style.get('border_width', max(border_width, 3))
            border_radius = debug_style.get('border_radius', border_radius)
            box_shadow = debug_style.get('box_shadow', 'none')
            padding_x = debug_style.get('padding_x', debug_style.get('padding', padding_x))
            padding_y = debug_style.get('padding_y', debug_style.get('padding', padding_y))

        script = """
        var el = arguments[0];
        var borderColor = arguments[1];
        var backgroundColor = arguments[2];
        var borderWidth = arguments[3];
        var borderRadius = arguments[4];
        var boxShadow = arguments[5];
        var paddingX = arguments[6];
        var paddingY = arguments[7];
        var radiusOffset = Math.max(0, paddingX, paddingY);

        function readNumberAttr(node, name) {
            var raw = node.getAttribute(name);
            if (raw === null || raw === undefined || raw === '') return null;
            var value = parseFloat(raw);
            return Number.isFinite(value) ? value : null;
        }

        function applyAxisPadding(startValue, endValue, maxSize, paddingValue) {
            var start = startValue;
            var end = endValue;
            if (paddingValue >= 0) {
                start = startValue - paddingValue;
                end = endValue + paddingValue;
            } else {
                start = startValue + Math.abs(paddingValue);
                end = endValue - Math.abs(paddingValue);
            }
            start = Math.max(0, start);
            end = Math.min(maxSize, end);
            if (end <= start) {
                return { start: startValue, end: endValue };
            }
            return { start: start, end: end };
        }

        el.setAttribute('data-fb-target-comment', 'true');
        el.style.position = window.getComputedStyle(el).position === 'static' ? 'relative' : el.style.position;
        el.style.boxSizing = 'border-box';
        el.style.backgroundColor = backgroundColor;
        el.style.boxShadow = 'none';
        el.style.scrollMarginTop = '120px';
        el.style.scrollMarginBottom = '120px';

        var existing = el.querySelectorAll('[data-fb-target-comment-overlay="true"]');
        for (var i = 0; i < existing.length; i++) {
            existing[i].remove();
        }

        var overlay = document.createElement('div');
        overlay.setAttribute('data-fb-target-comment-overlay', 'true');
        overlay.style.position = 'absolute';
        overlay.style.pointerEvents = 'none';
        overlay.style.boxSizing = 'border-box';
        overlay.style.border = borderWidth + 'px solid ' + borderColor;
        overlay.style.backgroundColor = 'transparent';
        overlay.style.boxShadow = boxShadow;
        overlay.style.zIndex = '2147483647';

        var focusTop = readNumberAttr(el, 'data-fb-target-focus-top');
        var focusRight = readNumberAttr(el, 'data-fb-target-focus-right');
        var focusBottom = readNumberAttr(el, 'data-fb-target-focus-bottom');
        var focusLeft = readNumberAttr(el, 'data-fb-target-focus-left');

        if (
            focusTop !== null &&
            focusRight !== null &&
            focusBottom !== null &&
            focusLeft !== null &&
            focusRight > focusLeft &&
            focusBottom > focusTop
        ) {
            var widthBounds = applyAxisPadding(focusLeft, focusRight, el.clientWidth || el.offsetWidth || focusRight, paddingX);
            var heightBounds = applyAxisPadding(focusTop, focusBottom, el.clientHeight || el.offsetHeight || focusBottom, paddingY);
            overlay.style.top = heightBounds.start + 'px';
            overlay.style.left = widthBounds.start + 'px';
            overlay.style.width = Math.max(1, widthBounds.end - widthBounds.start) + 'px';
            overlay.style.height = Math.max(1, heightBounds.end - heightBounds.start) + 'px';
            overlay.style.borderRadius = borderRadius + 'px';
        } else {
            overlay.style.top = (-paddingY) + 'px';
            overlay.style.right = (-paddingX) + 'px';
            overlay.style.bottom = (-paddingY) + 'px';
            overlay.style.left = (-paddingX) + 'px';
            overlay.style.borderRadius = (borderRadius + radiusOffset) + 'px';
        }

        el.appendChild(overlay);
        """

        try:
            self.driver.execute_script(
                script,
                comment_element,
                border_color,
                background_color,
                border_width,
                border_radius,
                box_shadow,
                padding_x,
                padding_y
            )
            self.logger.info("Đã highlight comment mục tiêu bằng khung nhạt")
        except JavascriptException as e:
            self.logger.error(f"Lỗi khi highlight comment mục tiêu: {str(e)}")

    def highlight_target_comments(self, comment_elements):
        """
        Highlight nhiều comment mục tiêu.

        Tham số:
            comment_elements: Iterable các WebElement
        """
        count = 0
        for element in comment_elements or []:
            if not element:
                continue
            self.highlight_target_comment(element)
            count += 1

        if count > 0:
            self.logger.info("Đã áp dụng highlight cho %s comment mục tiêu", count)
    
    def adjust_viewport(self, width: int = None, height: int = None):
        """
        Điều chỉnh kích thước viewport
        
        Tham số:
            width: Chiều rộng (pixel)
            height: Chiều cao (pixel)
        """
        if width and height:
            self.logger.info(f"Điều chỉnh viewport: {width}x{height}")
            self.driver.set_window_size(width, height)
