# CONTEXT.md - Integration Contract For Social News Screenshot

## 1. Mục tiêu

Thư viện này cung cấp một API Python để:

- Chụp bài viết Facebook.
- Chụp phần đầu bài báo điện tử.
- Lấy ảnh đầu bài (`hero image`) và một số ảnh nội dung của bài báo.

Thiết kế hiện tại ưu tiên tích hợp như một thư viện backend nội bộ, không phải ứng dụng CLI độc lập. Hệ khác nên gọi qua Python API thay vì đọc file log hoặc thao tác trực tiếp với module con.

## 2. Public API ổn định

Package public:

```python
from social_news_screenshot import (
    FacebookScreenshot,
    SocialScreenshot,
    CaptureRequest,
    CaptureResult,
)
```

API khuyến nghị để tích hợp mới:

```python
SocialScreenshot.capture(request: CaptureRequest) -> CaptureResult
SocialScreenshot.capture_url(url: str, source: str = "auto", **options) -> CaptureResult
```

API cũ, chỉ nên dùng khi chỉ cần Facebook:

```python
FacebookScreenshot.capture(...) -> list[str]
```

## 3. CaptureRequest

`CaptureRequest` là hợp đồng đầu vào chính.

Field dùng chung:

- `url: str`
- `source: str = "auto"`
- `output_dir: Optional[str] = None`
- `use_date_structure: bool = True`
- `show_address_bar: bool = True`
- `keep_browser_open: bool = False`

Field cho Facebook:

- `include_comments: bool = False`
- `max_comments: int = 0`
- `highlight_keywords: Optional[list[str]] = None`
- `target_comment_id: Optional[str] = None`
- `target_comment_ids: Optional[list[str]] = None`
- `highlight_target_comment: Optional[bool] = None`
- `capture_target_comment_frames: Optional[bool] = None`

Field cho News:

- `news_mode: Optional[str] = None`
- `download_article_images: Optional[bool] = None`
- `max_article_images: Optional[int] = None`

Giá trị `source`:

- `auto`: route theo URL
- `facebook`
- `news`

Giá trị `news_mode`:

- `compact`
- `full_header`

## 4. CaptureResult

`CaptureResult` là hợp đồng đầu ra chính cho mọi nguồn.

Field chung:

- `source: str`
- `original_url: str`
- `normalized_url: str`
- `screenshot_files: list[str]`
- `success: bool`
- `warnings: list[str]`
- `meta: dict`

Field ảnh bài báo:

- `hero_image_url: Optional[str]`
- `hero_image_source: Optional[str]`
- `hero_image_file: Optional[str]`
- `article_image_urls: list[str]`
- `article_image_files: list[str]`

Quy ước:

- `success=False` nghĩa là workflow lỗi ở mức chính, thường do browser/session/page load.
- `warnings` chứa lỗi mềm; ví dụ lỗi tải ảnh nội dung không nhất thiết làm `success=False`.
- `screenshot_files` có thể rỗng nếu capture thất bại.
- `hero_image_url` có thể có nhưng `hero_image_file` rỗng nếu download bị tắt hoặc lỗi.
- `article_image_urls` và `article_image_files` không đảm bảo cùng số phần tử nếu có ảnh tải lỗi.

## 5. Kiến trúc tích hợp

Luồng chuẩn:

1. Hệ gọi tạo `SocialScreenshot(...)`.
2. Hệ gọi `capture()` hoặc `capture_url()`.
3. Router phân loại URL sang `facebook` hoặc `news`.
4. Workflow tương ứng chạy.
5. Kết quả được trả về dưới dạng `CaptureResult`.

Các tầng quan trọng:

- `src/social_screenshot.py`: public entrypoint.
- `src/core/models.py`: contract input/output.
- `src/core/orchestrator.py`: route workflow.
- `src/workflows/facebook_workflow.py`: luồng Facebook.
- `src/workflows/news_workflow.py`: luồng News.
- `src/news/image_pipeline.py`: lấy và tải ảnh bài báo.

Khi tích hợp, không nên gọi trực tiếp các module trong `src/news/*` hay `src/facebook_*` nếu không thật sự cần custom sâu.

## 6. Hành vi của nhánh News

### 6.1 Screenshot news

Workflow news hiện dùng Selenium + CDP clip capture.

Đặc điểm:

- viewport mobile-like theo `config.yaml`
- chụp đúng một khung viewport khi `news.viewport_only=true`
- vùng chụp được tính từ `h1` và metadata header
- không dùng nhánh hero-image-driven crop cho screenshot

### 6.2 Image pipeline news

