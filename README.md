# Social News Screenshot

Thư viện Python chụp ảnh màn hình bài viết Facebook bằng Selenium, đóng gói dưới dạng package cài được với `pip`.

## ✨ Tính Năng

- ✅ Chụp bài viết Facebook (có/không bình luận)
- ✅ API thống nhất `SocialScreenshot` cho cả Facebook và News URL
- ✅ Chụp bài báo (News) theo mode `compact` hoặc `full_header`
- ✅ Trích xuất `hero_image_url` của bài báo (JSON-LD/OG/DOM fallback)
- ✅ Tải `hero image` và `top N` ảnh nội dung của bài báo
- ✅ Tùy chọn hiển thị thanh địa chỉ trình duyệt
- ✅ Highlight từ khóa địa điểm
- ✅ Làm nổi bật bình luận mục tiêu bằng khung nhạt, vẫn giữ nguyên các comment xung quanh trong ảnh
- ✅ Chụp từng phần, lưu file riêng lẻ (001.png, 002.png...)
- ✅ Tổ chức file theo cấu trúc năm/tháng/ngày
- ✅ Hỗ trợ đường dẫn lưu file tùy chỉnh
- ✅ Sử dụng profile Chrome đã đăng nhập Facebook
- ✅ Hỗ trợ fresh session với cookies và User-Agent từ file hoặc SQLite DB

## 📋 Yêu Cầu

- Python 3.8+
- Google Chrome
- Tài khoản Facebook đã đăng nhập trong Chrome

## 🚀 Cài Đặt

### 1. Clone repository

```bash
git clone https://github.com/yourusername/social-news-screenshot.git
cd social-news-screenshot
```

### 2. Cài đặt thư viện

```bash
pip install .
```

Trong môi trường phát triển, bạn có thể dùng:

```bash
pip install -e .
```

### 3. Chuẩn bị file cấu hình

Repo đã kèm `config.example.yaml` làm mẫu. Bạn có thể dùng trực tiếp `config.yaml`
hoặc tạo bản local riêng từ file mẫu để điền `profile_path`, `chrome_binary`,
`chromedriver_path` theo máy của mình.

### 4. Tìm đường dẫn Chrome Profile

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

### 5. (Tùy chọn) Đường dẫn Chrome Binary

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

### Tích hợp nhanh vào chương trình khác

Nếu bạn đang nhúng thư viện này vào service/API/job khác, hãy dùng `SocialScreenshot` làm facade chính:

```python
from social_news_screenshot import SocialScreenshot, CaptureRequest

client = SocialScreenshot(
    profile_path="C:/Users/TenBan/AppData/Local/Google/Chrome/User Data",
    config_file="config.yaml",
)

result = client.capture(CaptureRequest(
    url="https://vnexpress.net/some-article.html",
    source="auto",
    news_mode="full_header",
    download_article_images=True,
    max_article_images=3,
))

payload = {
    "success": result.success,
    "source": result.source,
    "normalized_url": result.normalized_url,
    "screenshots": result.screenshot_files,
    "hero_image": result.hero_image_file or result.hero_image_url,
    "article_images": result.article_image_files or result.article_image_urls,
    "warnings": result.warnings,
}
```

Khuyến nghị:

- Tích hợp mới nên dùng `SocialScreenshot`, không dùng `FacebookScreenshot` trừ khi chỉ phục vụ riêng Facebook.
- Luôn đọc `result.success`, `result.warnings`, `result.meta`.
- Không suy luận kết quả bằng cách quét thư mục output; hãy dùng `CaptureResult`.

### Ví dụ cơ bản

```python
from social_news_screenshot import FacebookScreenshot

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

### API mới thống nhất cho Facebook + News

```python
from social_news_screenshot import SocialScreenshot, CaptureRequest

client = SocialScreenshot(
    profile_path="C:/Users/TenBan/AppData/Local/Google/Chrome/User Data",
    config_file="config.yaml",
)

# auto-route theo domain URL
result = client.capture(CaptureRequest(
    url="https://vnexpress.net/some-article.html",
    source="auto",
    news_mode="full_header",
))

