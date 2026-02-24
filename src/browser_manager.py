"""
Module quản lý trình duyệt Selenium
"""

from selenium import webdriver
from selenium.webdriver.chrome.service import Service as ChromeService
from selenium.webdriver.chrome.options import Options as ChromeOptions
from webdriver_manager.chrome import ChromeDriverManager
from pathlib import Path
import logging
import time

from .utils.process_killer import ProcessKiller


class BrowserManager:
    """
    Quản lý khởi tạo và cấu hình trình duyệt
    """
    
    def __init__(self, profile_path: str, config: dict = None):
        """
        Khởi tạo BrowserManager
        
        Tham số:
            profile_path: Đường dẫn đến profile Chrome đã đăng nhập Facebook
            config: Dictionary cấu hình trình duyệt
        """
        self.profile_path = profile_path
        self.config = config or {}
        self.driver = None
        self.logger = logging.getLogger("FacebookScreenshot.BrowserManager")
        self.process_killer = ProcessKiller()
    
    def start(self, show_address_bar: bool = True) -> webdriver.Chrome:
        """
        Khởi động trình duyệt với cấu hình
        
        Tham số:
            show_address_bar: Hiển thị thanh địa chỉ hay không
        
        Trả về:
            WebDriver instance
        """
        self.logger.info("Đang khởi động trình duyệt...")
        
        # Lấy đường dẫn Chrome binary từ config
        chrome_binary = self.config.get('chrome_binary', '')
        kill_existing = self.config.get('kill_existing_chrome', True)
        
        # BƯỚC 1: Kill các tiến trình Chrome ma trước khi khởi động (nếu được bật)
        if kill_existing and chrome_binary:
            self.logger.info("Đang kiểm tra và kill các tiến trình Chrome ma...")
            self.process_killer.kill_chrome_processes(chrome_binary)
            time.sleep(2)  # Đợi tiến trình đóng hoàn toàn
        
        # BƯỚC 2: Cấu hình Chrome options
        options = ChromeOptions()
        
        # Thiết lập đường dẫn Chrome binary (nếu có)
        if chrome_binary:
            chrome_binary_path = Path(chrome_binary).resolve()
            if chrome_binary_path.exists():
                options.binary_location = str(chrome_binary_path)
                self.logger.info(f"Sử dụng Chrome tại: {chrome_binary_path}")
            else:
                self.logger.warning(f"Không tìm thấy Chrome tại: {chrome_binary_path}, sẽ dùng Chrome mặc định")
        
        # Tải profile người dùng
        if self.profile_path:
            profile_path = Path(self.profile_path).resolve()
            options.add_argument(f"user-data-dir={profile_path}")
            self.logger.info(f"Đã tải profile: {profile_path}")
        
        # Cấu hình kích thước cửa sổ
        window_size = self.config.get('window_size', [1920, 1080])
        options.add_argument(f"--window-size={window_size[0]},{window_size[1]}")
        
        # Tắt thanh địa chỉ nếu cần (sử dụng kiosk mode)
        if not show_address_bar:
            options.add_argument("--kiosk")
            self.logger.info("Chế độ: Không hiển thị thanh địa chỉ")
        else:
            self.logger.info("Chế độ: Hiển thị thanh địa chỉ")
        
        # Các tùy chọn khác để tránh phát hiện bot
        options.add_argument("--disable-blink-features=AutomationControlled")
        options.add_experimental_option("excludeSwitches", ["enable-automation"])
        options.add_experimental_option('useAutomationExtension', False)
        
        # Tắt thông báo
        options.add_argument("--disable-notifications")
        
        # Headless mode (nếu cấu hình)
        if self.config.get('headless', False):
            options.add_argument("--headless=new")
            self.logger.info("Chế độ: Headless (chạy ẩn)")
        
        # Khởi tạo driver
        try:
            # Kiểm tra xem có chỉ định chromedriver_path không
            chromedriver_path = self.config.get('chromedriver_path', '')
            
            if chromedriver_path and Path(chromedriver_path).exists():
                # Sử dụng chromedriver được chỉ định
                service = ChromeService(executable_path=chromedriver_path)
                self.logger.info(f"Sử dụng ChromeDriver tại: {chromedriver_path}")
            else:
                # Tự động tải chromedriver phù hợp
                service = ChromeService(ChromeDriverManager().install())
                self.logger.info("Sử dụng ChromeDriver tự động (webdriver-manager)")
            
            self.driver = webdriver.Chrome(service=service, options=options)
            
            # Ẩn dấu hiệu automation
            self.driver.execute_script(
                "Object.defineProperty(navigator, 'webdriver', {get: () => undefined})"
            )
            
            self.logger.info("Trình duyệt đã khởi động thành công")
            return self.driver
            
        except Exception as e:
            self.logger.error(f"Lỗi khi khởi động trình duyệt: {str(e)}")
            raise
    
    def stop(self):
        """
        Đóng trình duyệt
        """
        if self.driver:
            try:
                self.driver.quit()
                self.logger.info("Đã đóng trình duyệt")
            except Exception as e:
                self.logger.error(f"Lỗi khi đóng trình duyệt: {str(e)}")
    
    def get_driver(self) -> webdriver.Chrome:
        """
        Lấy WebDriver instance
        
        Trả về:
            WebDriver instance hoặc None
        """
        return self.driver
