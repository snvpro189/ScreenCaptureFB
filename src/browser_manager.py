"""
Module quản lý trình duyệt Selenium
"""

import contextlib
import logging
import os
from pathlib import Path
import re
import subprocess
import time

from selenium import webdriver
from selenium.webdriver.chrome.service import Service as ChromeService
from selenium.webdriver.chrome.options import Options as ChromeOptions

from .session_artifacts import SessionArtifactLoader
from .utils.process_killer import ProcessKiller


class BrowserManager:
    """
    Quản lý khởi tạo và cấu hình trình duyệt
    """
    
    def __init__(self, profile_path: str, config: dict = None, session_config: dict = None):
        """
        Khởi tạo BrowserManager
        
        Tham số:
            profile_path: Đường dẫn đến profile Chrome đã đăng nhập Facebook
            config: Dictionary cấu hình trình duyệt
            session_config: Dictionary cấu hình cookies/user-agent/fresh session
        """
        self.profile_path = profile_path
        self.config = config or {}
        self.session_config = session_config or {}
        self.driver = None
        self.service_pid = None
        self.logger = logging.getLogger("FacebookScreenshot.BrowserManager")
        self.process_killer = ProcessKiller()
        self.session_loader = SessionArtifactLoader(self.session_config)
    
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
        cleanup_existing = self._should_cleanup_existing_sessions()
        
        # BƯỚC 1: Chỉ dọn các phiên WebDriver cũ do tool tạo ra (nếu được bật)
        if cleanup_existing:
            self.logger.info("Đang dọn các phiên WebDriver cũ do tool tạo ra...")
            cleaned = self.process_killer.cleanup_registered_processes()
            if cleaned > 0:
                time.sleep(1)
        
        # BƯỚC 2: Cấu hình Chrome options
        options = ChromeOptions()
        user_agent = self.session_loader.load_user_agent()
        
        # Thiết lập đường dẫn Chrome binary (nếu có)
        if chrome_binary:
            chrome_binary_path = Path(chrome_binary).resolve()
            if chrome_binary_path.exists():
                options.binary_location = str(chrome_binary_path)
                self.logger.info(f"Sử dụng Chrome tại: {chrome_binary_path}")
            else:
                self.logger.warning(f"Không tìm thấy Chrome tại: {chrome_binary_path}, sẽ dùng Chrome mặc định")
        
        # Tải profile người dùng
        resolved_profile_path = self._resolve_profile_path()
        if resolved_profile_path:
            profile_path = Path(resolved_profile_path).resolve()
            options.add_argument(f"user-data-dir={profile_path}")
            self.logger.info(f"Đã tải profile: {profile_path}")
        elif self._use_fresh_session():
            self.logger.info("Chế độ: Fresh session, không dùng profile Chrome sẵn có")
        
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

        if user_agent:
            options.add_argument(f"--user-agent={user_agent}")
            self.logger.info("Đã áp dụng User-Agent từ cấu hình session")
        
        # Headless mode (nếu cấu hình)
        if self.config.get('headless', False):
            options.add_argument("--headless=new")
            self.logger.info("Chế độ: Headless (chạy ẩn)")
        
        # Khởi tạo driver
        try:
            chromedriver_path = self.config.get('chromedriver_path', '')
            service = self._build_service(chromedriver_path, chrome_binary)

            if service is not None:
                self.driver = webdriver.Chrome(service=service, options=options)
                self._register_spawned_service(service)
            else:
                with self._temporarily_cleared_proxy_env():
                    self.driver = webdriver.Chrome(options=options)
                self._register_spawned_service(getattr(self.driver, "service", None))
                self.logger.info("Sử dụng Selenium Manager để tự tìm ChromeDriver phù hợp")

            self._apply_runtime_user_agent_override(user_agent)
             
            # Ẩn dấu hiệu automation
            self.driver.execute_script(
                "Object.defineProperty(navigator, 'webdriver', {get: () => undefined})"
            )
            
            self.logger.info("Trình duyệt đã khởi động thành công")
            return self.driver
            
        except Exception as e:
            if service is not None:
                self._cleanup_failed_start(service)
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
            finally:
                self.driver = None

        if self.service_pid:
            self.process_killer.cleanup_registered_processes([self.service_pid])
            self.process_killer.unregister_process(self.service_pid)
            self.service_pid = None
    
    def get_driver(self) -> webdriver.Chrome:
        """
        Lấy WebDriver instance
        
        Trả về:
            WebDriver instance hoặc None
        """
        return self.driver

    def _should_cleanup_existing_sessions(self) -> bool:
        """
        Chỉ dọn các phiên WebDriver cũ do chính tool tạo ra.
        """
        if 'cleanup_existing_sessions' in self.config:
            return bool(self.config.get('cleanup_existing_sessions'))

        if 'kill_existing_chrome' in self.config:
            self.logger.warning(
                "Cấu hình 'kill_existing_chrome' đã deprecated. "
                "Vui lòng dùng 'cleanup_existing_sessions'."
            )
            return bool(self.config.get('kill_existing_chrome'))

        return False

    def _register_spawned_service(self, service):
        """Đăng ký chromedriver/msedgedriver để cleanup an toàn nếu bị orphan."""
        process = getattr(service, "process", None)
        pid = getattr(process, "pid", None)

        if pid:
            self.service_pid = pid
            self.process_killer.register_process(pid)
            self.logger.debug("Đã đăng ký WebDriver service PID: %s", pid)

    def _cleanup_failed_start(self, service):
        """Dọn service nếu trình duyệt khởi động lỗi giữa chừng."""
        process = getattr(service, "process", None)
        pid = getattr(process, "pid", None)

        if pid:
            self.process_killer.register_process(pid)
            self.process_killer.cleanup_registered_processes([pid])

    def _build_service(self, chromedriver_path: str, chrome_binary: str):
        resolved_driver = self._resolve_compatible_chromedriver(
            configured_driver=chromedriver_path,
            chrome_binary=chrome_binary,
        )
        if not resolved_driver:
            return None

        return ChromeService(executable_path=resolved_driver)

    def _resolve_compatible_chromedriver(self, configured_driver: str, chrome_binary: str) -> str:
        candidates = []
        if configured_driver:
            candidates.append((Path(configured_driver), "cấu hình"))

        local_chromedriver = Path(__file__).resolve().parents[1] / "chromedriver" / "chromedriver.exe"
        candidates.append((local_chromedriver, "repo"))

        browser_binary = self._resolve_chrome_binary(chrome_binary)
        browser_major = self._detect_browser_major_version(browser_binary)

        for driver_path, source in candidates:
            if not driver_path.exists():
                continue

            driver_major = self._detect_chromedriver_major_version(driver_path)
            if browser_major and driver_major and driver_major != browser_major:
                self.logger.warning(
                    "Bỏ qua ChromeDriver %s tại %s vì lệch major version browser=%s driver=%s",
                    source,
                    driver_path,
                    browser_major,
                    driver_major,
                )
                continue

            self.logger.info("Sử dụng ChromeDriver từ %s: %s", source, driver_path)
            return str(driver_path)

        return ""

    def _resolve_chrome_binary(self, chrome_binary: str) -> str:
        if chrome_binary:
            candidate = Path(chrome_binary).resolve()
            if candidate.exists():
                return str(candidate)

        default_candidates = [
            Path(r"C:\Program Files\Google\Chrome\Application\chrome.exe"),
            Path(r"C:\Program Files (x86)\Google\Chrome\Application\chrome.exe"),
        ]
        for candidate in default_candidates:
            if candidate.exists():
                return str(candidate)

        return ""

    def _detect_browser_major_version(self, chrome_binary: str) -> int | None:
        windows_major = self._detect_windows_file_major_version(chrome_binary)
        if windows_major is not None:
            return windows_major
        return self._detect_binary_major_version(chrome_binary)

    def _detect_chromedriver_major_version(self, chromedriver_path: Path) -> int | None:
        return self._detect_binary_major_version(str(chromedriver_path))

    def _detect_windows_file_major_version(self, executable_path: str) -> int | None:
        if os.name != "nt" or not executable_path:
            return None

        escaped = str(executable_path).replace("'", "''")
        try:
            completed = subprocess.run(
                [
                    "powershell",
                    "-NoProfile",
                    "-Command",
                    f"(Get-Item -LiteralPath '{escaped}').VersionInfo.ProductVersion",
                ],
                capture_output=True,
                text=True,
                timeout=5,
                check=False,
            )
        except Exception:
            return None

        output = " ".join(
            part.strip()
            for part in [completed.stdout or "", completed.stderr or ""]
            if part and part.strip()
        )
        match = re.search(r"(\d+)\.", output)
        if not match:
            return None
        return int(match.group(1))

    def _detect_binary_major_version(self, executable_path: str) -> int | None:
        if not executable_path:
            return None

        try:
            completed = subprocess.run(
                [str(executable_path), "--version"],
                capture_output=True,
                text=True,
                timeout=5,
                check=False,
            )
        except Exception:
            return None

        output = " ".join(
            part.strip()
            for part in [completed.stdout or "", completed.stderr or ""]
            if part and part.strip()
        )
        match = re.search(r"(\d+)\.", output)
        if not match:
            return None
        major = int(match.group(1))
        if major >= 1000:
            return None
        return major

    @contextlib.contextmanager
    def _temporarily_cleared_proxy_env(self):
        proxy_keys = [
            "ALL_PROXY",
            "HTTP_PROXY",
            "HTTPS_PROXY",
            "GIT_HTTP_PROXY",
            "GIT_HTTPS_PROXY",
        ]
        backup = {}
        try:
            for key in proxy_keys:
                backup[key] = os.environ.get(key)
                if key in os.environ:
                    del os.environ[key]
            yield
        finally:
            for key, value in backup.items():
                if value is None:
                    os.environ.pop(key, None)
                else:
                    os.environ[key] = value

    def _use_fresh_session(self) -> bool:
        """True nếu cần bỏ profile và dùng session sạch."""
        return bool(self.session_config.get("fresh_session", False))

    def _resolve_profile_path(self):
        """Resolve profile path theo chế độ fresh session."""
        if self._use_fresh_session():
            return None
        return self.profile_path

    def _apply_runtime_user_agent_override(self, user_agent: str):
        """CDP override giúp đồng bộ User-Agent cho các request mới."""
        if not self.driver or not user_agent:
            return

        try:
            self.driver.execute_cdp_cmd("Network.enable", {})
            self.driver.execute_cdp_cmd(
                "Network.setUserAgentOverride",
                {"userAgent": user_agent}
            )
        except Exception as exc:
            self.logger.debug("Không thể override User-Agent qua CDP: %s", str(exc))