print(result.source)           # "news"
print(result.screenshot_files) # danh sách file ảnh
print(result.hero_image_url)   # URL ảnh minh họa chính (nếu tìm thấy)
print(result.hero_image_file)  # file ảnh minh họa chính đã tải
print(result.article_image_urls)   # URL top N ảnh nội dung
print(result.article_image_files)  # file top N ảnh nội dung đã tải
```

### Hợp đồng đầu vào `CaptureRequest`

Các field quan trọng khi tích hợp:

```python
CaptureRequest(
    url: str,
    source: str = "auto",                # auto | facebook | news
    output_dir: str | None = None,
    use_date_structure: bool = True,
    show_address_bar: bool = True,
    keep_browser_open: bool = False,

    # Facebook
    include_comments: bool = False,
    max_comments: int = 0,
    highlight_keywords: list[str] | None = None,
    target_comment_id: str | None = None,
    target_comment_ids: list[str] | None = None,
    highlight_target_comment: bool | None = None,
    capture_target_comment_frames: bool | None = None,

    # News
    news_mode: str | None = None,        # compact | full_header
    download_article_images: bool | None = None,
    max_article_images: int | None = None,
)
```

### Hợp đồng đầu ra `CaptureResult`

Các field quan trọng khi tích hợp:

```python
result.source
result.original_url
result.normalized_url
result.success
result.warnings
result.meta

result.screenshot_files
result.hero_image_url
result.hero_image_source
result.hero_image_file
result.article_image_urls
result.article_image_files
```

Quy ước xử lý:

- `success=False`: workflow lỗi mức chính, thường do browser/session/load page.
- `warnings` có thể có ngay cả khi `success=True`.
- `hero_image_url` có thể có nhưng `hero_image_file` rỗng nếu download bị tắt hoặc lỗi mềm.
- `article_image_files` có thể ít hơn `article_image_urls` nếu một số ảnh tải lỗi.

### Chụp có bình luận

```python
files = capturer.capture(
    url="https://www.facebook.com/permalink.php?story_fbid=123456",
    include_comments=True,
    max_comments=50  # Giới hạn 50 bình luận chính đầu tiên (0 = tất cả)
)
```

### Highlight từ khóa địa điểm

```python
files = capturer.capture(
    url="https://www.facebook.com/permalink.php?story_fbid=123456",
    highlight_keywords=["Hà Nội", "Sài Gòn", "Đà Nẵng"]
)
```

### Làm nổi bật một bình luận mục tiêu

```python
files = capturer.capture(
    url="https://www.facebook.com/permalink.php?story_fbid=123456&comment_id=555",
    highlight_target_comment=True
)
```

Bạn cũng có thể truyền `target_comment_id` trực tiếp:

```python
files = capturer.capture(
    url="https://www.facebook.com/permalink.php?story_fbid=123456",
    target_comment_id="555",
    highlight_target_comment=True
)
```

Tính năng này không crop riêng comment mục tiêu. Ảnh vẫn là khung chụp bình thường của bài viết/comment thread, nhưng comment đích sẽ được vẽ viền nhạt để nổi bật so với các comment xung quanh.

### Chụp Nhiều Comment ID Và Gom Chung Khung

```python
files = capturer.capture(
    url="https://www.facebook.com/permalink.php?story_fbid=123456",
    target_comment_ids=["555", "556", "900"],
    highlight_target_comment=True,
    capture_target_comment_frames=True
)
```

Khi `capture_target_comment_frames=True`, thư viện chỉ chụp các khung có chứa comment mục tiêu. Khung target sẽ được crop lại theo vùng comment thay vì giữ nguyên toàn bộ viewport, để comment mục tiêu nằm gọn trong ảnh và không bị cắt cụt viền. Nếu nhiều comment nằm đủ gần để cùng lọt trong một khung nhìn hiện tại, chúng sẽ được highlight trong cùng một ảnh và không chụp tách thêm ảnh khác.

### Đường dẫn tùy chỉnh

```python
files = capturer.capture(
    url="https://www.facebook.com/permalink.php?story_fbid=123456",
    output_dir="D:/MyScreenshots",
    use_date_structure=False  # Không dùng cấu trúc năm/tháng/ngày
)
```

### Debug Target Comment

Để kiểm tra chính xác node nào đang được match trong DOM, bạn có thể bật debug:

```yaml
comments:
  target_debug:
    enabled: true
    max_text_length: 240
    max_html_length: 700

