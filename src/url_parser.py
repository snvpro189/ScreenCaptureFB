"""
Module phân tích và xử lý URL Facebook
"""

import re
from urllib.parse import urlparse, parse_qs
import logging
from .utils.validators import validate_url, sanitize_filename


class URLParser:
    """
    Phân tích và chuẩn hóa URL Facebook
    """
    
    def __init__(self):
        """
        Khởi tạo URLParser
        """
        self.logger = logging.getLogger("FacebookScreenshot.URLParser")
    
    def parse(self, url: str) -> dict:
        """
        Phân tích URL và trích xuất thông tin
        
        Tham số:
            url: URL Facebook cần phân tích
        
        Trả về:
            Dictionary chứa thông tin đã phân tích
        """
        self.logger.info(f"Đang phân tích URL: {url}")
        
        # Kiểm tra URL hợp lệ
        if not validate_url(url):
            raise ValueError(f"URL không hợp lệ hoặc không phải Facebook: {url}")
        
        parsed = urlparse(url)
        
        # Chuẩn hóa URL (chuyển về www.facebook.com)
        normalized_url = self._normalize_url(url)
        
        # Trích xuất ID bài viết (nếu có)
        post_id = self._extract_post_id(url)
        target_comment_id = self._extract_target_comment_id(url)
        parent_comment_id = self._extract_parent_comment_id(url)
        
        # Tạo tên thư mục từ URL
        folder_name = self._create_folder_name(url, post_id)
        
        result = {
            'original_url': url,
            'normalized_url': normalized_url,
            'post_id': post_id,
            'target_comment_id': target_comment_id,
            'target_comment_ids': [target_comment_id] if target_comment_id else [],
            'parent_comment_id': parent_comment_id,
            'folder_name': folder_name,
            'domain': parsed.netloc
        }
        
        self.logger.info(f"Phân tích hoàn tất: {result}")
        return result
    
    def _normalize_url(self, url: str) -> str:
        """
        Chuẩn hóa URL về dạng www.facebook.com
        
        Tham số:
            url: URL gốc
        
        Trả về:
            URL đã chuẩn hóa
        """
        # Thay thế m.facebook, mbasic.facebook bằng www.facebook
        url = re.sub(r'(m\.|mbasic\.)facebook\.com', 'www.facebook.com', url)
        
        # Đảm bảo có https
        if not url.startswith('http'):
            url = 'https://' + url
        
        return url
    
    def _extract_post_id(self, url: str) -> str:
        """
        Trích xuất ID bài viết từ URL
        
        Tham số:
            url: URL Facebook
        
        Trả về:
            Post ID hoặc None nếu không tìm thấy
        """
        parsed = urlparse(url)
        stripped_path = parsed.path.strip('/')

        # URL dạng https://www.facebook.com/<comment_id> thường là short-link
        # redirect thẳng tới comment đích, không nên coi là post_id.
        if re.fullmatch(r'\d{10,}', stripped_path):
            return None

        # Các pattern phổ biến của URL Facebook
        patterns = [
            r'/posts/(\d+)',                    # /posts/123456
            r'/permalink\.php\?story_fbid=(\d+)', # permalink
            r'/photo\.php\?fbid=(\d+)',         # photo
            r'/videos/(\d+)',                   # video
            r'/(\d{15,})',                      # ID dài
        ]
        
        for pattern in patterns:
            match = re.search(pattern, url)
            if match:
                return match.group(1)
        
        # Nếu không tìm thấy, trả về None
        return None

    def _extract_target_comment_id(self, url: str) -> str:
        """
        Trích xuất ID bình luận mục tiêu từ URL nếu có.

        Ưu tiên reply_comment_id vì đây thường là comment đích cụ thể hơn.
        """
        parsed = urlparse(url)
        query = parse_qs(parsed.query)

        for key in ('reply_comment_id', 'comment_id'):
            values = query.get(key)
            if values and values[0]:
                return values[0]

        stripped_path = parsed.path.strip('/')
        if re.fullmatch(r'\d{10,}', stripped_path):
            return stripped_path

        return None

    def _extract_parent_comment_id(self, url: str) -> str:
        """
        Trích xuất comment_id cha nếu URL đang trỏ đến reply.
        """
        parsed = urlparse(url)
        query = parse_qs(parsed.query)
        values = query.get('comment_id')
        if values and values[0]:
            return values[0]
        return None
    
    def _create_folder_name(self, url: str, post_id: str = None) -> str:
        """
        Tạo tên thư mục từ URL
        
        Tham số:
            url: URL gốc
            post_id: ID bài viết (nếu có)
        
        Trả về:
            Tên thư mục đã làm sạch
        """
        if post_id:
            # Nếu có post_id, dùng nó làm tên thư mục
            folder_name = f"post_{post_id}"
        else:
            # Nếu không, lấy phần path của URL
            parsed = urlparse(url)
            path = parsed.path.strip('/')
            
            # Loại bỏ các ký tự đặc biệt
            folder_name = sanitize_filename(path)
            
            # Nếu path rỗng, dùng domain
            if not folder_name:
                folder_name = parsed.netloc.replace('.', '_')
        
        # Giới hạn độ dài tên thư mục
        if len(folder_name) > 100:
            folder_name = folder_name[:100]
        
        return folder_name
