"""
Ví dụ sử dụng cơ bản Facebook Screenshot Library
"""

from social_news_screenshot import FacebookScreenshot

# Đường dẫn đến profile Chrome đã đăng nhập Facebook
# Windows: C:/Users/TenBan/AppData/Local/Google/Chrome/User Data
# Mac: ~/Library/Application Support/Google/Chrome/Default
# Linux: ~/.config/google-chrome/default
PROFILE_PATH = "C:/Users/YourUsername/AppData/Local/Google/Chrome/User Data"

# Ví dụ 1: Chụp bài viết đơn giản (không bình luận)
def example_basic():
    print("=== VÍ DỤ 1: Chụp bài viết cơ bản ===")
    
    capturer = FacebookScreenshot(profile_path=PROFILE_PATH)
    
    files = capturer.capture(
        url="https://www.facebook.com/permalink.php?story_fbid=123456",
        show_address_bar=True
    )
    
    print(f"Đã chụp {len(files)} ảnh")
    for f in files:
        print(f"  - {f}")


# Ví dụ 2: Chụp bài viết có bình luận
def example_with_comments():
    print("\n=== VÍ DỤ 2: Chụp bài viết có bình luận ===")
    
    capturer = FacebookScreenshot(profile_path=PROFILE_PATH)
    
    files = capturer.capture(
        url="https://www.facebook.com/permalink.php?story_fbid=123456",
        include_comments=True,
        max_comments=20,  # Chỉ lấy 20 bình luận chính đầu
        show_address_bar=True
    )
    
    print(f"Đã chụp {len(files)} ảnh")


# Ví dụ 3: Chụp không có thanh địa chỉ
def example_no_address_bar():
    print("\n=== VÍ DỤ 3: Chụp không có thanh địa chỉ ===")
    
    capturer = FacebookScreenshot(profile_path=PROFILE_PATH)
    
    files = capturer.capture(
        url="https://www.facebook.com/permalink.php?story_fbid=123456",
        show_address_bar=False  # Ẩn thanh địa chỉ
    )
    
    print(f"Đã chụp {len(files)} ảnh")


if __name__ == "__main__":
    # Chạy ví dụ 1
    example_basic()
    
    # Bỏ comment để chạy các ví dụ khác
    # example_with_comments()
    # example_no_address_bar()