highlight:
  target_comment:
    debug:
      enabled: true
```

Khi bật:
- log sẽ in `href` anchor match
- log sẽ in `anchor text`
- log sẽ in `innerText` preview của node được chọn
- log sẽ in `outerHTML` preview rút gọn
- log sẽ in `getBoundingClientRect()`
- khung comment mục tiêu sẽ chuyển sang style đỏ rõ hơn để dễ đối chiếu trên ảnh

## ⚙️ Cấu Hình

Chỉnh sửa file `config.yaml` để tùy chỉnh:

```yaml
browser:
  type: chrome              # Hiện tại chỉ hỗ trợ Chrome
  profile_path: ""          # Có thể để trống nếu truyền qua constructor
  window_size: [1920, 1080]  # Kích thước cửa sổ
  headless: false            # Chạy ẩn hay hiện giao diện
  chrome_binary: ""          # Đường dẫn chrome.exe (để trống = tự động)
                             # VD: C:/Program Files/Google/Chrome/Application/chrome.exe
  cleanup_existing_sessions: false  # Chỉ dọn session WebDriver cũ do tool tạo ra

session:
  fresh_session: false       # true = bỏ qua profile, mở session mới
  bootstrap_url: "https://www.facebook.com/"

  user_agent:
    enabled: false
    source: "file"           # file | sqlite
    path: ""                 # .txt/.json hoặc SQLite DB
    field: "user_agent"
    query: ""                # bắt buộc khi source = sqlite

  cookies:
    enabled: false
    source: "file"           # file | sqlite
    path: ""                 # JSON hoặc SQLite DB
    json_key: "cookies"
    query: ""                # bắt buộc khi source = sqlite

capture:
  scroll_pause: 2.0          # Thời gian đợi sau mỗi lần cuộn
  viewport_height: 1080      # Chiều cao mỗi phần chụp
  target_frame_margin: 40    # Lề dọc khi chụp riêng các target comment

highlight:
  background_color: "#FFFF00"  # Màu nền highlight
  text_color: "#000000"        # Màu chữ
  target_comment:
    border_color: "rgba(255, 255, 255, 0.85)"
    background_color: "rgba(255, 255, 255, 0.08)"
    border_width: 2
    border_radius: 14
    padding: 5
    debug:
      enabled: false
      border_color: "rgba(255, 64, 64, 0.95)"
      border_width: 3

comments:
  target_search_max_attempts: 12 # Số vòng thử mở rộng để tìm comment mục tiêu
  target_debug:
    enabled: false
    max_text_length: 240
    max_html_length: 700

output:
  format: "png"              # Định dạng ảnh
  base_dir: "screenshots"    # Thư mục gốc
```

### Cấu hình tối thiểu cho nhánh News

```yaml
browser:
  chrome_binary: "C:/.../chrome.exe"

news:
  default_mode: "full_header"
  viewport_only: true
  download_article_images: true
  max_article_images: 3
  image_download_timeout: 20
  image_max_size_mb: 5.0
  image_min_width: 200
  image_min_height: 150

output:
  base_dir: "screenshots"
```

Lưu ý:

- Với `news`, thường không cần `profile_path`.
- Với `facebook`, nên có `profile_path` hoặc bật `session.fresh_session` + inject cookies.
- Chrome binary và chromedriver phải tương thích.

### Đường dẫn output

Mặc định file được lưu theo cấu trúc:

```text
screenshots/YYYY/MM/DD/<normalized_url_folder>/
```

Ví dụ:

```text
screenshots/2026/04/18/vnexpress_net_example_article_html/
```

Tên file thường gặp:

- `full_header_001.png`
- `compact_001.png`
- `hero_001.jpg`
- `article_001.jpg`
- `article_002.jpg`

Nếu hệ khác cần thư mục riêng, truyền `output_dir` theo request hoặc đổi `output.base_dir` trong config.

## 🧪 Phát Triển

Chạy test:

```bash
python -m unittest tests.test_basic
```

Chạy script local:

```bash
python scripts/test_capture.py --url "<facebook-url>" --profile-path "<chrome-user-data-dir>"
python scripts/find_chrome_profile.py
```

Build package:

```bash
python -m pip install build
python -m build
```

### Fresh Session Với Cookies Và User-Agent

Bạn có thể mở browser bằng session sạch, không dùng Chrome profile cũ, rồi inject cookies/User-Agent từ file hoặc SQLite DB.

Ví dụ file JSON cookies:

```json
{
  "cookies": [
    {
      "name": "c_user",
      "value": "123456",
      "domain": ".facebook.com",
      "path": "/",
      "secure": true,
      "httpOnly": true,
      "sameSite": "Lax"
    }
  ]
}
```

Ví dụ file text user-agent:

```text
Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 Chrome/146.0 Safari/537.36
```

Ví dụ cấu hình:

```yaml
session:
  fresh_session: true
  defer_auth_until_required: true
  bootstrap_url: "https://www.facebook.com/"

  user_agent:
    enabled: true
    source: "file"
    path: "secrets/user_agent.txt"

  cookies:
    enabled: true
    source: "file"
    path: "secrets/facebook_cookies.json"
