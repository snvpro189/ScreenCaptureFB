"""
API chính của Facebook Screenshot Library
"""

import copy
import logging
import yaml
from typing import List, Optional
from urllib.parse import urlparse

from .browser_manager import BrowserManager
from .url_parser import URLParser
from .content_collector import ContentCollector
from .ui_processor import UIProcessor
from .screenshot_capture import ScreenshotCapture
from .path_manager import PathManager
from .session_artifacts import SessionBootstrapper
from .utils import setup_logger, validate_url


class FacebookScreenshot:
    """
    Class chính để chụp ảnh màn hình Facebook
    """
    
    def __init__(self, profile_path: Optional[str] = None, config_file: str = "config.yaml"):
        """
        Khởi tạo FacebookScreenshot
        
        Tham số:
            profile_path: Đường dẫn profile Chrome đã đăng nhập Facebook.
                Nếu để None, sẽ thử lấy từ browser.profile_path trong config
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
        
        # Lưu profile path, ưu tiên tham số truyền vào
        browser_config = self.config.get('browser', {})
        self.profile_path = profile_path or browser_config.get('profile_path')
        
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
                target_comment_id: str = None,
                target_comment_ids: list = None,
                highlight_target_comment = None,
                capture_target_comment_frames = None,
                output_dir: str = None,
                use_date_structure: bool = True) -> List[str]:
        """
        Chụp ảnh màn hình bài viết Facebook
        
        Tham số:
            url: URL bài viết Facebook
            include_comments: Có chụp bình luận không
            max_comments: Số bình luận chính tối đa (0 = tất cả)
            show_address_bar: Hiển thị thanh địa chỉ trình duyệt
            highlight_keywords: Danh sách từ khóa cần tô sáng
            target_comment_id: ID bình luận mục tiêu cần làm nổi bật
            target_comment_ids: Danh sách ID bình luận mục tiêu cần làm nổi bật
            highlight_target_comment: Vẽ khung nhạt quanh bình luận mục tiêu.
                Nếu để None, sẽ tự bật khi có target comment
            capture_target_comment_frames: Chỉ chụp các khung chứa comment mục tiêu.
                Nếu để None, sẽ tự bật khi có target comment
            output_dir: Đường dẫn tùy chỉnh (None = tự động)
            use_date_structure: Dùng cấu trúc năm/tháng/ngày
        
        Trả về:
            Danh sách đường dẫn các file ảnh đã chụp
        """
        self.logger.info(f"Bắt đầu chụp URL: {url}")
        
        # Kiểm tra URL hợp lệ
        if not validate_url(url):
            raise ValueError(f"URL không hợp lệ: {url}")

        if not self.profile_path and not self._can_run_without_profile():
            raise ValueError(
                "Thiếu profile_path. Hãy truyền vào FacebookScreenshot(profile_path=...), "
                "cấu hình browser.profile_path, hoặc bật browser/session cho fresh session kèm cookies."
            )
        
        try:
            runtime_config = self._build_runtime_config(max_comments)

            # Bước 1: Khởi động trình duyệt
            self.logger.info("BƯỚC 1: Khởi động trình duyệt")
            browser_config = runtime_config.get('browser', {})
            session_config = runtime_config.get('session', {})
            defer_auth_until_required = self._should_defer_auth_until_required(session_config)
            startup_session_config = self._build_startup_session_config(
                session_config,
                defer_auth_until_required=defer_auth_until_required
            )
            startup_profile_path = None if defer_auth_until_required else self.profile_path
            self.browser_manager = BrowserManager(startup_profile_path, browser_config, startup_session_config)
            self.driver = self.browser_manager.start(show_address_bar)
            
            # Bước 2: Phân tích URL
            self.logger.info("BƯỚC 2: Phân tích URL")
            url_parser = URLParser()
            url_info = url_parser.parse(url)
            effective_target_comment_ids = self._collect_target_comment_ids(
                target_comment_id=target_comment_id,
                target_comment_ids=target_comment_ids,
                url_info=url_info,
            )
            should_include_comments = include_comments or bool(effective_target_comment_ids)
            should_highlight_target_comment = (
                bool(effective_target_comment_ids)
                if highlight_target_comment is None
                else bool(highlight_target_comment)
            )
            target_capture_only = (
                bool(effective_target_comment_ids)
                if capture_target_comment_frames is None
                else bool(capture_target_comment_frames)
            )

            # Bước 2.5: Bootstrap fresh session bằng cookies (nếu có)
            self.logger.info("BƯỚC 2.5: Bootstrap session")
            collector = None
            if not defer_auth_until_required:
                session_bootstrapper = SessionBootstrapper(self.driver, session_config)
                session_bootstrapper.apply_cookies(url_info['normalized_url'])

            # Bước 3: Tải trang và lazy load ảnh
            self.logger.info("BƯỚC 3: Tải trang và lazy load ảnh")
            collector = ContentCollector(self.driver, runtime_config)
            collector.load_page(url_info['normalized_url'])

            if defer_auth_until_required:
                collector = self._recover_authenticated_access_if_needed(
                    collector=collector,
                    target_url=url_info['normalized_url'],
                    runtime_config=runtime_config,
                    browser_config=browser_config,
                    session_config=session_config,
                    show_address_bar=show_address_bar,
                )

            collector.scroll_to_load_content(
                preserve_current_position=bool(effective_target_comment_ids)
            )
            collector.wait_for_images()

            # Bước 4: Xử lý giao diện + set comment filter
            self.logger.info("BƯỚC 4: Xử lý giao diện")
            highlight_config = runtime_config.get('highlight', {})
            ui_processor = UIProcessor(self.driver, highlight_config)
            ui_processor.hide_unnecessary_elements()

            if highlight_keywords:
                ui_processor.highlight_keywords(highlight_keywords)

            target_comment_elements = {}

            if should_include_comments:
                collector.set_comment_filter()

            if effective_target_comment_ids:
                target_comment_elements = collector.focus_target_comments(effective_target_comment_ids)
                if should_highlight_target_comment and target_comment_elements:
                    ui_processor.highlight_target_comments(target_comment_elements.values())

            # Bước 5: Tạo đường dẫn lưu file
            self.logger.info("BƯỚC 5: Tạo đường dẫn lưu file")
            output_config = runtime_config.get('output', {})
            base_dir = output_config.get('base_dir', 'screenshots')
            path_manager = PathManager(base_dir)
            save_path = path_manager.create_output_path(
                url_info['folder_name'],
                use_date_structure,
                output_dir
            )

            # Bước 6: Chụp màn hình (vừa cuộn vừa chụp + load comment)
            self.logger.info("BƯỚC 6: Chụp màn hình")
            capturer = ScreenshotCapture(self.driver, runtime_config, show_address_bar, should_include_comments)
            prefix = output_config.get('prefix', '')
            captured_files = capturer.capture_full_page(
                save_path,
                prefix,
                target_elements=target_comment_elements,
                target_capture_only=target_capture_only and bool(target_comment_elements)
            )
            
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

    def _build_runtime_config(self, max_comments: int) -> dict:
        """
        Tạo bản sao config cho lần capture hiện tại.

        `max_comments` được giữ để tương thích ngược với API cũ và sẽ
        được map sang `comments.max_main_comments`.
        """
        runtime_config = copy.deepcopy(self.config)

        if max_comments > 0:
            comments_config = runtime_config.setdefault('comments', {})
            comments_config['max_main_comments'] = max_comments
            self.logger.info(
                "Áp dụng max_comments=%s cho comments.max_main_comments trong lần chạy này",
                max_comments
            )

        browser_config = runtime_config.setdefault('browser', {})
        session_config = runtime_config.setdefault('session', {})
        if 'fresh_session' in browser_config and 'fresh_session' not in session_config:
            session_config['fresh_session'] = browser_config.get('fresh_session')

        return runtime_config

    def _should_defer_auth_until_required(self, session_config: dict) -> bool:
        """
        Chỉ thử truy cập ẩn danh trước nếu config bật rõ ràng.
        """
        return bool((session_config or {}).get('defer_auth_until_required', False))

    def _build_startup_session_config(self, session_config: dict,
                                      defer_auth_until_required: bool = False) -> dict:
        """
        Tạo session config dùng cho lúc start browser.

        Khi defer auth, browser khởi động anonymous trước nên tạm tắt cookie bootstrap.
        """
        startup_config = copy.deepcopy(session_config or {})
        if not defer_auth_until_required:
            return startup_config

        startup_config['fresh_session'] = True
        cookies_config = copy.deepcopy(startup_config.get('cookies', {}))
        if cookies_config:
            cookies_config['enabled'] = False
            startup_config['cookies'] = cookies_config

        return startup_config

    def _recover_authenticated_access_if_needed(self, collector: ContentCollector,
                                                target_url: str,
                                                runtime_config: dict,
                                                browser_config: dict,
                                                session_config: dict,
                                                show_address_bar: bool) -> ContentCollector:
        """
        Nếu trang rơi vào login wall thì mới dùng cookies hoặc profile để xác thực.
        """
        if not self._page_requires_login():
            self.logger.info("Trang hiện tại truy cập được mà không cần đăng nhập")
            return collector

        self.logger.info(
            "Phát hiện login wall/redirect. Bắt đầu fallback xác thực bằng cookies hoặc profile"
        )

        if self._has_cookie_bootstrap(session_config):
            session_bootstrapper = SessionBootstrapper(self.driver, session_config)
            applied = session_bootstrapper.apply_cookies(target_url)
            if applied > 0:
                collector = ContentCollector(self.driver, runtime_config)
                collector.load_page(target_url)
                if not self._page_requires_login():
                    self.logger.info("Đã vượt login wall bằng cookies fallback")
                    return collector
                self.logger.warning("Đã inject cookies nhưng trang vẫn yêu cầu đăng nhập")

        if self.profile_path:
            self.logger.info("Fallback sang Chrome profile đã đăng nhập")
            self._restart_browser_with_profile(
                browser_config=browser_config,
                session_config=session_config,
                show_address_bar=show_address_bar
            )
            collector = ContentCollector(self.driver, runtime_config)
            collector.load_page(target_url)
            if not self._page_requires_login():
                self.logger.info("Đã vượt login wall bằng profile đã đăng nhập")
                return collector
            self.logger.warning("Đã restart bằng profile nhưng trang vẫn yêu cầu đăng nhập")

        raise RuntimeError(
            "Trang yêu cầu đăng nhập nhưng fallback xác thực không thành công. "
            "Hãy kiểm tra cookies hoặc profile Facebook."
        )

    def _restart_browser_with_profile(self, browser_config: dict, session_config: dict,
                                      show_address_bar: bool):
        """
        Đóng browser anonymous và khởi động lại bằng profile đã đăng nhập.
        """
        if self.browser_manager:
            self.browser_manager.stop()

        self.browser_manager = BrowserManager(self.profile_path, browser_config, session_config)
        self.driver = self.browser_manager.start(show_address_bar)

    def _has_cookie_bootstrap(self, session_config: dict) -> bool:
        """
        True nếu config hiện có nguồn cookies hợp lệ để thử fallback.
        """
        cookies_config = (session_config or {}).get('cookies', {})
        return bool(cookies_config.get('enabled') or cookies_config.get('values'))

    def _page_requires_login(self) -> bool:
        """
        Nhận diện nhanh login wall hoặc redirect sang trang đăng nhập Facebook.
        """
        current_url = str(getattr(self.driver, "current_url", "") or "")
        parsed = urlparse(current_url)
        path = (parsed.path or "").lower()

        login_paths = (
            "/login",
            "/checkpoint",
            "/recover",
            "/device-based",
            "/login.php",
        )
        if any(fragment in path for fragment in login_paths):
            return True

        try:
            result = self.driver.execute_script("""
                var loginSelectors = [
                    'input[name="email"]',
                    'input[name="pass"]',
                    'form[action*="/login"]',
                    '#loginform',
                    '[data-testid="royal_login_form"]'
                ];

                var hasLoginForm = false;
                for (var i = 0; i < loginSelectors.length; i++) {
                    if (document.querySelector(loginSelectors[i])) {
                        hasLoginForm = true;
                        break;
                    }
                }

                var bodyText = (document.body && document.body.innerText || '')
                    .replace(/\\s+/g, ' ')
                    .toLowerCase();
                var hasVisibleContent = !!(
                    document.querySelector('div[role="article"]') ||
                    document.querySelector('a[href*="comment_id"]') ||
                    document.querySelector('a[href*="reply_comment_id"]') ||
                    document.querySelector('[role="main"] img')
                );
                var hasLoginPromptText = (
                    bodyText.indexOf('log in') !== -1 ||
                    bodyText.indexOf('log into facebook') !== -1 ||
                    bodyText.indexOf('đăng nhập') !== -1 ||
                    bodyText.indexOf('see more on facebook') !== -1 ||
                    bodyText.indexOf('xem thêm trên facebook') !== -1
                );

                return {
                    hasLoginForm: hasLoginForm,
                    hasVisibleContent: hasVisibleContent,
                    hasLoginPromptText: hasLoginPromptText
                };
            """)
            if not isinstance(result, dict):
                return bool(result)

            if result.get("hasVisibleContent"):
                return False

            return bool(result.get("hasLoginForm") or result.get("hasLoginPromptText"))
        except Exception:
            return False

    def _collect_target_comment_ids(self, target_comment_id: str = None,
                                    target_comment_ids: list = None,
                                    url_info: dict = None) -> list:
        """
        Gom comment IDs từ tham số trực tiếp và URL.
        """
        collected = []

        if target_comment_id:
            collected.append(str(target_comment_id))

        for comment_id in (target_comment_ids or []):
            if comment_id:
                collected.append(str(comment_id))

        if url_info:
            for comment_id in url_info.get('target_comment_ids', []):
                if comment_id:
                    collected.append(str(comment_id))

        deduped = []
        seen = set()
        for comment_id in collected:
            if comment_id in seen:
                continue
            seen.add(comment_id)
            deduped.append(comment_id)

        return deduped

    def _can_run_without_profile(self) -> bool:
        """Cho phép bỏ profile nếu có fresh session hoặc cookies bootstrap."""
        browser_config = self.config.get('browser', {})
        session_config = self.config.get('session', {})
        cookies_config = session_config.get('cookies', {})

        return bool(
            browser_config.get('fresh_session') or
            session_config.get('fresh_session') or
            cookies_config.get('enabled')
        )
    
    def __enter__(self):
        """Context manager entry"""
        return self
    
    def __exit__(self, exc_type, exc_val, exc_tb):
        """Context manager exit"""
        if self.browser_manager:
            self.browser_manager.stop()