Workflow news hiện hỗ trợ:

- lấy `hero image`
- lấy thêm `top N` ảnh nội dung
- tải ảnh về disk nếu bật config/request

Logic hiện tại:

- Hero ưu tiên từ `JSON-LD`, sau đó fallback DOM.
- Ảnh nội dung lấy trong vùng article, loại thumbnail/nav/header/footer.
- Với một số site như VnExpress, collector ưu tiên URL lớn hơn từ `data-image` hoặc `data-original-3x`.
- Downloader ưu tiên request JPEG; nếu server trả `webp/avif` thì convert local sang `.jpg`.

Giới hạn thực tế:

- Đây là heuristic, không phải parser tuyệt đối.
- Một số site gallery có thể cần adapter riêng nếu DOM thay đổi.
- `article_image_urls` hiện lấy top N theo heuristic, không phải toàn bộ ảnh trong bài.

## 7. Cấu hình tối thiểu để nhúng

Tối thiểu cần quan tâm:

```yaml
browser:
  headless: false
  chrome_binary: "C:/.../chrome.exe"
  profile_path: ""

output:
  base_dir: "screenshots"

news:
  default_mode: "full_header"
  download_article_images: true
  max_article_images: 3
```

Nếu chỉ tích hợp news:

- `profile_path` thường không bắt buộc.
- `chrome_binary` nên trỏ đúng binary tương thích với chromedriver.

Nếu tích hợp Facebook:

- cần `profile_path` đã đăng nhập, hoặc cấu hình `session.fresh_session + cookies/user_agent`.

## 8. Ví dụ tích hợp khuyến nghị

### 8.1 Gọi đồng bộ đơn giản

```python
from social_news_screenshot import SocialScreenshot

client = SocialScreenshot(
    profile_path="C:/Users/you/AppData/Local/Google/Chrome/User Data",
    config_file="config.yaml",
)

result = client.capture_url(
    url="https://vnexpress.net/some-article.html",
    source="auto",
    news_mode="full_header",
    download_article_images=True,
    max_article_images=3,
)

if not result.success:
    raise RuntimeError(result.warnings)

print(result.screenshot_files)
print(result.hero_image_file)
print(result.article_image_files)
```

### 8.2 Bọc thành service function

```python
from social_news_screenshot import SocialScreenshot, CaptureRequest

_client = SocialScreenshot(config_file="config.yaml")


def capture_social_or_news(url: str) -> dict:
    result = _client.capture(CaptureRequest(
        url=url,
        source="auto",
        news_mode="full_header",
        download_article_images=True,
        max_article_images=3,
    ))
    return {
        "success": result.success,
        "source": result.source,
        "normalized_url": result.normalized_url,
        "screenshots": result.screenshot_files,
        "hero_image": result.hero_image_file or result.hero_image_url,
        "article_images": result.article_image_files or result.article_image_urls,
        "warnings": result.warnings,
    }
```

## 9. Ứng xử lỗi khi tích hợp

Nên xử lý theo thứ tự:

1. Kiểm tra `result.success`.
2. Nếu `False`, log `warnings` và `meta`.
3. Nếu `True` nhưng `warnings` có dữ liệu, coi là partial success.
4. Không assume luôn có ảnh bài báo hoặc screenshot.

Khuyến nghị:

- log `result.meta`
- log `result.warnings`
- lưu `normalized_url`

## 10. Đường dẫn output

Mặc định:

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

Nếu hệ khác cần quản lý storage riêng, có 2 cách:

- truyền `output_dir` vào từng request
- đổi `output.base_dir` trong config

## 11. Nguyên tắc khi mở rộng

Nếu mở rộng thư viện để tích hợp vào chương trình khác, nên giữ:

- `SocialScreenshot` là public facade
- `CaptureRequest` và `CaptureResult` là contract ổn định
- logic site-specific chỉ thêm ở adapter, không fork workflow

Không nên:

- đọc file screenshot folder để suy luận kết quả thay cho `CaptureResult`
- gọi trực tiếp private helper trong workflow nếu không bắt buộc
- hardcode selector site ở ứng dụng ngoài thư viện

## 12. Trạng thái hiện tại

Thư viện hiện đã hỗ trợ:

- Facebook screenshot workflow
- News screenshot workflow
- News hero image download
- News top-N article image download

Điểm cần lưu ý khi tích hợp:

- Chrome/driver compatibility là điều kiện chạy quan trọng nhất
- một số bài báo dạng gallery vẫn có thể cần tinh chỉnh adapter theo site
- unit test pass không thay thế cho live test trên URL thật
