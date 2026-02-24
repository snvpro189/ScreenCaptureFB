"""
Module kiểm tra tính hợp lệ của dữ liệu đầu vào
"""

import re
from pathlib import Path
from urllib.parse import urlparse


def validate_url(url: str) -> bool:
    """
    Kiểm tra URL có phải là URL Facebook hợp lệ không

    Tham số:
        url: URL cần kiểm tra

    Trả về:
        True nếu hợp lệ, False nếu không
    """
    if not url or not isinstance(url, str):
        return False

    try:
        parsed = urlparse(url)
        # Kiểm tra domain có phải Facebook không
        facebook_domains = ['facebook.com', 'fb.com', 'm.facebook.com', 'mbasic.facebook.com']
        domain = parsed.netloc.lower().replace('www.', '')

        return domain in facebook_domains
    except Exception:
        return False


def validate_path(path: str) -> bool:
    """
    Kiểm tra đường dẫn có hợp lệ không

    Tham số:
        path: Đường dẫn cần kiểm tra

    Trả về:
        True nếu hợp lệ, False nếu không
    """
    if not path or not isinstance(path, str):
        return False

    try:
        Path(path)
        return True
    except Exception:
        return False


def sanitize_filename(filename: str) -> str:
    """
    Làm sạch tên file, loại bỏ ký tự đặc biệt

    Tham số:
        filename: Tên file gốc

    Trả về:
        Tên file đã được làm sạch
    """
    # Loại bỏ ký tự không hợp lệ
    filename = re.sub(r'[<>:"/\\|?*]', '', filename)
    # Thay khoảng trắng bằng gạch dưới
    filename = re.sub(r'\s+', '_', filename)
    # Giới hạn độ dài
    if len(filename) > 200:
        filename = filename[:200]

    return filename
