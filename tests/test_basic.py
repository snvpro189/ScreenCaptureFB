"""
Kiểm thử cơ bản cho Facebook Screenshot Library
"""

import json
import sqlite3
import unittest
from pathlib import Path
from unittest import mock

from social_news_screenshot import FacebookScreenshot as PublicFacebookScreenshot
from src.browser_manager import BrowserManager
from src.content_collector import ContentCollector
from src.facebook_dom_handler import FacebookDOMHandler
from src.facebook_screenshot import FacebookScreenshot
from src.path_manager import PathManager
from src.session_artifacts import SessionArtifactLoader, SessionBootstrapper
from src.screenshot_capture import ScreenshotCapture
from src.url_parser import URLParser
from src.utils.process_killer import ProcessKiller
from src.utils.validators import validate_url, sanitize_filename


class TestURLParser(unittest.TestCase):
    """Kiểm thử URLParser"""
    
    def setUp(self):
        self.parser = URLParser()
    
    def test_validate_facebook_url(self):
        """Kiểm tra URL Facebook hợp lệ"""
        valid_urls = [
            "https://www.facebook.com/permalink.php?story_fbid=123456",
            "https://m.facebook.com/story.php?story_fbid=123456",
            "https://facebook.com/posts/123456",
        ]
        
        for url in valid_urls:
            self.assertTrue(validate_url(url), f"URL nên hợp lệ: {url}")
    
    def test_invalid_url(self):
        """Kiểm tra URL không hợp lệ"""
        invalid_urls = [
            "https://twitter.com/status/123456",
            "not_a_url",
            "",
            None
        ]
        
        for url in invalid_urls:
            self.assertFalse(validate_url(url), f"URL nên không hợp lệ: {url}")
    
    def test_extract_post_id(self):
        """Kiểm tra trích xuất post ID"""
        url = "https://www.facebook.com/posts/123456789"
        result = self.parser.parse(url)
        self.assertEqual(result['post_id'], "123456789")

    def test_extract_target_comment_id_from_url(self):
        """Kiểm tra trích xuất comment_id/reply_comment_id từ URL."""
        url = (
            "https://www.facebook.com/permalink.php?story_fbid=123456&id=10"
            "&comment_id=555&reply_comment_id=999"
        )
        result = self.parser.parse(url)
        self.assertEqual(result['target_comment_id'], "999")
        self.assertEqual(result['parent_comment_id'], "555")


class TestPathManager(unittest.TestCase):
    """Kiểm thử PathManager"""
    
    def setUp(self):
        self.manager = PathManager("test_screenshots")
    
    def test_create_output_path_with_date(self):
        """Kiểm tra tạo đường dẫn với cấu trúc ngày"""
        path = self.manager.create_output_path("test_folder", use_date_structure=True)
        
        # Kiểm tra path có chứa năm/tháng/ngày
        parts = path.parts
        self.assertTrue(any(part.isdigit() and len(part) == 4 for part in parts))  # Năm
    
    def test_create_output_path_without_date(self):
        """Kiểm tra tạo đường dẫn không có cấu trúc ngày"""
        path = self.manager.create_output_path("test_folder", use_date_structure=False)
        
        # Kiểm tra path kết thúc bằng test_folder
        self.assertTrue(str(path).endswith("test_folder"))
    
    def test_custom_path(self):
        """Kiểm tra đường dẫn tùy chỉnh"""
        custom = str(Path("test_screenshots/custom_root"))
        path = self.manager.create_output_path("test_folder", custom_path=custom)
        
        self.assertTrue(str(path).startswith(custom))


class TestFacebookDOMHandler(unittest.TestCase):
    """Kiểm thử helper DOM cho target comment."""

    def test_find_target_comment_elements_uses_detail_payload(self):
        driver = mock.Mock()
        handler = FacebookDOMHandler(driver, {})
        fake_element = mock.Mock()

        with mock.patch.object(handler, "find_target_comment_details", return_value={
            "555": {"element": fake_element, "matched_href": "https://facebook.com/?comment_id=555"}
        }):
            result = handler.find_target_comment_elements(["555"])

        self.assertEqual(result, {"555": fake_element})

    def test_find_target_comment_details_ignores_login_href_wrappers(self):
        driver = mock.Mock()
        handler = FacebookDOMHandler(driver, {})

        fake_detail_payload = {}
        driver.execute_script.return_value = fake_detail_payload

        result = handler.find_target_comment_details(["1425097215974432"])

        self.assertEqual(result, fake_detail_payload)


