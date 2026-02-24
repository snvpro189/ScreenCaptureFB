"""
Module quản lý logging cho thư viện
"""

import logging
import sys
from pathlib import Path
from datetime import datetime


def setup_logger(name: str = "FacebookScreenshot",
                 level: str = "INFO",
                 log_file: str = None,
                 console: bool = True) -> logging.Logger:
    """
    Thiết lập logger cho ứng dụng

    Tham số:
        name: Tên logger
        level: Mức độ log (DEBUG, INFO, WARNING, ERROR)
        log_file: Đường dẫn file log (None = không lưu file)
        console: Có hiển thị log ra console không

    Trả về:
        Logger đã được cấu hình
    """
    logger = logging.getLogger(name)
    logger.setLevel(getattr(logging, level.upper()))

    # Xóa các handler cũ nếu có
    logger.handlers.clear()

    # Định dạng log
    formatter = logging.Formatter(
        '%(asctime)s - %(name)s - %(levelname)s - %(message)s',
        datefmt='%Y-%m-%d %H:%M:%S'
    )

    # Handler cho console
    if console:
        console_handler = logging.StreamHandler(sys.stdout)
        console_handler.setFormatter(formatter)
        logger.addHandler(console_handler)

    # Handler cho file
    if log_file:
        log_path = Path(log_file)
        log_path.parent.mkdir(parents=True, exist_ok=True)
        file_handler = logging.FileHandler(log_file, encoding='utf-8')
        file_handler.setFormatter(formatter)
        logger.addHandler(file_handler)

    return logger
