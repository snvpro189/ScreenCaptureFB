"""
Script test chụp ảnh màn hình bài viết Facebook
"""

import argparse
import os
import sys
from pathlib import Path

from social_news_screenshot import FacebookScreenshot

def parse_args():
    """Đọc tham số từ command line hoặc environment variables."""
    parser = argparse.ArgumentParser(description="Test chụp ảnh màn hình bài viết Facebook")
    parser.add_argument(
        "--url",
        default=os.getenv("FACEBOOK_TEST_URL"),
        help="URL bài viết Facebook cần chụp. Có thể set qua env FACEBOOK_TEST_URL.",
    )
    parser.add_argument(
        "--profile-path",
        default=os.getenv("FACEBOOK_PROFILE_PATH"),
        help="Đường dẫn Chrome profile. Có thể set qua env FACEBOOK_PROFILE_PATH.",
    )
    parser.add_argument(
        "--config-file",
        default="config.yaml",
        help="Đường dẫn file cấu hình YAML.",
    )
    return parser.parse_args()


args = parse_args()
test_url = args.url
profile_path = args.profile_path

if not test_url:
    print("❌ LỖI: Chưa có URL test. Hãy truyền --url hoặc set FACEBOOK_TEST_URL.")
    sys.exit(1)

if profile_path:
    print(f"Sử dụng Chrome Profile: {profile_path}")
else:
    print("Không truyền Chrome Profile. Script sẽ dựa vào config/session bootstrap nếu có.")

if profile_path and not Path(profile_path).exists():
    print(f"❌ LỖI: Không tìm thấy Chrome Profile tại: {profile_path}")
    print("\nHướng dẫn tìm Chrome Profile:")
    print("1. Mở Chrome")
    print("2. Gõ: chrome://version")
    print("3. Tìm dòng 'Profile Path' và copy đường dẫn (bỏ phần /Default ở cuối)")
    sys.exit(1)

print("\n" + "="*60)
print("BẮT ĐẦU TEST CHỤP ẢNH MÀN HÌNH FACEBOOK")
print("="*60)

try:
    # Khởi tạo thư viện
    print("\n[1/3] Đang khởi tạo thư viện...")
    capturer = FacebookScreenshot(profile_path=profile_path, config_file=args.config_file)
    
    # Chụp ảnh
    print("\n[2/3] Đang chụp ảnh màn hình...")
    print(f"URL: {test_url}")
    
    files = capturer.capture(
        url=test_url,
        include_comments=True,      # Có chụp bình luận để test luồng đầy đủ
        show_address_bar=True,       # Hiển thị thanh địa chỉ
        highlight_keywords=[],       # Không highlight từ khóa
        use_date_structure=True      # Dùng cấu trúc năm/tháng/ngày
    )
    
    # Kết quả
    print("\n[3/3] HOÀN TẤT!")
    print("="*60)
    print(f"✅ Đã chụp thành công {len(files)} ảnh")
    print("\nDanh sách file:")
    for i, file_path in enumerate(files, 1):
        print(f"  {i}. {file_path}")
    
    print("\n" + "="*60)
    print("TEST THÀNH CÔNG!")
    print("="*60)
    
except Exception as e:
    print("\n" + "="*60)
    print("❌ LỖI KHI CHỤP ẢNH")
    print("="*60)
    print(f"Chi tiết lỗi: {str(e)}")
    print("\nVui lòng kiểm tra:")
    print("1. Đã cài đặt thư viện: pip install -r requirements.txt")
    print("2. Chrome Profile đã đăng nhập Facebook")
    print("3. Kết nối internet ổn định")
    print("4. URL bài viết hợp lệ và công khai")
    
    import traceback
    print("\nStack trace đầy đủ:")
    traceback.print_exc()
    
    sys.exit(1)
