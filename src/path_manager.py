"""
Module quản lý đường dẫn lưu file
"""

import logging
from pathlib import Path
from datetime import datetime


class PathManager:
    """
    Quản lý cấu trúc thư mục và đường dẫn lưu file
    """
    
    def __init__(self, base_dir: str = "screenshots"):
        """
        Khởi tạo PathManager
        
        Tham số:
            base_dir: Thư mục gốc lưu ảnh
        """
        self.base_dir = Path(base_dir)
        self.logger = logging.getLogger("FacebookScreenshot.PathManager")
    
    def create_output_path(self, folder_name: str, 
                          use_date_structure: bool = True,
                          custom_path: str = None) -> Path:
        """
        Tạo đường dẫn đầy đủ để lưu file
        
        Tham số:
            folder_name: Tên thư mục (từ URL)
            use_date_structure: Dùng cấu trúc năm/tháng/ngày
            custom_path: Đường dẫn tùy chỉnh (ưu tiên cao nhất)
        
        Trả về:
            Path object đến thư mục lưu file
        """
        if custom_path:
            # Nếu có đường dẫn tùy chỉnh, dùng nó
            output_path = Path(custom_path) / folder_name
            self.logger.info(f"Sử dụng đường dẫn tùy chỉnh: {output_path}")
        elif use_date_structure:
            # Tạo cấu trúc năm/tháng/ngày
            now = datetime.now()
            year = now.strftime("%Y")
            month = now.strftime("%m")
            day = now.strftime("%d")
            
            output_path = self.base_dir / year / month / day / folder_name
            self.logger.info(f"Sử dụng cấu trúc ngày: {output_path}")
        else:
            # Lưu trực tiếp vào base_dir
            output_path = self.base_dir / folder_name
            self.logger.info(f"Lưu trực tiếp: {output_path}")
        
        # Tạo thư mục nếu chưa tồn tại
        output_path.mkdir(parents=True, exist_ok=True)
        self.logger.info(f"Đã tạo thư mục: {output_path}")
        
        return output_path
    
    def handle_duplicate(self, output_path: Path) -> Path:
        """
        Xử lý trường hợp thư mục đã tồn tại
        
        Tham số:
            output_path: Đường dẫn gốc
        
        Trả về:
            Đường dẫn mới (có thể thêm suffix)
        """
        if not output_path.exists():
            return output_path
        
        # Nếu thư mục đã tồn tại, thêm số thứ tự
        counter = 1
        while True:
            new_path = Path(str(output_path) + f"_{counter}")
            if not new_path.exists():
                self.logger.info(f"Thư mục đã tồn tại, tạo mới: {new_path}")
                new_path.mkdir(parents=True, exist_ok=True)
                return new_path
            counter += 1