class TestValidators(unittest.TestCase):
    """Kiểm thử các hàm validator"""
    
    def test_sanitize_filename(self):
        """Kiểm tra làm sạch tên file"""
        test_cases = [
            ("file<name>.txt", "filename.txt"),
            ("file:name", "filename"),
            ("file name", "file_name"),
        ]
        
        for input_name, expected in test_cases:
            result = sanitize_filename(input_name)
            self.assertEqual(result, expected)


class TestFacebookScreenshot(unittest.TestCase):
    """Kiểm thử API chính"""

    def test_public_package_reexports_main_api(self):
        """Public package phải export đúng FacebookScreenshot."""
        self.assertIs(PublicFacebookScreenshot, FacebookScreenshot)

    def test_profile_path_falls_back_to_config(self):
        """Ưu tiên dùng profile_path từ config khi constructor không truyền vào."""
        config = {
            "logging": {"console": False, "file": None},
            "browser": {"profile_path": "C:/ConfigProfile"},
        }

        with mock.patch.object(FacebookScreenshot, "_load_config", return_value=config):
            capturer = FacebookScreenshot()

        self.assertEqual(capturer.profile_path, "C:/ConfigProfile")

    def test_capture_maps_max_comments_to_runtime_config(self):
        """max_comments phải override comments.max_main_comments cho lần chạy hiện tại."""
        config = {
            "logging": {"console": False, "file": None},
            "browser": {},
            "comments": {"max_main_comments": 99},
            "highlight": {},
            "output": {"base_dir": "screenshots", "prefix": ""},
        }

        with mock.patch.object(FacebookScreenshot, "_load_config", return_value=config):
            capturer = FacebookScreenshot(profile_path="C:/Profile")

        fake_driver = mock.Mock()
        fake_browser_manager = mock.Mock()
        fake_browser_manager.start.return_value = fake_driver

        with mock.patch("src.facebook_screenshot.validate_url", return_value=True), \
             mock.patch("src.facebook_screenshot.BrowserManager", return_value=fake_browser_manager), \
             mock.patch("src.facebook_screenshot.SessionBootstrapper") as mock_bootstrapper_cls, \
             mock.patch("src.facebook_screenshot.URLParser") as mock_url_parser_cls, \
             mock.patch("src.facebook_screenshot.ContentCollector") as mock_collector_cls, \
             mock.patch("src.facebook_screenshot.UIProcessor") as mock_ui_processor_cls, \
             mock.patch("src.facebook_screenshot.PathManager") as mock_path_manager_cls, \
             mock.patch("src.facebook_screenshot.ScreenshotCapture") as mock_capture_cls:

            mock_url_parser_cls.return_value.parse.return_value = {
                "normalized_url": "https://www.facebook.com/posts/123",
                "folder_name": "post_123",
                "target_comment_id": None,
            }
            mock_path_manager_cls.return_value.create_output_path.return_value = Path("screenshots/post_123")
            mock_capture_cls.return_value.capture_full_page.return_value = ["001.png"]
            mock_bootstrapper_cls.return_value.apply_cookies.return_value = 0
            mock_collector_cls.return_value.focus_target_comment.return_value = None

            files = capturer.capture(
                url="https://www.facebook.com/posts/123",
                include_comments=True,
                max_comments=5,
            )

        runtime_config = mock_collector_cls.call_args.args[1]
        self.assertEqual(files, ["001.png"])
        self.assertEqual(runtime_config["comments"]["max_main_comments"], 5)
        self.assertEqual(capturer.config["comments"]["max_main_comments"], 99)
        mock_ui_processor_cls.return_value.highlight_target_comment.assert_not_called()

    def test_capture_can_run_without_profile_when_session_uses_cookies(self):
        """Không bắt buộc profile nếu có session bootstrap bằng cookies."""
        config = {
            "logging": {"console": False, "file": None},
            "browser": {},
            "session": {"cookies": {"enabled": True}},
        }

        with mock.patch.object(FacebookScreenshot, "_load_config", return_value=config):
            capturer = FacebookScreenshot()

        self.assertTrue(capturer._can_run_without_profile())

    def test_collect_target_comment_ids_deduplicates_sources(self):
        config = {
            "logging": {"console": False, "file": None},
            "browser": {},
        }

        with mock.patch.object(FacebookScreenshot, "_load_config", return_value=config):
            capturer = FacebookScreenshot(profile_path="C:/Profile")

        ids = capturer._collect_target_comment_ids(
            target_comment_id="111",
            target_comment_ids=["222", "111"],
            url_info={"target_comment_ids": ["333", "222"]},
        )

        self.assertEqual(ids, ["111", "222", "333"])

    def test_capture_auto_highlights_target_comment_from_url(self):
        """Nếu URL có comment_id, phải tự bật highlight comment mục tiêu."""
        config = {
            "logging": {"console": False, "file": None},
            "browser": {},
            "comments": {},
            "highlight": {"target_comment": {}},
            "output": {"base_dir": "screenshots", "prefix": ""},
        }

        with mock.patch.object(FacebookScreenshot, "_load_config", return_value=config):
            capturer = FacebookScreenshot(profile_path="C:/Profile")

        fake_driver = mock.Mock()
        fake_browser_manager = mock.Mock()
        fake_browser_manager.start.return_value = fake_driver
        fake_target_element = mock.Mock()
        target_elements = {"555": fake_target_element}

        with mock.patch("src.facebook_screenshot.validate_url", return_value=True), \
             mock.patch("src.facebook_screenshot.BrowserManager", return_value=fake_browser_manager), \
             mock.patch("src.facebook_screenshot.SessionBootstrapper") as mock_bootstrapper_cls, \
             mock.patch("src.facebook_screenshot.URLParser") as mock_url_parser_cls, \
             mock.patch("src.facebook_screenshot.ContentCollector") as mock_collector_cls, \
             mock.patch("src.facebook_screenshot.UIProcessor") as mock_ui_processor_cls, \
             mock.patch("src.facebook_screenshot.PathManager") as mock_path_manager_cls, \
             mock.patch("src.facebook_screenshot.ScreenshotCapture") as mock_capture_cls:

            mock_url_parser_cls.return_value.parse.return_value = {
                "normalized_url": "https://www.facebook.com/posts/123?comment_id=555",
                "folder_name": "post_123",
                "target_comment_ids": ["555"],
            }
            mock_collector_cls.return_value.focus_target_comments.return_value = target_elements
            mock_path_manager_cls.return_value.create_output_path.return_value = Path("screenshots/post_123")
            mock_capture_cls.return_value.capture_full_page.return_value = ["001.png"]
            mock_bootstrapper_cls.return_value.apply_cookies.return_value = 0

            capturer.capture(url="https://www.facebook.com/posts/123?comment_id=555")

        mock_collector_cls.return_value.set_comment_filter.assert_called_once()
        mock_collector_cls.return_value.focus_target_comments.assert_called_once_with(["555"])
        mock_collector_cls.return_value.scroll_to_load_content.assert_called_once_with(
            preserve_current_position=True
        )
        mock_ui_processor_cls.return_value.highlight_target_comments.assert_called_once()
        highlighted_values = list(mock_ui_processor_cls.return_value.highlight_target_comments.call_args.args[0])
        self.assertEqual(highlighted_values, [fake_target_element])
        self.assertTrue(mock_capture_cls.call_args.args[3])

    def test_build_startup_session_config_disables_cookie_bootstrap_when_deferred(self):
        config = {
            "logging": {"console": False, "file": None},
            "browser": {},
        }

        with mock.patch.object(FacebookScreenshot, "_load_config", return_value=config):
            capturer = FacebookScreenshot(profile_path="C:/Profile")

        startup_config = capturer._build_startup_session_config(
            {
                "cookies": {"enabled": True, "path": "cookies.json"},
                "user_agent": {"enabled": True},
            },
            defer_auth_until_required=True,
        )

        self.assertTrue(startup_config["fresh_session"])
        self.assertFalse(startup_config["cookies"]["enabled"])
        self.assertTrue(startup_config["user_agent"]["enabled"])

    def test_capture_deferred_auth_falls_back_to_cookies_after_login_detection(self):
        config = {
            "logging": {"console": False, "file": None},
            "browser": {},
            "session": {
                "defer_auth_until_required": True,
                "cookies": {"enabled": True, "path": "cookies.json"},
            },
            "comments": {},
            "highlight": {"target_comment": {}},
            "output": {"base_dir": "screenshots", "prefix": ""},
        }

        with mock.patch.object(FacebookScreenshot, "_load_config", return_value=config):
            capturer = FacebookScreenshot(profile_path="C:/Profile")

        anonymous_browser_manager = mock.Mock()
        anonymous_browser_manager.start.return_value = mock.Mock()
        collector = mock.Mock()

        with mock.patch("src.facebook_screenshot.validate_url", return_value=True), \
             mock.patch("src.facebook_screenshot.BrowserManager", return_value=anonymous_browser_manager) as mock_browser_manager_cls, \
             mock.patch("src.facebook_screenshot.SessionBootstrapper") as mock_bootstrapper_cls, \
             mock.patch("src.facebook_screenshot.URLParser") as mock_url_parser_cls, \
             mock.patch("src.facebook_screenshot.ContentCollector", return_value=collector) as mock_collector_cls, \
             mock.patch("src.facebook_screenshot.UIProcessor"), \
             mock.patch("src.facebook_screenshot.PathManager") as mock_path_manager_cls, \
             mock.patch("src.facebook_screenshot.ScreenshotCapture") as mock_capture_cls, \
             mock.patch.object(capturer, "_page_requires_login", side_effect=[True, False]):

            mock_url_parser_cls.return_value.parse.return_value = {
                "normalized_url": "https://www.facebook.com/posts/123?comment_id=555",
                "folder_name": "post_123",
                "target_comment_ids": ["555"],
            }
            mock_bootstrapper_cls.return_value.apply_cookies.return_value = 2
            collector.focus_target_comments.return_value = {"555": mock.Mock()}
            mock_path_manager_cls.return_value.create_output_path.return_value = Path("screenshots/post_123")
            mock_capture_cls.return_value.capture_full_page.return_value = ["001.png"]

            capturer.capture(url="https://www.facebook.com/posts/123?comment_id=555")

        self.assertIsNone(mock_browser_manager_cls.call_args_list[0].args[0])
        mock_bootstrapper_cls.return_value.apply_cookies.assert_called_once_with(
            "https://www.facebook.com/posts/123?comment_id=555"
        )
        self.assertEqual(collector.load_page.call_count, 2)

    def test_capture_deferred_auth_falls_back_to_profile_when_needed(self):
        config = {
            "logging": {"console": False, "file": None},
            "browser": {},
            "session": {
                "defer_auth_until_required": True,
                "cookies": {"enabled": False},
            },
            "comments": {},
            "highlight": {"target_comment": {}},
            "output": {"base_dir": "screenshots", "prefix": ""},
        }

        with mock.patch.object(FacebookScreenshot, "_load_config", return_value=config):
            capturer = FacebookScreenshot(profile_path="C:/Profile")

        anonymous_driver = mock.Mock()
        profile_driver = mock.Mock()
        anonymous_browser_manager = mock.Mock()
        profile_browser_manager = mock.Mock()
        anonymous_browser_manager.start.return_value = anonymous_driver
        profile_browser_manager.start.return_value = profile_driver
        first_collector = mock.Mock()
        second_collector = mock.Mock()

        with mock.patch("src.facebook_screenshot.validate_url", return_value=True), \
             mock.patch("src.facebook_screenshot.BrowserManager", side_effect=[anonymous_browser_manager, profile_browser_manager]) as mock_browser_manager_cls, \
             mock.patch("src.facebook_screenshot.SessionBootstrapper") as mock_bootstrapper_cls, \
             mock.patch("src.facebook_screenshot.URLParser") as mock_url_parser_cls, \
             mock.patch("src.facebook_screenshot.ContentCollector", side_effect=[first_collector, second_collector]) as mock_collector_cls, \
             mock.patch("src.facebook_screenshot.UIProcessor"), \
             mock.patch("src.facebook_screenshot.PathManager") as mock_path_manager_cls, \
             mock.patch("src.facebook_screenshot.ScreenshotCapture") as mock_capture_cls, \
             mock.patch.object(capturer, "_page_requires_login", side_effect=[True, False]):

            mock_url_parser_cls.return_value.parse.return_value = {
                "normalized_url": "https://www.facebook.com/posts/123?comment_id=555",
                "folder_name": "post_123",
                "target_comment_ids": ["555"],
            }
            second_collector.focus_target_comments.return_value = {"555": mock.Mock()}
            mock_path_manager_cls.return_value.create_output_path.return_value = Path("screenshots/post_123")
            mock_capture_cls.return_value.capture_full_page.return_value = ["001.png"]

            capturer.capture(url="https://www.facebook.com/posts/123?comment_id=555")

        self.assertIsNone(mock_browser_manager_cls.call_args_list[0].args[0])
        self.assertEqual(mock_browser_manager_cls.call_args_list[1].args[0], "C:/Profile")
        mock_bootstrapper_cls.return_value.apply_cookies.assert_not_called()
        anonymous_browser_manager.stop.assert_called_once()

    def test_capture_multiple_target_comments_and_target_frames(self):
        """Nhiều target comment phải được gom vào luồng highlight/capture target frames."""
        config = {
            "logging": {"console": False, "file": None},
            "browser": {},
            "comments": {},
            "highlight": {"target_comment": {}},
            "output": {"base_dir": "screenshots", "prefix": ""},
        }

        with mock.patch.object(FacebookScreenshot, "_load_config", return_value=config):
            capturer = FacebookScreenshot(profile_path="C:/Profile")

        fake_driver = mock.Mock()
        fake_browser_manager = mock.Mock()
        fake_browser_manager.start.return_value = fake_driver
        target_elements = {"555": mock.Mock(), "556": mock.Mock()}

        with mock.patch("src.facebook_screenshot.validate_url", return_value=True), \
             mock.patch("src.facebook_screenshot.BrowserManager", return_value=fake_browser_manager), \
             mock.patch("src.facebook_screenshot.SessionBootstrapper") as mock_bootstrapper_cls, \
             mock.patch("src.facebook_screenshot.URLParser") as mock_url_parser_cls, \
             mock.patch("src.facebook_screenshot.ContentCollector") as mock_collector_cls, \
             mock.patch("src.facebook_screenshot.UIProcessor") as mock_ui_processor_cls, \
             mock.patch("src.facebook_screenshot.PathManager") as mock_path_manager_cls, \
             mock.patch("src.facebook_screenshot.ScreenshotCapture") as mock_capture_cls:

            mock_url_parser_cls.return_value.parse.return_value = {
                "normalized_url": "https://www.facebook.com/posts/123",
                "folder_name": "post_123",
                "target_comment_ids": [],
            }
            mock_collector_cls.return_value.focus_target_comments.return_value = target_elements
            mock_path_manager_cls.return_value.create_output_path.return_value = Path("screenshots/post_123")
            mock_capture_cls.return_value.capture_full_page.return_value = ["001.png"]
            mock_bootstrapper_cls.return_value.apply_cookies.return_value = 0

            capturer.capture(
                url="https://www.facebook.com/posts/123",
                target_comment_ids=["555", "556"],
                highlight_target_comment=True,
                capture_target_comment_frames=True,
            )

        mock_collector_cls.return_value.focus_target_comments.assert_called_once_with(["555", "556"])
        mock_ui_processor_cls.return_value.highlight_target_comments.assert_called_once()
        _, kwargs = mock_capture_cls.return_value.capture_full_page.call_args
        self.assertTrue(kwargs["target_capture_only"])
        self.assertEqual(kwargs["target_elements"], target_elements)


