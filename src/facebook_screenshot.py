"""
API chính của Facebook Screenshot Library
"""

import logging
import yaml
from pathlib import Path
from typing import List

from .browser_manager import BrowserManager
from .url_parser import URLParser
from .content_collector import ContentCollector
from .ui_processor import UIProcessor
from .screenshot_capture import ScreenshotCapture
from .path_manager import PathManager
from .utils import setup_logger, validate_url


class FacebookScreenshot:
    """
    Class chính để chụp ảnh màn hình Facebook
    """
    
    def __init__(self, profile_path: str, config_file: str = "config.yaml"):
        """
        Khởi tạo FacebookScreenshot
        
        Tham số:
            profile_path: Đường dẫn profile Chrome đã đăng nhập Facebook
            config_file: Đường dẫn file cấu hình YAML
        """
        # Tải cấu hình
        self.config = self._load_config(config_file)
        
        # Thiết lập logger
        log_config = self.config.get('logging', {})
        self.logger = setup_logger(
            level=log_config.get('level', 'INFO'),
            log_file=log_config.get('file'),
            console=log_config.get('console', True)
        )
        
        self.logger.info("=" * 60)
        self.logger.info("Khởi tạo Facebook Screenshot Library")
        self.logger.info("=" * 60)
        
        # Lưu profile path
        self.profile_path = profile_path
        
        # Khởi tạo các module
        self.browser_manager = None
        self.driver = None
    
    def _load_config(self, config_file: str) -> dict:
        """
        Tải file cấu hình YAML
        
        Tham số:
            config_file: Đường dẫn file cấu hình
        
        Trả về:
            Dictionary cấu hình
        """
        try:
            with open(config_file, 'r', encoding='utf-8') as f:
                config = yaml.safe_load(f)
                return config or {}
        except FileNotFoundError:
            print(f"Cảnh báo: Không tìm thấy file {config_file}, sử dụng cấu hình mặc định")
            return {}
        except Exception as e:
            print(f"Lỗi khi đọc file cấu hình: {str(e)}")
            return {}
    
    def capture(self, 
                url: str,
                include_comments: bool = False,
                max_comments: int = 0,
                show_address_bar: bool = True,
                highlight_keywords: list = None,
                output_dir: str = None,
                use_date_structure: bool = True) -> List[str]:
        """
        Chụp ảnh màn hình bài viết Facebook
        
        Tham số:
            url: URL bài viết Facebook
            include_comments: Có chụp bình luận không
            max_comments: Số bình luận tối đa (0 = tất cả)
            show_address_bar: Hiển thị thanh địa chỉ trình duyệt
            highlight_keywords: Danh sách từ khóa cần tô sáng
            output_dir: Đường dẫn tùy chỉnh (None = tự động)
            use_date_structure: Dùng cấu trúc năm/tháng/ngày
        
        Trả về:
            Danh sách đường dẫn các file ảnh đã chụp
        """
        self.logger.info(f"Bắt đầu chụp URL: {url}")
        
        # Kiểm tra URL hợp lệ
        if not validate_url(url):
            raise ValueError(f"URL không hợp lệ: {url}")
        
        try:
            # Bước 1: Khởi động trình duyệt
            self.logger.info("BƯỚC 1: Khởi động trình duyệt")
            browser_config = self.config.get('browser', {})
            self.browser_manager = BrowserManager(self.profile_path, browser_config)
            self.driver = self.browser_manager.start(show_address_bar)
            
            # Bước 2: Phân tích URL
            self.logger.info("BƯỚC 2: Phân tích URL")
            url_parser = URLParser()
            url_info = url_parser.parse(url)
            
            # Bước 3: Tải trang và lazy load ảnh
            self.logger.info("BƯỚC 3: Tải trang và lazy load ảnh")
            collector = ContentCollector(self.driver, self.config)
            collector.load_page(url_info['normalized_url'])
            collector.scroll_to_load_content()
            collector.wait_for_images()

            # Bước 4: Xử lý giao diện + set comment filter
            self.logger.info("BƯỚC 4: Xử lý giao diện")
            highlight_config = self.config.get('highlight', {})
            ui_processor = UIProcessor(self.driver, highlight_config)
            ui_processor.hide_unnecessary_elements()

            if highlight_keywords:
                ui_processor.highlight_keywords(highlight_keywords)

            if include_comments:
                collector.set_comment_filter()

            # Bước 5: Tạo đường dẫn lưu file
            self.logger.info("BƯỚC 5: Tạo đường dẫn lưu file")
            output_config = self.config.get('output', {})
            base_dir = output_config.get('base_dir', 'screenshots')
            path_manager = PathManager(base_dir)
            save_path = path_manager.create_output_path(
                url_info['folder_name'],
                use_date_structure,
                output_dir
            )

            # Bước 6: Chụp màn hình (vừa cuộn vừa chụp + load comment)
            self.logger.info("BƯỚC 6: Chụp màn hình")
            capturer = ScreenshotCapture(self.driver, self.config, show_address_bar, include_comments)
            prefix = output_config.get('prefix', '')
            captured_files = capturer.capture_full_page(save_path, prefix)
            
            self.logger.info("=" * 60)
            self.logger.info(f"HOÀN TẤT! Đã chụp {len(captured_files)} ảnh")
            self.logger.info(f"Lưu tại: {save_path}")
            self.logger.info("=" * 60)
            
            return captured_files
            
        except Exception as e:
            self.logger.error(f"Lỗi khi chụp ảnh: {str(e)}", exc_info=True)
            raise
        
        finally:
            # Đóng trình duyệt
            if self.browser_manager:
                self.browser_manager.stop()
    
    def __enter__(self):
        """Context manager entry"""
        return self
    
    def __exit__(self, exc_type, exc_val, exc_tb):
        """Context manager exit"""
        if self.browser_manager:
            self.browser_manager.stop()
