"""
Ví dụ sử dụng nâng cao Facebook Screenshot Library
"""

from social_news_screenshot import FacebookScreenshot

PROFILE_PATH = "C:/Users/YourUsername/AppData/Local/Google/Chrome/User Data"


# Ví dụ 1: Highlight từ khóa địa điểm
def example_highlight_keywords():
    print("=== VÍ DỤ 1: Highlight từ khóa địa điểm ===")
    
    capturer = FacebookScreenshot(profile_path=PROFILE_PATH)
    
    # Danh sách từ khóa cần tô sáng
    keywords = ["Hà Nội", "Sài Gòn", "Đà Nẵng", "Huế", "Nha Trang"]
    
    files = capturer.capture(
        url="https://www.facebook.com/permalink.php?story_fbid=123456",
        highlight_keywords=keywords,
        show_address_bar=True
    )
    
    print(f"Đã chụp {len(files)} ảnh với {len(keywords)} từ khóa được highlight")


# Ví dụ 2: Lưu vào đường dẫn tùy chỉnh
def example_custom_path():
    print("\n=== VÍ DỤ 2: Lưu vào đường dẫn tùy chỉnh ===")
    
    capturer = FacebookScreenshot(profile_path=PROFILE_PATH)
    
    files = capturer.capture(
        url="https://www.facebook.com/permalink.php?story_fbid=123456",
        output_dir="D:/MyScreenshots/Facebook",  # Đường dẫn tùy chỉnh
        use_date_structure=False  # Không dùng cấu trúc năm/tháng/ngày
    )
    
    print(f"Đã lưu {len(files)} ảnh vào đường dẫn tùy chỉnh")


# Ví dụ 3: Chụp với tất cả tùy chọn
def example_full_options():
    print("\n=== VÍ DỤ 3: Chụp với tất cả tùy chọn ===")
    
    capturer = FacebookScreenshot(profile_path=PROFILE_PATH)
    
    files = capturer.capture(
        url="https://www.facebook.com/permalink.php?story_fbid=123456",
        include_comments=True,
        max_comments=50,  # Giới hạn 50 bình luận chính đầu
        show_address_bar=True,
        highlight_keywords=["Hà Nội", "TP.HCM"],
        output_dir="D:/Screenshots",
        use_date_structure=True
    )
    
    print(f"Đã chụp {len(files)} ảnh với đầy đủ tùy chọn")


# Ví dụ 4: Sử dụng context manager
def example_context_manager():
    print("\n=== VÍ DỤ 4: Sử dụng context manager ===")
    
    with FacebookScreenshot(profile_path=PROFILE_PATH) as capturer:
        files = capturer.capture(
            url="https://www.facebook.com/permalink.php?story_fbid=123456"
        )
        print(f"Đã chụp {len(files)} ảnh")
    
    print("Trình duyệt đã tự động đóng")


# Ví dụ 5: Chụp nhiều URL liên tiếp
def example_multiple_urls():
    print("\n=== VÍ DỤ 5: Chụp nhiều URL ===")
    
    urls = [
        "https://www.facebook.com/permalink.php?story_fbid=111111",
        "https://www.facebook.com/permalink.php?story_fbid=222222",
        "https://www.facebook.com/permalink.php?story_fbid=333333",
    ]
    
    for i, url in enumerate(urls, 1):
        print(f"\nĐang chụp URL {i}/{len(urls)}...")
        capturer = FacebookScreenshot(profile_path=PROFILE_PATH)
        
        try:
            files = capturer.capture(url=url)
            print(f"  ✓ Thành công: {len(files)} ảnh")
        except Exception as e:
            print(f"  ✗ Lỗi: {str(e)}")


if __name__ == "__main__":
    # Chạy ví dụ 1
    example_highlight_keywords()
    
    # Bỏ comment để chạy các ví dụ khác
    # example_custom_path()
    # example_full_options()
    # example_context_manager()
    # example_multiple_urls()