class TestBrowserManager(unittest.TestCase):
    """Kiểm thử cấu hình BrowserManager"""

    def test_cleanup_existing_sessions_uses_new_key(self):
        manager = BrowserManager("C:/Profile", {"cleanup_existing_sessions": True})
        self.assertTrue(manager._should_cleanup_existing_sessions())

    def test_cleanup_existing_sessions_supports_old_key(self):
        manager = BrowserManager("C:/Profile", {"kill_existing_chrome": True})
        self.assertTrue(manager._should_cleanup_existing_sessions())

    def test_fresh_session_ignores_profile_path(self):
        manager = BrowserManager("C:/Profile", {}, {"fresh_session": True})
        self.assertIsNone(manager._resolve_profile_path())


class TestSessionArtifacts(unittest.TestCase):
    """Kiểm thử load cookies và user-agent từ file/SQLite."""

    def setUp(self):
        self.test_dir = Path("test_screenshots/session_artifacts")
        self.test_dir.mkdir(parents=True, exist_ok=True)

    def test_load_user_agent_from_file(self):
        user_agent_file = self.test_dir / "user_agent.txt"
        user_agent_file.write_text("Mozilla/5.0 Test Agent", encoding="utf-8")

        loader = SessionArtifactLoader({
            "user_agent": {
                "enabled": True,
                "source": "file",
                "path": str(user_agent_file),
            }
        })

        self.assertEqual(loader.load_user_agent(), "Mozilla/5.0 Test Agent")

    def test_load_user_agent_from_sqlite(self):
        db_path = self.test_dir / "session_data.sqlite"
        with sqlite3.connect(db_path) as conn:
            conn.execute("CREATE TABLE IF NOT EXISTS agents (user_agent TEXT)")
            conn.execute("DELETE FROM agents")
            conn.execute("INSERT INTO agents(user_agent) VALUES (?)", ("Mozilla/5.0 DB Agent",))
            conn.commit()

        loader = SessionArtifactLoader({
            "user_agent": {
                "enabled": True,
                "source": "sqlite",
                "path": str(db_path),
                "query": "SELECT user_agent FROM agents LIMIT 1",
                "field": "user_agent",
            }
        })

        self.assertEqual(loader.load_user_agent(), "Mozilla/5.0 DB Agent")

    def test_load_cookies_from_json_file(self):
        cookies_file = self.test_dir / "cookies.json"
        cookies_file.write_text(json.dumps({
            "cookies": [
                {
                    "name": "c_user",
                    "value": "123",
                    "domain": ".facebook.com",
                    "path": "/",
                    "secure": True,
                    "httpOnly": True,
                    "sameSite": "Lax",
                }
            ]
        }), encoding="utf-8")

        loader = SessionArtifactLoader({
            "cookies": {
                "enabled": True,
                "source": "file",
                "path": str(cookies_file),
            }
        })

        cookies = loader.load_cookies()
        self.assertEqual(len(cookies), 1)
        self.assertEqual(cookies[0]["name"], "c_user")
        self.assertTrue(cookies[0]["httpOnly"])

    def test_load_cookies_from_sqlite(self):
        db_path = self.test_dir / "cookies.sqlite"
        with sqlite3.connect(db_path) as conn:
            conn.execute(
                """
                CREATE TABLE IF NOT EXISTS cookies (
                    name TEXT,
                    value TEXT,
                    domain TEXT,
                    path TEXT,
                    secure INTEGER,
                    http_only INTEGER
                )
                """
            )
            conn.execute("DELETE FROM cookies")
            conn.execute(
                "INSERT INTO cookies(name, value, domain, path, secure, http_only) VALUES (?, ?, ?, ?, ?, ?)",
                ("xs", "token", ".facebook.com", "/", 1, 1)
            )
            conn.commit()

        loader = SessionArtifactLoader({
            "cookies": {
                "enabled": True,
                "source": "sqlite",
                "path": str(db_path),
                "query": "SELECT name, value, domain, path, secure, http_only FROM cookies",
            }
        })

        cookies = loader.load_cookies()
        self.assertEqual(len(cookies), 1)
        self.assertEqual(cookies[0]["value"], "token")
        self.assertTrue(cookies[0]["secure"])

    def test_session_bootstrapper_applies_matching_cookies(self):
        driver = mock.Mock()
        bootstrapper = SessionBootstrapper(driver, {})
        bootstrapper.loader = mock.Mock()
        bootstrapper.loader.load_cookies.return_value = [
            {"name": "a", "value": "1", "domain": ".facebook.com", "path": "/"},
            {"name": "b", "value": "2", "domain": ".example.com", "path": "/"},
        ]

        applied = bootstrapper.apply_cookies("https://www.facebook.com/posts/123")

        self.assertEqual(applied, 1)
        driver.get.assert_called_once_with("https://www.facebook.com/")
        driver.add_cookie.assert_called_once()


