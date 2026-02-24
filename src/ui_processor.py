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