```

Ví dụ SQLite:

```yaml
session:
  fresh_session: true
  defer_auth_until_required: true

  user_agent:
    enabled: true
    source: "sqlite"
    path: "secrets/session.sqlite"
    query: "SELECT user_agent FROM browser_profiles WHERE profile_id = 1 LIMIT 1"
    field: "user_agent"

  cookies:
    enabled: true
    source: "sqlite"
    path: "secrets/session.sqlite"
    query: "SELECT name, value, domain, path, secure, http_only FROM cookies WHERE domain LIKE '%facebook.com%'"
```

Lưu ý:
- Nguồn `db` hiện được hỗ trợ theo dạng SQLite, vì thư viện dùng `sqlite3` có sẵn trong Python.
- Nếu dùng cookies từ database trình duyệt gốc, giá trị cookie cần là dữ liệu đã giải mã.
- Khi bật `fresh_session`, bạn có thể không cần truyền `profile_path` nếu cookies đủ để xác thực.
- Khi bật `defer_auth_until_required`, thư viện sẽ thử mở bài viết/comment ở anonymous session trước. Chỉ khi Facebook redirect sang login wall thì mới fallback sang cookies hoặc profile đã đăng nhập.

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
- `max_comments` (int): Số bình luận chính tối đa, 0 = tất cả (mặc định: 0)
- `show_address_bar` (bool): Hiển thị thanh địa chỉ (mặc định: True)
- `highlight_keywords` (list): Danh sách từ khóa cần tô sáng (mặc định: [])
- `target_comment_id` (str): ID bình luận mục tiêu cần làm nổi bật (mặc định: None)
- `target_comment_ids` (list): Danh sách ID bình luận mục tiêu cần làm nổi bật (mặc định: [])
- `highlight_target_comment` (bool): Vẽ khung quanh bình luận mục tiêu. Nếu để `None`, thư viện sẽ tự bật khi URL hoặc tham số đầu vào có target comment
- `capture_target_comment_frames` (bool): Chỉ chụp các khung có chứa target comment và gom các target gần nhau vào cùng ảnh. Nếu để `None`, thư viện sẽ tự bật khi có target comment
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
- `cleanup_existing_sessions` chỉ dọn các phiên WebDriver cũ do thư viện đã spawn, không kill Chrome toàn máy
- Public import được hỗ trợ là `social_news_screenshot`; package `src` chỉ được giữ lại để tương thích ngược
- `session.user_agent` hỗ trợ `value`, `file`, hoặc SQLite query; `session.cookies` hỗ trợ JSON file, `values`, hoặc SQLite query
- Nếu URL Facebook chứa `comment_id` hoặc `reply_comment_id`, thư viện có thể dùng chính ID đó làm bình luận mục tiêu để highlight
- Logic tìm comment hiện tại là: tìm `a[href]` chứa `comment_id`/`reply_comment_id`, rồi đi lên ancestor gần nhất có chứa `div[role="article"]`
- `comments.target_debug` dùng để log sâu hơn node target comment đã match
- `highlight.target_comment.debug` dùng để bật style highlight mạnh hơn khi debug

## 📄 License

MIT License, xem file [LICENSE](LICENSE).

## 🤝 Đóng Góp

Mọi đóng góp đều được chào đón! Vui lòng tạo issue hoặc pull request.

## 📧 Liên Hệ

Nếu có vấn đề, vui lòng tạo issue trên GitHub.