class TestProcessKiller(unittest.TestCase):
    """Kiểm thử cleanup registry cho process do tool spawn."""

    def test_cleanup_registered_processes_only_handles_registered_pids(self):
        killer = ProcessKiller()
        killer.registry_path = Path("test_screenshots/process_registry.json")
        killer.register_process(12345, expected_names=["chromedriver.exe"])

        with mock.patch.object(killer, "_is_expected_process", return_value=True), \
             mock.patch.object(killer, "cleanup_process_tree", return_value=True) as cleanup_process_tree:
            cleaned = killer.cleanup_registered_processes([12345])

        self.assertEqual(cleaned, 1)
        cleanup_process_tree.assert_called_once_with(12345)
        self.assertEqual(killer._load_registry(), {})


class TestScreenshotCapture(unittest.TestCase):
    """Kiểm thử logic gom target comments vào cùng khung hình."""

    def test_group_target_positions_merges_close_targets(self):
        capturer = ScreenshotCapture(mock.Mock(), {"capture": {"target_frame_margin": 40}})
        positions = [
            {"commentId": "1", "top": 100, "bottom": 220, "clientHeight": 800, "scrollHeight": 3000},
            {"commentId": "2", "top": 260, "bottom": 380, "clientHeight": 800, "scrollHeight": 3000},
            {"commentId": "3", "top": 1200, "bottom": 1320, "clientHeight": 800, "scrollHeight": 3000},
        ]

        groups = capturer._group_target_positions(positions)

        self.assertEqual(len(groups), 2)
        self.assertEqual(groups[0]["comment_ids"], ["1", "2"])
        self.assertEqual(groups[1]["comment_ids"], ["3"])

    def test_capture_full_page_target_only_does_not_reset_scroll_to_top(self):
        driver = mock.Mock()
        capturer = ScreenshotCapture(driver, {})

        with mock.patch.object(capturer, "_get_device_pixel_ratio", return_value=1), \
             mock.patch.object(capturer, "_find_scroll_container", return_value="null"), \
             mock.patch.object(capturer, "_find_post_element", return_value=mock.Mock()), \
             mock.patch.object(capturer, "_get_crop_bounds", return_value={"left": 0, "right": 100, "dpr": 1}), \
             mock.patch.object(capturer, "_capture_target_groups", return_value=["001.png"]) as capture_groups:
            result = capturer.capture_full_page(
                Path("screenshots"),
                target_elements={"555": mock.Mock()},
                target_capture_only=True
            )

        self.assertEqual(result, ["001.png"])
        capture_groups.assert_called_once()
        driver.execute_script.assert_not_called()

    def test_calculate_target_vertical_bounds_centers_single_target(self):
        capturer = ScreenshotCapture(
            mock.Mock(),
            {"capture": {"target_frame_margin": 40, "target_frame_min_height": 420}}
        )

        bounds = capturer._calculate_target_vertical_bounds(
            viewport_height=700,
            group_bounds={"top": 120, "bottom": 240}
        )

        self.assertAlmostEqual(bounds["top"], 0.0)
        self.assertAlmostEqual(bounds["bottom"], 420.0)

    def test_calculate_target_vertical_bounds_clamps_near_bottom(self):
        capturer = ScreenshotCapture(
            mock.Mock(),
            {"capture": {"target_frame_margin": 40, "target_frame_min_height": 420}}
        )

        bounds = capturer._calculate_target_vertical_bounds(
            viewport_height=700,
            group_bounds={"top": 620, "bottom": 690}
        )

        self.assertAlmostEqual(bounds["top"], 280.0)
        self.assertAlmostEqual(bounds["bottom"], 700.0)

    def test_calculate_target_horizontal_bounds_expands_around_target(self):
        capturer = ScreenshotCapture(
            mock.Mock(),
            {"capture": {"target_frame_side_margin": 48}}
        )

        bounds = capturer._calculate_target_horizontal_bounds(
            viewport_width=900,
            default_left=200,
            default_right=800,
            group_bounds={"left": 210, "right": 710}
        )

        self.assertAlmostEqual(bounds["left"], 162.0)
        self.assertAlmostEqual(bounds["right"], 758.0)


class TestContentCollector(unittest.TestCase):
    """Kiểm thử collector cho luồng target comment."""

    def test_scroll_to_load_content_preserves_position_for_target_mode(self):
        driver = mock.Mock()
        collector = ContentCollector(driver, {"capture": {"scroll_pause": 0}})

        with mock.patch("src.content_collector.time.sleep"):
            collector.scroll_to_load_content(preserve_current_position=True)

        driver.execute_script.assert_not_called()


if __name__ == "__main__":
    unittest.main()
