# Facebook Screenshot Library

Thư viện Python chụp ảnh màn hình các bài viết Facebook với khả năng tùy chỉnh cao.

## ✨ Tính Năng

- ✅ Chụp bài viết Facebook (có/không bình luận)
- ✅ Tùy chọn hiển thị thanh địa chỉ trình duyệt
- ✅ Highlight từ khóa địa điểm
- ✅ Chụp từng phần, lưu file riêng lẻ (001.png, 002.png...)
- ✅ Tổ chức file theo cấu trúc năm/tháng/ngày
- ✅ Hỗ trợ đường dẫn lưu file tùy chỉnh
- ✅ Sử dụng profile Chrome đã đăng nhập Facebook

## 📋 Yêu Cầu

- Python 3.8+
- Google Chrome hoặc Microsoft Edge
- Tài khoản Facebook đã đăng nhập trong Chrome

## 🚀 Cài Đặt

### 1. Clone repository

```bash
git clone https://github.com/yourusername/facebook-screenshot-lib.git
cd facebook-screenshot-lib
```

### 2. Cài đặt thư viện

```bash
pip install -r requirements.txt
```

### 3. Tìm đường dẫn Chrome Profile

**Windows:**
```
C:\Users\TenBan\AppData\Local\Google\Chrome\User Data
```

**Mac:**
```
~/Library/Application Support/Google/Chrome/Default
```

**Linux:**
```
~/.config/google-chrome/default
```

### 4. (Tùy chọn) Đường dẫn Chrome Binary

Nếu Chrome không được cài đặt ở vị trí mặc định, bạn có thể chỉ định đường dẫn trong `config.yaml`:

**Windows:**
```
C:\Program Files\Google\Chrome\Application\chrome.exe
```

**Mac:**
```
/Applications/Google Chrome.app/Contents/MacOS/Google Chrome
```

**Linux:**
```
/usr/bin/google-chrome
```

## 📖 Sử Dụng

### Ví dụ cơ bản

```python
from src.facebook_screenshot import FacebookScreenshot

# Khởi tạo với profile Chrome
capturer = FacebookScreenshot(
    profile_path="C:/Users/TenBan/AppData/Local/Google/Chrome/User Data"
)

# Chụp bài viết
files = capturer.capture(
    url="https://www.facebook.com/permalink.php?story_fbid=123456",
    show_address_bar=True
)

print(f"Đã chụp {len(files)} ảnh")
```

### Chụp có bình luận

```python
files = capturer.capture(
    url="https://www.facebook.com/permalink.php?story_fbid=123456",
    include_comments=True,
    max_comments=50  # Lấy 50 bình luận đầu (0 = tất cả)
)
```

### Highlight từ khóa địa điểm

```python
files = capturer.capture(
    url="https://www.facebook.com/permalink.php?story_fbid=123456",
    highlight_keywords=["Hà Nội", "Sài Gòn", "Đà Nẵng"]
)
```

### Đường dẫn tùy chỉnh

```python
files = capturer.capture(
    url="https://www.facebook.com/permalink.php?story_fbid=123456",
    output_dir="D:/MyScreenshots",
    use_date_structure=False  # Không dùng cấu trúc năm/tháng/ngày
)
```

## ⚙️ Cấu Hình

Chỉnh sửa file `config.yaml` để tùy chỉnh:

```yaml
browser:
  window_size: [1920, 1080]  # Kích thước cửa sổ
  headless: false            # Chạy ẩn hay hiện giao diện
  chrome_binary: ""          # Đường dẫn chrome.exe (để trống = tự động)
                             # VD: C:/Program Files/Google/Chrome/Application/chrome.exe

capture:
  scroll_pause: 2.0          # Thời gian đợi sau mỗi lần cuộn
  viewport_height: 1080      # Chiều cao mỗi phần chụp

highlight:
  background_color: "#FFFF00"  # Màu nền highlight
  text_color: "#000000"        # Màu chữ

output:
  format: "png"              # Định dạng ảnh
  base_dir: "screenshots"    # Thư mục gốc
```

## 📁 Cấu Trúc File Đầu Ra

### Với cấu trúc ngày (mặc định):
```
screenshots/
└── 2026/
    └── 01/
        └── 27/
            └── post_123456/
                ├── 001.png
                ├── 002.png
                └── 003.png
```

### Không dùng cấu trúc ngày:
```
screenshots/
└── post_123456/
    ├── 001.png
    ├── 002.png
    └── 003.png
```

## 📚 API Tham Khảo

### `FacebookScreenshot.capture()`

**Tham số:**

- `url` (str, bắt buộc): URL bài viết Facebook
- `include_comments` (bool): Có chụp bình luận không (mặc định: False)
- `max_comments` (int): Số bình luận tối đa, 0 = tất cả (mặc định: 0)
- `show_address_bar` (bool): Hiển thị thanh địa chỉ (mặc định: True)
- `highlight_keywords` (list): Danh sách từ khóa cần tô sáng (mặc định: [])
- `output_dir` (str): Đường dẫn tùy chỉnh (mặc định: None)
- `use_date_structure` (bool): Dùng cấu trúc năm/tháng/ngày (mặc định: True)

**Trả về:**
- `List[str]`: Danh sách đường dẫn các file ảnh đã chụp

## 🐛 Xử Lý Lỗi

### Lỗi: "Không tìm thấy profile"
- Kiểm tra đường dẫn profile có đúng không
- Đảm bảo đã đăng nhập Facebook trong Chrome

### Lỗi: "Facebook phát hiện bot"
- Sử dụng profile thật đã đăng nhập
- Tăng `scroll_pause` trong config

### Lỗi: "Không tải được bình luận"
- Tăng `load_timeout` trong config
- Kiểm tra kết nối internet

## 📝 Ghi Chú

- Thư viện KHÔNG tự động ghép các ảnh thành 1 file
- Thư viện KHÔNG thêm watermark hoặc URL vào ảnh
- URL hiển thị trên thanh địa chỉ trình duyệt khi chụp
- Cần profile Chrome đã đăng nhập Facebook

## 📄 License

MIT License

## 🤝 Đóng Góp

Mọi đóng góp đều được chào đón! Vui lòng tạo issue hoặc pull request.

## 📧 Liên Hệ

Nếu có vấn đề, vui lòng tạo issue trên GitHub.
