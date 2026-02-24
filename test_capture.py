"""
Script test chụp ảnh màn hình bài viết Facebook
"""

import sys
from pathlib import Path
from src.facebook_screenshot import FacebookScreenshot

# URL bài viết cần chụp
TEST_URL = "https://www.facebook.com/phamvankhanh2207/posts/pfbid0LVhoyah7P48rSfQzQDEhDw5Bj1x4Jn58HZKf2uR6iXu97pkzFfVDgFsSHrYK3CtGl"

# Đường dẫn Chrome Profile
# Lưu ý: Bỏ phần /Default ở cuối
PROFILE_PATH = r"C:\Users\daikl\AppData\Local\Google\Chrome for Testing\User Data"
print(f"Sử dụng Chrome Profile: {PROFILE_PATH}")

# Kiểm tra profile có tồn tại không
if not Path(PROFILE_PATH).exists():
    print(f"❌ LỖOI: Không tìm thấy Chrome Profile tại: {PROFILE_PATH}")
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
    capturer = FacebookScreenshot(profile_path=PROFILE_PATH)
    
    # Chụp ảnh
    print("\n[2/3] Đang chụp ảnh màn hình...")
    print(f"URL: {TEST_URL}")
    
    files = capturer.capture(
        url=TEST_URL,
        include_comments=True,      # Không chụp bình luận (test nhanh)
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
