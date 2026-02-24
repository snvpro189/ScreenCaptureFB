"""
Kiểm thử cơ bản cho Facebook Screenshot Library
"""

import unittest
from pathlib import Path
from src.url_parser import URLParser
from src.path_manager import PathManager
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
        custom = "D:/CustomPath"
        path = self.manager.create_output_path("test_folder", custom_path=custom)
        
        self.assertTrue(str(path).startswith(custom))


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


if __name__ == "__main__":
    unittest.main()
