Bây giờ tôi có đủ toàn bộ thông tin cần thiết. Dưới đây là bản kế hoạch triển khai siêu chi tiết hoàn chỉnh.

---

# KẾ HOẠCH TRIỂN KHAI SIÊU CHI TIẾT
## Thư viện `vn-article-snap` — Python Library for Vietnamese News Article Capture

---

## PHẦN A — TỔNG QUAN DỰ ÁN

### A.1. Tên thư viện & triết lý

Tên chính thức: **`vn-article-snap`** (viết tắt `vnarsnap`). Triết lý thiết kế là "article-first, mobile-first": đầu vào chỉ cần một URL bài báo, đầu ra là một gói kết quả chuẩn hóa gồm screenshot phần đầu bài (theo viewport di động), URL ảnh minh họa chính, và metadata cơ bản. Thư viện không cố đọc hết toàn trang mà chỉ nhắm vào phần header biên tập của bài báo: tiêu đề, sapo, thời gian, ảnh minh họa chính. Đây là phần mà chuẩn Schema.org `NewsArticle`/`Article` coi là các tín hiệu quan trọng nhất (`headline`, `image`, `datePublished`), và cũng là phần mà Google khuyến nghị các nhà xuất bản đánh dấu rõ ràng nhất.

### A.2. Công nghệ nền tảng

Thư viện được xây trên **Playwright for Python** (async-first, hỗ trợ sync wrapper). Playwright được chọn vì ba lý do chính: khả năng emulate thiết bị di động thật sự (viewport, userAgent, touch, deviceScaleFactor) thông qua registry device descriptors tích hợp sẵn; khả năng chụp screenshot theo element (`locator.screenshot()`) hoặc theo clip area (`page.screenshot(clip={...})`); và cơ chế `page.add_locator_handler()` cho phép tự động xử lý overlay/popup mà không cần viết logic chờ phức tạp.

### A.3. Phạm vi Pha 1 (MVP)

Pha 1 nhắm tới việc xử lý đúng 60–70% các bài báo tiếng Việt từ các nguồn lớn. Bộ test ban đầu gồm 5 site: VnExpress, Tuổi Trẻ, Thanh Niên, VietnamNet, Dân Trí. Kết quả chấp nhận được ở Pha 1 là: screenshot phần đầu bài có chứa tiêu đề, và ảnh minh họa chính được trả về đúng (không phải logo, không phải avatar).

---

## PHẦN B — KIẾN TRÚC 3 LỚP CHI TIẾT

### B.1. Sơ đồ kiến trúc tổng thể

```
┌─────────────────────────────────────────────────────────────────┐
│                        PUBLIC API                               │
│   snap(url) → ArticleSnapResult                                 │
│   snap_batch(urls) → List[ArticleSnapResult]                    │
└──────────────┬──────────────────────────────────────────────────┘
               │
    ┌──────────▼──────────┐
    │   ORCHESTRATOR      │   ← Điều phối toàn bộ pipeline
    │   (snap_engine.py)  │
    └──┬───────┬──────┬───┘
       │       │      │
┌──────▼──┐ ┌─▼────────────┐ ┌──▼──────────────┐
│ LAYER 1 │ │   LAYER 2    │ │    LAYER 3      │
│ Page    │ │  Article     │ │  Crop Policy /  │
│ Loader  │ │  Detector /  │ │  Output         │
│         │ │  Extractor   │ │  Formatter      │
└─────────┘ └──────────────┘ └─────────────────┘
       │            │                  │
  ┌────▼────┐  ┌────▼─────┐    ┌──────▼──────┐
  │Adapters │  │Heuristic │    │ Quality     │
  │(site-   │  │Engine    │    │ Validator   │
  │specific)│  │          │    │             │
  └─────────┘  └──────────┘    └─────────────┘
```

### B.2. Layer 1 — Page Loader (`loader/`)

**Trách nhiệm**: Mở URL bằng Playwright, render trang ở viewport di động, chờ trang ổn định, dọn dẹp các phần tử gây nhiễu (popup, sticky bar, cookie banner, quảng cáo overlay), và trả về đối tượng `Page` sẵn sàng cho việc trích xuất và chụp.

**Module chi tiết**:

**`loader/browser_pool.py`** — Quản lý browser instance. Vì Playwright khởi động browser khá nặng, module này duy trì một pool gồm tối đa N browser context (mặc định N=3) để phục vụ batch processing. Mỗi context được tạo với device profile di động. Khi một task hoàn tất, context được trả về pool thay vì bị đóng. Pool cũng tự hủy context sau thời gian idle (mặc định 5 phút) để tránh rò rỉ bộ nhớ. Đây là async context manager, sử dụng `asyncio.Queue` nội bộ.

```python
# Pseudocode minh họa cấu trúc
class BrowserPool:
    def __init__(self, max_contexts=3, device_name="iPhone 14 Pro", idle_timeout=300):
        ...
    async def acquire(self) -> BrowserContext:
        ...
    async def release(self, ctx: BrowserContext):
        ...
    async def close_all(self):
        ...
```

**`loader/device_profiles.py`** — Định nghĩa các preset thiết bị di động. Playwright đã có registry device tích hợp sẵn (như `iPhone 13`, `iPhone 14 Pro`, `Pixel 7`...), nhưng module này bổ sung thêm các preset "ảo" tối ưu cho mục đích chụp báo: viewport 390×844 (iPhone 14 class), 393×873 (Pixel 7 class), và 360×800 (mid-range Android phổ biến ở VN). Mỗi preset gồm: `viewport`, `device_scale_factor`, `is_mobile`, `has_touch`, `user_agent`. Mặc định thư viện dùng `VNARSNAP_MOBILE_DEFAULT` = 390×844, `dpr=3`, `is_mobile=True`.

```python
DEVICE_PROFILES = {
    "iphone_14_pro": {
        "viewport": {"width": 393, "height": 852},
        "device_scale_factor": 3,
        "is_mobile": True,
        "has_touch": True,
        "user_agent": "Mozilla/5.0 (iPhone; CPU iPhone OS 17_0 like Mac OS X) ..."
    },
    "android_mid": {
        "viewport": {"width": 360, "height": 800},
        "device_scale_factor": 2,
        "is_mobile": True,
        "has_touch": True,
        "user_agent": "Mozilla/5.0 (Linux; Android 14; ...) ..."
    },
    "default": {  # Preset chính cho thư viện
        "viewport": {"width": 390, "height": 844},
        "device_scale_factor": 3,
        "is_mobile": True,
        "has_touch": True,
        "user_agent": "Mozilla/5.0 (iPhone; CPU iPhone OS 17_0 like Mac OS X) ..."
    }
}
```

**`loader/page_loader.py`** — Logic chính để load trang. Quy trình load gồm 7 bước tuần tự:

1. **Navigate**: `page.goto(url, wait_until="domcontentloaded", timeout=20000)`. Dùng `domcontentloaded` thay vì `networkidle` vì nhiều trang báo VN có quảng cáo liên tục request, khiến `networkidle` không bao giờ đạt được.

2. **Wait for article signal**: Chờ tối đa 5 giây cho selector `h1` hoặc `article` xuất hiện: `page.wait_for_selector("h1, article, [class*='title']", timeout=5000)`. Nếu timeout, vẫn tiếp tục (không throw error).

3. **Execute page cleanup** (gọi module `page_cleaner`): Xóa/ẩn các phần tử gây nhiễu.

4. **Trigger lazy-load for hero image**: Cuộn nhẹ xuống 300px rồi quay lại đầu trang để kích hoạt IntersectionObserver, sau đó đợi thêm 1.5 giây cho ảnh load.

5. **Wait for visual stability**: `page.wait_for_load_state("networkidle")` với timeout ngắn (3 giây), bỏ qua nếu timeout. Mục đích chỉ là đợi thêm một chút cho render ổn định.

6. **Hide remaining sticky elements**: Inject CSS ẩn tất cả phần tử `position: fixed` hoặc `position: sticky` ở top viewport (trừ article container).

7. **Return** đối tượng `LoadedPage` chứa: `page` (Playwright Page), `url_final` (sau redirect), `load_duration_ms`, `errors` (nếu có).

```python
@dataclass
class LoadedPage:
    page: Page
    url_final: str
    load_duration_ms: int
    domain: str
    errors: list[str]
```

**`loader/page_cleaner.py`** — Module dọn dẹp trang. Đây là module quan trọng để screenshot sạch. Logic cleanup gồm 3 chiến lược chạy nối tiếp:

*Chiến lược 1 — Locator Handler (proactive)*: Sử dụng `page.add_locator_handler()` đăng ký trước các overlay phổ biến. Các pattern gồm: button chứa text "Đồng ý", "Chấp nhận", "Accept", "Close", "×", "Đóng"; các element có role `dialog` hoặc `alertdialog`; các element có class chứa "cookie", "consent", "popup", "overlay", "modal". Khi phát hiện, handler sẽ click nút đóng hoặc ẩn cả overlay.

*Chiến lược 2 — CSS injection (reactive)*: Inject style sheet ẩn các phần tử phổ biến gây nhiễu:

```css
/* Inject via page.add_style_tag() */
[class*="cookie-banner"], [class*="consent"],
[id*="cookie"], [id*="consent"],
[class*="popup"]:not(article *), [class*="modal"]:not(article *),
[class*="sticky-header"], [class*="fixed-header"],
[class*="ad-"], [class*="adsbygoogle"],
[data-ad], [id*="google_ads"],
.interstitial, .overlay-backdrop,
[class*="subscribe-wall"], [class*="paywall-prompt"] {
    display: none !important;
    visibility: hidden !important;
}

/* Ẩn tất cả fixed/sticky elements ở top viewport trừ article */
body > *[style*="position: fixed"],
body > *[style*="position: sticky"] {
    display: none !important;
}
```

*Chiến lược 3 — JS evaluation (surgical)*: Chạy JavaScript trong page để tìm và ẩn cụ thể các element có `position: fixed` hoặc `position: sticky` mà `getBoundingClientRect().top < 100`:

```javascript
// Chạy qua page.evaluate()
document.querySelectorAll('*').forEach(el => {
    const style = getComputedStyle(el);
    const rect = el.getBoundingClientRect();
    if ((style.position === 'fixed' || style.position === 'sticky') 
        && rect.top < 100 
        && !el.closest('article') 
        && !el.querySelector('h1')) {
        el.style.display = 'none';
    }
});
```

### B.3. Layer 2 — Article Detector / Extractor (`extractor/`)

**Trách nhiệm**: Phân tích trang đã load để xác định: (a) vùng header bài báo (chứa tiêu đề, sapo, thời gian, ảnh minh họa), (b) URL ảnh minh họa chính, (c) metadata cơ bản. Sử dụng chiến lược nhiều tầng (multi-tier) với thứ tự ưu tiên rõ ràng.

**Module chi tiết**:

**`extractor/structured_data.py`** — Trích xuất JSON-LD và Microdata. Đây là tier ưu tiên cao nhất. Module chạy JavaScript trong page để thu thập tất cả `<script type="application/ld+json">`, parse JSON, lọc lấy các object có `@type` là `NewsArticle`, `Article`, `ReportageNewsArticle`, hoặc `BlogPosting`. Từ object tìm được, trích xuất:

```python
@dataclass
class StructuredArticleData:
    headline: str | None          # từ "headline"
    description: str | None       # từ "description" hoặc "abstract"
    image_urls: list[str]         # từ "image" (có thể là string, list, hoặc ImageObject)
    date_published: str | None    # từ "datePublished"
    date_modified: str | None     # từ "dateModified"
    author: str | None            # từ "author.name"
    publisher_name: str | None    # từ "publisher.name"
    publisher_logo: str | None    # từ "publisher.logo.url"
    article_body: str | None      # từ "articleBody" (thường chỉ đoạn đầu)
    confidence: float             # 0.0 - 1.0, dựa trên số trường có dữ liệu
```

Xử lý edge case: trường `image` trong JSON-LD có thể là string URL đơn, mảng string, object `ImageObject` có trường `url`, hoặc mảng `ImageObject`. Module cần chuẩn hóa tất cả các dạng này thành `list[str]`. Nếu `image` là `ImageObject`, ưu tiên lấy URL có `width` ≥ 600px (Google khuyến nghị ảnh đại diện ≥ 696px wide).

**`extractor/meta_tags.py`** — Fallback sang Open Graph và Twitter Card. Nếu structured data không có hoặc thiếu trường `image`, module này đọc các meta tag:

```
og:title, og:description, og:image, og:image:width, og:image:height
twitter:title, twitter:description, twitter:image
meta[name="description"]
meta[name="author"]
meta[property="article:published_time"]
meta[property="article:modified_time"]
```

Trả về cùng format `StructuredArticleData` với `confidence` thấp hơn (0.6 thay vì 0.9 cho JSON-LD).

**`extractor/dom_heuristic.py`** — Nhận diện vùng header bài báo trong DOM. Đây là module phức tạp nhất và là "trái tim" của thư viện. Logic nhận diện chạy theo 6 bước:

*Bước 1 — Tìm h1 (anchor chính)*: Tìm `h1` đầu tiên trong trang. Nếu có nhiều `h1`, chọn `h1` có nội dung text dài nhất (thường là tiêu đề bài, không phải logo). Nếu không có `h1`, tìm phần tử có class/id chứa "title", "headline" và có tag `h2` hoặc `h3`. Xác thực bằng cách so sánh text của element này với `headline` từ structured data (nếu có) — nếu khớp ≥ 70% (fuzzy match), confidence tăng.

*Bước 2 — Tìm article container*: Từ `h1`, đi ngược DOM tree lên tối đa 5 cấp cha để tìm phần tử `<article>`, hoặc phần tử có role `"article"`, hoặc phần tử có class/id chứa "article", "post", "content", "story", "detail". Đây là container chứa toàn bộ phần đầu bài.

*Bước 3 — Tìm sapo/description element*: Trong phạm vi article container, tìm phần tử đáp ứng điều kiện: nằm ngay sau `h1` (trong DOM order), là `<p>` hoặc `<div>` hoặc `<h2>`, có class/id chứa "sapo", "description", "summary", "excerpt", "lead", "abstract", "chapeau", và có text length 50–500 ký tự. Nếu không tìm được bằng class, lấy `<p>` đầu tiên sau `h1` có text ≥ 50 ký tự.

*Bước 4 — Tìm thời gian đăng*: Tìm phần tử `<time>` gần `h1`, hoặc phần tử có class/id chứa "date", "time", "publish", "timestamp". Ưu tiên `<time datetime="...">` vì có giá trị machine-readable.

*Bước 5 — Tìm ảnh minh họa chính (trong DOM)*: Logic chi tiết ở section riêng bên dưới (B.4).

*Bước 6 — Xác định bounding box vùng header*: Sau khi tìm được các element, tính bounding box bao trùm:
- Top: `min(h1.top - 10px, time_element.top)` (lấy cạnh trên cao nhất)
- Bottom: `max(sapo.bottom, hero_image.bottom)` (lấy cạnh dưới thấp nhất)
- Left: 0
- Right: viewport width

Trả về:
```python
@dataclass
class ArticleHeader:
    h1_element: Locator | None
    sapo_element: Locator | None
    time_element: Locator | None
    hero_image_element: Locator | None
    article_container: Locator | None
    bounding_box: dict  # {"x": float, "y": float, "width": float, "height": float}
    elements_found: list[str]  # ["h1", "sapo", "time", "hero_image"]
    confidence: float
```

**`extractor/hero_image.py`** — Module chuyên biệt cho việc tìm ảnh minh họa chính. Đây là thành phần riêng vì logic phức tạp và có nhiều fallback.

### B.4. Chiến lược tìm ảnh minh họa chính (Priority Cascade)

Ảnh minh họa chính được tìm theo **7 tầng ưu tiên** (dừng ngay khi tìm thấy kết quả hợp lệ):

**Tier 1 — JSON-LD `image`** (confidence: 0.95): Lấy URL đầu tiên từ structured data. Validation: URL phải trả về status 200, content-type phải là image/*, kích thước ≥ 200×200px (kiểm tra qua `naturalWidth`/`naturalHeight` nếu ảnh đã render trong DOM).

**Tier 2 — `og:image`** (confidence: 0.85): Từ meta tag Open Graph. Thường là ảnh thumbnail chất lượng tốt, được tối ưu cho chia sẻ mạng xã hội. Validation tương tự Tier 1.

**Tier 3 — `<figure>` đầu tiên trong article container** (confidence: 0.80): Nhiều báo VN dùng `<figure>` chứa `<img>` + `<figcaption>` cho ảnh minh họa chính. Tìm `<figure>` đầu tiên nằm giữa `h1` và đoạn text body đầu tiên (hoặc trong vòng 800px phía dưới `h1`).

**Tier 4 — `<img>` lớn nhất gần h1** (confidence: 0.70): Quét tất cả `<img>` trong phạm vi từ `h1.top - 200px` đến `h1.bottom + 800px`. Lọc: `naturalWidth` ≥ 300px, `naturalHeight` ≥ 200px, aspect ratio 0.5–3.0, không phải ảnh trong `<header>` site (tránh logo), không phải ảnh có src chứa "logo", "icon", "avatar", "author", "ad", "banner", "sprite", "pixel". Chọn ảnh có diện tích render lớn nhất.

**Tier 5 — `<img>` với `data-src` / `data-original` / `srcset`** (confidence: 0.65): Xử lý lazy-load. Nhiều báo VN dùng `data-src` hoặc `data-original` thay vì `src` cho ảnh chưa load. Module kiểm tra các attribute này trên `<img>` gần `h1`.

**Tier 6 — Background image CSS** (confidence: 0.50): Một số site (đặc biệt site dùng framework hiện đại) đặt ảnh minh họa trong `background-image` CSS. Quét element gần `h1` có `background-image` chứa URL ảnh thật (không phải gradient hay data URI nhỏ).

**Tier 7 — `twitter:image`** (confidence: 0.45): Fallback cuối cùng từ Twitter Card meta.

**Validation chung cho tất cả tier**: Mỗi URL ảnh tìm được phải qua bộ lọc phủ định:

```python
IMAGE_BLACKLIST_PATTERNS = [
    r"logo", r"icon", r"favicon", r"sprite",
    r"avatar", r"author", r"pixel", r"tracking",
    r"1x1", r"spacer", r"blank", r"placeholder",
    r"ads?[\-_/]", r"banner[\-_]?ad", r"adsbygoogle",
    r"facebook\.com/tr", r"google-analytics",
    r"\.gif$",  # thường là tracking pixel (trừ khi kích thước lớn)
]
```

Và phải qua bộ lọc khẳng định: kích thước render ≥ 200×150px, hoặc URL chứa dấu hiệu ảnh nội dung (đuôi `.jpg`, `.jpeg`, `.png`, `.webp` với path chứa segment giống ID bài hoặc ngày tháng).

```python
@dataclass
class HeroImageResult:
    url: str
    source_tier: str           # "json_ld", "og", "figure", "img_nearest", etc.
    width: int | None
    height: int | None
    alt_text: str | None
    caption: str | None        # từ figcaption nếu có
    confidence: float
    dom_element: Locator | None  # để chụp screenshot nếu cần
```

### B.5. Layer 3 — Crop Policy / Output Formatter (`output/`)

**Trách nhiệm**: Từ thông tin vùng header bài báo (Layer 2) và trang đã render (Layer 1), quyết định chụp screenshot như thế nào và format kết quả đầu ra.

**`output/crop_policy.py`** — Định nghĩa và thực thi chính sách crop. Hai chế độ:

*Chế độ "compact"*: Chụp vùng từ `h1.top - padding_top` đến `sapo.bottom + padding_bottom`. Nếu ảnh minh họa nằm giữa h1 và sapo, nó tự động được bao gồm. Nếu ảnh nằm dưới sapo, chỉ bao gồm 30% chiều cao ảnh (peek preview). Padding mặc định: top=16px, bottom=24px, left=0, right=0. Output tối đa: viewport_width × 900px (đảm bảo compact).

```python
class CropPolicy:
    COMPACT = "compact"
    FULL_HEADER = "full_header"
    
    @staticmethod
    def compute_clip(
        mode: str,
        header: ArticleHeader,
        viewport_width: int,
        max_height: int = 1200
    ) -> dict:
        """Returns {"x": ..., "y": ..., "width": ..., "height": ...} for page.screenshot(clip=...)"""
```

*Chế độ "full_header"*: Chụp từ `h1.top - padding_top` đến `max(sapo.bottom, hero_image.bottom) + padding_bottom`. Bao gồm toàn bộ ảnh minh họa chính. Output tối đa: viewport_width × 1600px. Nếu vùng header vượt quá max_height, crop tại max_height và đánh dấu `is_truncated=True`.

*Fallback khi không nhận diện được header*: Nếu Layer 2 không tìm được `h1` (confidence < 0.3), chuyển sang chiến lược "smart viewport crop": chụp viewport đầu tiên (390×844) nhưng loại bỏ 60px đầu (thường là header site) và lấy từ pixel 60 đến pixel 844.

**`output/screenshotter.py`** — Thực hiện chụp screenshot. Gọi Playwright screenshot API với các tham số tối ưu:

```python
async def capture_header_screenshot(
    page: Page,
    clip: dict,
    format: str = "png",  # hoặc "jpeg"
    quality: int = 90,     # chỉ áp dụng cho jpeg
) -> bytes:
    # Cuộn đến vùng cần chụp trước (đảm bảo render)
    await page.evaluate(f"window.scrollTo(0, {clip['y'] - 50})")
    await page.wait_for_timeout(300)  # đợi render sau scroll
    
    # Chụp
    screenshot_bytes = await page.screenshot(
        clip=clip,
        type=format,
        quality=quality if format == "jpeg" else None,
        animations="disabled",  # tắt animation để ảnh tĩnh
    )
    return screenshot_bytes
```

Một phương án bổ sung là chụp theo element: nếu tìm được `article_container` rõ ràng và container đó bao đúng vùng header, dùng `article_container.screenshot()` trực tiếp. Ưu điểm: tự động crop sát content, không cần tính clip thủ công. Nhược điểm: nếu container bao cả body bài thì ảnh sẽ quá dài — lúc đó phải fallback về clip-based.

**`output/image_downloader.py`** — Download ảnh minh họa chính. Sau khi Layer 2 trả về `HeroImageResult`, module này download ảnh thực sự:

```python
async def download_hero_image(
    hero: HeroImageResult,
    page: Page,           # dùng page context để bypass CORS/referrer
    output_dir: Path | None = None,
    max_size_mb: float = 5.0,
) -> HeroImageDownloaded:
    """
    Download ảnh. Ưu tiên dùng page.request (trong browser context)
    để tận dụng cookies/referrer. Fallback sang httpx nếu cần.
    """
```

**`output/result.py`** — Định nghĩa output object cuối cùng:

```python
@dataclass
class ArticleSnapResult:
    # Metadata
    url: str                          # URL gốc
    url_final: str                    # URL sau redirect
    title: str | None                 # Tiêu đề bài báo
    description: str | None           # Sapo/mô tả
    published_at: str | None          # ISO 8601 datetime
    author: str | None
    site_name: str | None             # "VnExpress", "Tuổi Trẻ", etc.
    
    # Hero image
    hero_image_url: str | None        # URL ảnh minh họa chính
    hero_image_source: str | None     # "json_ld", "og", "figure", etc.
    hero_image_bytes: bytes | None    # Ảnh đã download (optional)
    hero_image_path: Path | None      # Path nếu đã save to disk
    hero_image_caption: str | None
    
    # Screenshot
    screenshot_bytes: bytes | None
    screenshot_path: Path | None
    screenshot_mode: str              # "compact" hoặc "full_header"
    screenshot_dimensions: tuple[int, int] | None  # (width, height)
    
    # Quality signals
    confidence_score: float           # 0.0 - 1.0, tổng hợp từ các layer
    elements_detected: list[str]      # ["h1", "sapo", "time", "hero_image"]
    warnings: list[str]               # ["popup_detected", "lazy_load_timeout", etc.]
    extraction_method: str            # "structured_data", "heuristic", "fallback"
    
    # Timing
    total_duration_ms: int
    load_duration_ms: int
    extract_duration_ms: int
    capture_duration_ms: int
```

---

## PHẦN C — HỆ THỐNG ADAPTER CHO SITE CỤ THỂ

### C.1. Kiến trúc Plugin

Mỗi adapter là một class kế thừa `BaseSiteAdapter` và được đăng ký tự động thông qua decorator:

```python
class BaseSiteAdapter:
    """Override bất kỳ method nào cần customize cho site cụ thể."""
    
    DOMAIN_PATTERNS: list[str] = []  # ["vnexpress.net", "*.vnexpress.net"]
    
    def match(self, url: str) -> bool:
        """Kiểm tra URL có thuộc site này không."""
        ...
    
    async def pre_cleanup(self, page: Page) -> None:
        """Chạy trước page_cleaner chung."""
        pass
    
    async def post_cleanup(self, page: Page) -> None:
        """Chạy sau page_cleaner chung."""
        pass
    
    def customize_h1_selector(self) -> str | None:
        """Override selector h1 nếu site dùng cấu trúc khác."""
        return None
    
    def customize_sapo_selector(self) -> str | None:
        """Override selector sapo."""
        return None
    
    def customize_hero_image_selector(self) -> str | None:
        """Override selector ảnh minh họa chính."""
        return None
    
    def customize_article_container_selector(self) -> str | None:
        return None


# Registry tự động
_ADAPTER_REGISTRY: dict[str, type[BaseSiteAdapter]] = {}

def register_adapter(cls):
    for pattern in cls.DOMAIN_PATTERNS:
        _ADAPTER_REGISTRY[pattern] = cls
    return cls

def get_adapter(url: str) -> BaseSiteAdapter | None:
    domain = extract_domain(url)
    for pattern, adapter_cls in _ADAPTER_REGISTRY.items():
        if domain_matches(domain, pattern):
            return adapter_cls()
    return None
```

### C.2. Adapter cụ thể cho Pha 1

**`adapters/vnexpress.py`**:
```python
@register_adapter
class VnExpressAdapter(BaseSiteAdapter):
    DOMAIN_PATTERNS = ["vnexpress.net"]
    
    async def pre_cleanup(self, page):
        # VnExpress có quảng cáo top banner rất phổ biến
        await page.evaluate("""
            document.querySelectorAll('.header_ads_498, .ads_wrapper, #adsTop')
                .forEach(el => el.remove());
        """)
    
    def customize_h1_selector(self):
        return "h1.title-detail"
    
    def customize_sapo_selector(self):
        return "p.description"
    
    def customize_hero_image_selector(self):
        return "article.fck_detail picture img, article.fck_detail figure img"
    
    def customize_article_container_selector(self):
        return "section.section.page-detail"
```

**`adapters/tuoitre.py`**:
```python
@register_adapter
class TuoiTreAdapter(BaseSiteAdapter):
    DOMAIN_PATTERNS = ["tuoitre.vn"]
    
    async def pre_cleanup(self, page):
        # Tuổi Trẻ có sticky header và popup subscription
        await page.evaluate("""
            document.querySelectorAll('#sticker-header, .VCSortableIn498')
                .forEach(el => el.remove());
        """)
    
    def customize_h1_selector(self):
        return "h1.detail-title"
    
    def customize_sapo_selector(self):
        return "h2.detail-sapo"
    
    def customize_hero_image_selector(self):
        return ".detail-content figure img"
```

**`adapters/thanhnien.py`**:
```python
@register_adapter
class ThanhNienAdapter(BaseSiteAdapter):
    DOMAIN_PATTERNS = ["thanhnien.vn"]
    
    def customize_h1_selector(self):
        return "h1.detail__title"
    
    def customize_sapo_selector(self):
        return "div.detail__summary"
    
    def customize_hero_image_selector(self):
        return "div.detail__content figure img, div.detail__top figure img"
```

**`adapters/vietnamnet.py`** và **`adapters/dantri.py`**: Cấu trúc tương tự, override selector đặc thù.

### C.3. Quy trình tích hợp Adapter vào Pipeline

Trong `snap_engine.py` (Orchestrator):

```python
async def snap(url: str, mode: str = "full_header") -> ArticleSnapResult:
    adapter = get_adapter(url)  # Có thể None nếu site chưa có adapter
    
    # Layer 1: Load
    async with browser_pool.acquire() as ctx:
        page = await ctx.new_page()
        
        if adapter:
            await adapter.pre_cleanup(page)
        
        loaded = await page_loader.load(page, url)
        await page_cleaner.clean(page)
        
        if adapter:
            await adapter.post_cleanup(page)
        
        # Layer 2: Extract
        structured = await structured_data.extract(page)
        meta = await meta_tags.extract(page)
        
        header = await dom_heuristic.detect_header(
            page,
            h1_selector=adapter.customize_h1_selector() if adapter else None,
            sapo_selector=adapter.customize_sapo_selector() if adapter else None,
            hero_selector=adapter.customize_hero_image_selector() if adapter else None,
            container_selector=adapter.customize_article_container_selector() if adapter else None,
        )
        
        hero = await hero_image.find(
            page, structured, meta, header,
            custom_selector=adapter.customize_hero_image_selector() if adapter else None,
        )
        
        # Layer 3: Output
        clip = crop_policy.compute_clip(mode, header, viewport_width=390)
        screenshot = await screenshotter.capture(page, clip)
        hero_downloaded = await image_downloader.download(hero, page) if hero else None
        
        # Assemble result
        result = assemble_result(url, loaded, structured, meta, header, hero, hero_downloaded, screenshot, mode)
        
    return result
```

---

## PHẦN D — CẤU TRÚC THƯ MỤC DỰ ÁN

```
vn-article-snap/
├── pyproject.toml                  # Project metadata, dependencies
├── README.md
├── LICENSE
├── .github/
│   └── workflows/
│       ├── ci.yml                  # Lint + unit tests
│       └── integration.yml         # Integration tests (thực tế chạy browser)
│
├── src/
│   └── vnarsnap/
│       ├── __init__.py             # Public API: snap(), snap_batch()
│       ├── py.typed                # PEP 561 marker
│       ├── _version.py             # Version string
│       │
│       ├── config.py               # Global config & defaults
│       ├── snap_engine.py          # Orchestrator chính
│       │
│       ├── loader/
│       │   ├── __init__.py
│       │   ├── browser_pool.py     # Browser context pool management
│       │   ├── device_profiles.py  # Mobile device presets
│       │   ├── page_loader.py      # Page loading & stabilization
│       │   └── page_cleaner.py     # Popup/ad/overlay cleanup
│       │
│       ├── extractor/
│       │   ├── __init__.py
│       │   ├── structured_data.py  # JSON-LD / Microdata extraction
│       │   ├── meta_tags.py        # OG / Twitter Card extraction
│       │   ├── dom_heuristic.py    # DOM-based header detection
│       │   └── hero_image.py       # Hero image finder (7-tier)
│       │
│       ├── output/
│       │   ├── __init__.py
│       │   ├── crop_policy.py      # Crop mode logic
│       │   ├── screenshotter.py    # Screenshot capture
│       │   ├── image_downloader.py # Hero image download
│       │   └── result.py           # ArticleSnapResult dataclass
│       │
│       ├── adapters/
│       │   ├── __init__.py         # Registry & base class
│       │   ├── _base.py            # BaseSiteAdapter
│       │   ├── vnexpress.py
│       │   ├── tuoitre.py
│       │   ├── thanhnien.py
│       │   ├── vietnamnet.py
│       │   └── dantri.py
│       │
│       ├── quality/
│       │   ├── __init__.py
│       │   ├── validator.py        # Screenshot quality checks
│       │   └── scoring.py          # Confidence score calculation
│       │
│       └── utils/
│           ├── __init__.py
│           ├── url_utils.py        # Domain extraction, URL normalization
│           ├── text_utils.py       # Fuzzy matching, text cleaning
│           └── image_utils.py      # Basic image analysis (PIL)
│
├── tests/
│   ├── unit/
│   │   ├── test_structured_data.py
│   │   ├── test_meta_tags.py
│   │   ├── test_dom_heuristic.py
│   │   ├── test_hero_image.py
│   │   ├── test_crop_policy.py
│   │   ├── test_url_utils.py
│   │   └── fixtures/               # HTML snapshots cho unit test
│   │       ├── vnexpress_article.html
│   │       ├── tuoitre_article.html
│   │       └── ...
│   │
│   ├── integration/
│   │   ├── test_snap_live.py       # Test với URL thật (cần network)
│   │   ├── test_batch.py
│   │   └── conftest.py             # Shared fixtures (browser setup)
│   │
│   └── visual/
│       ├── test_screenshot_quality.py
│       └── golden/                  # Golden screenshot files for comparison
│
├── examples/
│   ├── basic_usage.py
│   ├── batch_capture.py
│   └── custom_adapter.py
│
└── docs/
    ├── architecture.md
    ├── adding_adapters.md
    └── troubleshooting.md
```

---

## PHẦN E — FLOW XỬ LÝ CHUẨN (CHI TIẾT TỪNG BƯỚC)

### E.1. Sequence Diagram dạng text

```
User calls snap(url="https://vnexpress.net/bai-bao-123.html", mode="full_header")
│
├─ 1. snap_engine: get_adapter(url) → VnExpressAdapter
│
├─ 2. snap_engine: browser_pool.acquire() → BrowserContext (mobile viewport 390×844)
│      └─ context created with: device_profiles.DEVICE_PROFILES["default"]
│
├─ 3. snap_engine: ctx.new_page() → Page
│
├─ 4. snap_engine: adapter.pre_cleanup(page)
│      └─ VnExpressAdapter: (no-op at this stage, page not loaded yet)
│
├─ 5. page_loader.load(page, url)
│      ├─ 5a. page.goto(url, wait_until="domcontentloaded", timeout=20000)
│      ├─ 5b. page.wait_for_selector("h1, article", timeout=5000)
│      ├─ 5c. (defer cleanup to next step)
│      ├─ 5d. Scroll 300px down, wait 500ms, scroll back to top
│      ├─ 5e. page.wait_for_load_state("networkidle", timeout=3000) — ignore timeout
│      └─ Returns LoadedPage(url_final="...", domain="vnexpress.net", ...)
│
├─ 6. page_cleaner.clean(page)
│      ├─ 6a. Register locator handlers for common overlays
│      ├─ 6b. Inject CSS to hide ad/cookie/sticky elements
│      └─ 6c. JS evaluation: hide fixed elements at top
│
├─ 7. adapter.post_cleanup(page)
│      └─ VnExpressAdapter: remove .header_ads_498, .ads_wrapper, #adsTop
│
├─ 8. structured_data.extract(page)
│      └─ Parse JSON-LD → StructuredArticleData(headline="...", image=["..."], ...)
│
├─ 9. meta_tags.extract(page)
│      └─ Read og:title, og:image, etc. → StructuredArticleData(...)
│
├─ 10. dom_heuristic.detect_header(page, h1_selector="h1.title-detail", ...)
│       ├─ 10a. Find h1 → "h1.title-detail" ✓
│       ├─ 10b. Find article container → "section.section.page-detail" ✓
│       ├─ 10c. Find sapo → "p.description" ✓
│       ├─ 10d. Find time → <span class="date"> ✓
│       ├─ 10e. Compute bounding box → {x:0, y:120, width:390, height:680}
│       └─ Returns ArticleHeader(confidence=0.92, elements_found=["h1","sapo","time"])
│
├─ 11. hero_image.find(page, structured, meta, header, ...)
│       ├─ Tier 1: JSON-LD image → "https://i1-vnexpress.vnecdn.net/..." ✓
│       ├─ Validate: URL reachable, size ≥ 200×200 ✓
│       └─ Returns HeroImageResult(url="...", source_tier="json_ld", confidence=0.95)
│
├─ 12. crop_policy.compute_clip("full_header", header, viewport_width=390)
│       └─ clip = {x:0, y:110, width:390, height:700}
│
├─ 13. screenshotter.capture(page, clip)
│       ├─ Scroll to clip.y - 50
│       ├─ Wait 300ms
│       ├─ page.screenshot(clip=clip, type="png", animations="disabled")
│       └─ Returns bytes (PNG image)
│
├─ 14. image_downloader.download(hero, page)
│       └─ Download hero image bytes via page.request context
│
├─ 15. assemble_result(...) → ArticleSnapResult
│       ├─ title: "Việt - Trung ra tuyên bố chung..."
│       ├─ hero_image_url: "https://i1-vnexpress.vnecdn.net/..."
│       ├─ screenshot_bytes: <PNG bytes>
│       ├─ confidence_score: 0.93
│       └─ ...
│
└─ 16. browser_pool.release(ctx)
```

---

## PHẦN F — BỘ HEURISTIC NHẬN DIỆN ĐẦU BÀI (CHI TIẾT)

### F.1. Bảng trọng số Confidence

| Tín hiệu | Trọng số | Mô tả |
|---|---|---|
| JSON-LD có `headline` khớp `h1` text (≥70% fuzzy) | +0.25 | Xác nhận chắc chắn đây là trang bài báo |
| JSON-LD có `image` hợp lệ | +0.15 | Ảnh minh họa tin cậy |
| `h1` tìm thấy trong article container | +0.20 | Anchor chính xác định |
| Sapo tìm thấy (50–500 ký tự, gần h1) | +0.10 | Header đầy đủ |
| Time element tìm thấy | +0.05 | Metadata thời gian |
| Article container rõ ràng (`<article>` hoặc class "article") | +0.10 | Phạm vi DOM rõ |
| Hero image nằm trong phạm vi header (≤800px dưới h1) | +0.10 | Layout chuẩn |
| Adapter site-specific match | +0.05 | Selector đã được verify |
| **Tổng tối đa** | **1.00** | |

| Tín hiệu phủ định | Trừ điểm |
|---|---|
| Không tìm thấy h1 | -0.40 |
| h1 text < 10 ký tự | -0.15 |
| Không có article container | -0.10 |
| Ảnh minh họa là logo/icon (phát hiện bởi blacklist) | -0.15 |
| Trang có paywall overlay không đóng được | -0.20 |

### F.2. Thuật toán Fuzzy Match tiêu đề

So sánh `headline` từ JSON-LD với `h1` text trong DOM, dùng normalized Levenshtein distance. Trước khi so sánh: strip HTML entities, lowercase, collapse whitespace, remove trailing punctuation. Ngưỡng match: ≥ 0.70 (cho phép JSON-LD và DOM text khác nhau nhẹ do HTML encoding hoặc truncation).

```python
def fuzzy_title_match(structured_headline: str, dom_h1_text: str) -> float:
    a = normalize_text(structured_headline)
    b = normalize_text(dom_h1_text)
    if not a or not b:
        return 0.0
    # Nếu một bên là substring của bên kia → match cao
    if a in b or b in a:
        return 0.95
    # Levenshtein ratio
    return 1.0 - (levenshtein_distance(a, b) / max(len(a), len(b)))
```

---

## PHẦN G — DANH SÁCH TEST CASE THỰC TẾ

### G.1. Test URLs cho từng site (Pha 1)

| # | Site | URL mẫu | Đặc điểm cần test |
|---|---|---|---|
| 1 | VnExpress | Bài thời sự (có ảnh TTXVN) | Ảnh đầu bài, sapo rõ ràng |
| 2 | VnExpress | Bài infographic/video | Hero media là video, cần fallback |
| 3 | VnExpress | Bài ảnh (photo gallery) | Nhiều ảnh, cần chọn đúng ảnh đầu |
| 4 | Tuổi Trẻ | Bài thời sự tiêu chuẩn | Sticky header cần ẩn |
| 5 | Tuổi Trẻ | Bài có slideshow đầu bài | Hero image trong slider |
| 6 | Thanh Niên | Bài thời sự | Layout 2 cột trên desktop, 1 cột mobile |
| 7 | Thanh Niên | Bài video | Video player thay vì ảnh |
| 8 | VietnamNet | Bài tiêu chuẩn | Quảng cáo giữa bài |
| 9 | VietnamNet | Bài dạng timeline | Layout đặc biệt |
| 10 | Dân Trí | Bài tiêu chuẩn | Popup mời tải app |
| 11 | Dân Trí | Bài sống/giải trí | Nhiều ảnh embed |
| 12 | Zing (ZNews) | Bài tiêu chuẩn | Ảnh full-width |
| 13 | Báo Chính phủ | Bài chính thống | Ít quảng cáo, layout đơn giản |
| 14 | BBC Vietnamese | Bài quốc tế | Layout khác hẳn báo VN |
| 15 | VTV News | Bài có video embed | Video đầu bài |

### G.2. Test Case cho Edge Cases

| # | Tình huống | Input | Expected Output |
|---|---|---|---|
| EC-1 | URL redirect (HTTP→HTTPS, www→non-www) | URL cũ có redirect | `url_final` đúng, screenshot OK |
| EC-2 | Trang 404 | URL bài đã bị xóa | `confidence_score = 0.0`, `warnings: ["page_not_found"]` |
| EC-3 | Timeout | URL server chậm | Graceful timeout, partial result nếu có |
| EC-4 | Trang không phải bài báo | URL trang chủ hoặc chuyên mục | `confidence_score < 0.3`, `warnings: ["not_article"]` |
| EC-5 | Bài không có ảnh | Bài chỉ có text | `hero_image_url = None`, screenshot vẫn OK |
| EC-6 | Lazy-load ảnh chưa trigger | Site có IntersectionObserver | Scroll trick trigger load ảnh |
| EC-7 | Cookie banner che toàn màn hình | Site EU compliance | Tự động đóng banner |
| EC-8 | Paywall nhẹ | Site yêu cầu đăng nhập sau 3 bài | Chụp phần visible, ghi warning |
| EC-9 | Tiêu đề rất dài (>200 ký tự) | Bài có headline dài | Screenshot chứa đủ tiêu đề |
| EC-10 | Ảnh đầu bài là GIF animated | Bài có ảnh GIF | Lấy frame đầu hoặc lấy từ OG |
| EC-11 | URL có fragment (#) | URL có anchor | Bỏ fragment, load trang gốc |
| EC-12 | Site trả về AMP page | URL dạng /amp/ | Detect & xử lý AMP layout |

### G.3. Test Assertions cho Screenshot Quality (Pha 3)

```python
class ScreenshotQualityTests:
    def test_contains_headline_text(self, result):
        """OCR screenshot và kiểm tra tiêu đề có xuất hiện."""
        # Dùng pytesseract hoặc easyocr
        assert result.title[:30] in ocr_text(result.screenshot_bytes)
    
    def test_no_excessive_whitespace(self, result):
        """Vùng trắng không chiếm > 40% diện tích screenshot."""
        white_ratio = compute_white_ratio(result.screenshot_bytes)
        assert white_ratio < 0.40
    
    def test_no_popup_overlay(self, result):
        """Không có popup/modal che content chính."""
        # Kiểm tra vùng trung tâm screenshot có bị overlay tối không
        center_brightness = compute_center_brightness(result.screenshot_bytes)
        assert center_brightness > 50  # không bị overlay tối
    
    def test_hero_image_not_logo(self, result):
        """Ảnh minh họa không phải logo site."""
        if result.hero_image_url:
            assert not any(p in result.hero_image_url.lower() 
                          for p in ["logo", "icon", "favicon"])
    
    def test_screenshot_dimensions(self, result):
        """Screenshot có kích thước hợp lý cho mobile."""
        w, h = result.screenshot_dimensions
        assert 350 <= w <= 430  # mobile width range
        assert 200 <= h <= 1800  # reasonable height
```

---

## PHẦN H — DEPENDENCIES & CONFIGURATION

### H.1. `pyproject.toml`

```toml
[project]
name = "vn-article-snap"
version = "0.1.0"
description = "Capture Vietnamese news article headers as mobile screenshots"
requires-python = ">=3.11"
license = {text = "MIT"}

dependencies = [
    "playwright>=1.49.0",
    "pydantic>=2.5.0",         # Cho data validation / serialization
    "httpx>=0.27.0",           # Async HTTP client (fallback downloads)
    "Pillow>=10.2.0",          # Image analysis (size check, white ratio)
    "python-dateutil>=2.8.0",  # Date parsing
]

[project.optional-dependencies]
quality = [
    "easyocr>=1.7.0",          # OCR cho quality validation (Pha 3)
]
dev = [
    "pytest>=8.0",
    "pytest-asyncio>=0.23",
    "pytest-playwright>=0.4",
    "ruff>=0.3.0",
    "mypy>=1.8",
    "coverage>=7.4",
]

[build-system]
requires = ["hatchling"]
build-backend = "hatchling.build"

[tool.pytest.ini_options]
asyncio_mode = "auto"
markers = [
    "live: tests that require network access",
    "slow: tests that take > 10 seconds",
]

[tool.ruff]
target-version = "py311"
line-length = 100

[tool.mypy]
python_version = "3.11"
strict = true
```

### H.2. Config module (`config.py`)

```python
from pydantic import BaseModel

class VnarSnapConfig(BaseModel):
    # Browser
    browser_type: str = "chromium"  # "chromium", "firefox", "webkit"
    headless: bool = True
    device_profile: str = "default"
    
    # Loading
    navigation_timeout_ms: int = 20_000
    article_signal_timeout_ms: int = 5_000
    network_idle_timeout_ms: int = 3_000
    lazy_load_scroll_px: int = 300
    lazy_load_wait_ms: int = 1_500
    
    # Cleanup
    enable_popup_cleanup: bool = True
    enable_ad_cleanup: bool = True
    enable_sticky_cleanup: bool = True
    
    # Screenshot
    default_capture_mode: str = "full_header"  # "compact" | "full_header"
    screenshot_format: str = "png"  # "png" | "jpeg"
    jpeg_quality: int = 90
    max_screenshot_height: int = 1600
    compact_max_height: int = 900
    
    # Hero image
    download_hero_image: bool = True
    max_hero_image_size_mb: float = 5.0
    hero_image_min_width: int = 200
    hero_image_min_height: int = 150
    
    # Output
    save_to_disk: bool = False
    output_dir: str = "./output"
    
    # Performance
    max_concurrent_contexts: int = 3
    context_idle_timeout_s: int = 300

# Singleton mặc định
DEFAULT_CONFIG = VnarSnapConfig()
```

---

## PHẦN I — LỘ TRÌNH TRIỂN KHAI CHI TIẾT THEO TUẦN

### Pha 1: Core MVP (4 tuần)

**Tuần 1 — Skeleton & Layer 1**

| Ngày | Task | Deliverable |
|---|---|---|
| T1.1 | Khởi tạo project: pyproject.toml, cấu trúc thư mục, CI basic | Repo chạy được `pytest` (0 tests) |
| T1.2 | `device_profiles.py`: 3 presets, unit tests | Device profiles với type hints |
| T1.3 | `browser_pool.py`: async pool với acquire/release | Pool hoạt động, test với mock |
| T1.4 | `page_loader.py`: 7 bước load sequence | Load thành công VnExpress sample URL |
| T1.5 | `page_cleaner.py`: 3 chiến lược cleanup | Screenshot VnExpress không còn popup/ads |

**Tuần 2 — Layer 2 (Extraction)**

| Ngày | Task | Deliverable |
|---|---|---|
| T2.1 | `structured_data.py`: JSON-LD parser | Parse đúng structured data từ 5 sample HTML |
| T2.2 | `meta_tags.py`: OG/Twitter parser | Fallback OG hoạt động trên sample HTML |
| T2.3 | `dom_heuristic.py`: Bước 1–4 (h1, container, sapo, time) | Detect header trên VnExpress, Tuổi Trẻ |
| T2.4 | `hero_image.py`: Tier 1–4 | Tìm đúng ảnh minh họa trên 3 site |
| T2.5 | `hero_image.py`: Tier 5–7 + validation | Xử lý lazy-load, fallback hoạt động |

**Tuần 3 — Layer 3 (Output) & Orchestrator**

| Ngày | Task | Deliverable |
|---|---|---|
| T3.1 | `crop_policy.py`: compact + full_header | Clip tính đúng cho cả 2 mode |
| T3.2 | `screenshotter.py`: capture logic | Screenshot chụp đúng vùng header |
| T3.3 | `image_downloader.py` + `result.py` | Hero image download, result dataclass |
| T3.4 | `snap_engine.py`: Orchestrator chính | `snap(url)` chạy end-to-end |
| T3.5 | `__init__.py`: Public API surface | `from vnarsnap import snap` works |

**Tuần 4 — Adapters & Testing**

| Ngày | Task | Deliverable |
|---|---|---|
| T4.1 | Adapter base class + registry | Plugin system hoạt động |
| T4.2 | VnExpress + Tuổi Trẻ adapters | 2 adapters, tests pass |
| T4.3 | Thanh Niên + VietnamNet + Dân Trí adapters | 5 adapters tổng cộng |
| T4.4 | Integration tests: chạy 15 test URLs | ≥ 10/15 URLs thành công |
| T4.5 | Bug fixes, README, examples | Pha 1 hoàn tất, có thể dùng nội bộ |

### Pha 2: Site Adapters & Robustness (2 tuần)

**Tuần 5**: Chạy benchmark trên 100 URLs (20 mỗi site), phân loại failures, viết adapter cho các site có tỷ lệ lỗi > 30%. Thêm adapter cho Zing News, Báo Chính phủ, VTV, Lao Động, Người Lao Động.

**Tuần 6**: Cải thiện page_cleaner cho các pattern quảng cáo mới phát hiện. Thêm retry logic (max 2 retries khi screenshot thiếu h1). Thêm `snap_batch()` với concurrency control (`asyncio.Semaphore`). Performance benchmarking: target < 8 giây/URL trung bình.

### Pha 3: Quality Layer & Production-Ready (2 tuần)

**Tuần 7**: Xây dựng `quality/validator.py`: kiểm tra screenshot chứa text (không phải blank), tỷ lệ vùng trắng, phát hiện overlay. Xây dựng `quality/scoring.py`: hệ thống confidence_score dựa trên bảng trọng số (Phần F.1). Thêm structured logging (`structlog` hoặc `logging` chuẩn) cho debugging production.

**Tuần 8**: Golden test suite: lưu 30 screenshot "chuẩn", chạy regression test so sánh structural similarity (SSIM ≥ 0.7 coi là pass). Documentation hoàn chỉnh. Package distribution: build wheel, publish lên internal PyPI hoặc public PyPI. CLI wrapper optional: `vnarsnap capture <url> --mode full_header --output ./result.png`.

---

## PHẦN J — API SỬ DỤNG CUỐI CÙNG

### J.1. Basic Usage (Async)

```python
import asyncio
from vnarsnap import snap, VnarSnapConfig

async def main():
    result = await snap("https://vnexpress.net/bai-bao-123.html")
    
    print(f"Title: {result.title}")
    print(f"Published: {result.published_at}")
    print(f"Hero image: {result.hero_image_url}")
    print(f"Confidence: {result.confidence_score:.2f}")
    
    # Lưu screenshot
    with open("header.png", "wb") as f:
        f.write(result.screenshot_bytes)
    
    # Lưu ảnh minh họa
    if result.hero_image_bytes:
        with open("hero.jpg", "wb") as f:
            f.write(result.hero_image_bytes)

asyncio.run(main())
```

### J.2. Sync Wrapper

```python
from vnarsnap import snap_sync

result = snap_sync(
    "https://tuoitre.vn/bai-bao-456.html",
    mode="compact",
    config=VnarSnapConfig(headless=True, screenshot_format="jpeg")
)
```

### J.3. Batch Processing

```python
from vnarsnap import snap_batch

urls = [
    "https://vnexpress.net/bai-1.html",
    "https://tuoitre.vn/bai-2.html",
    "https://thanhnien.vn/bai-3.html",
]

results = await snap_batch(urls, max_concurrent=3)

for r in results:
    print(f"{r.site_name}: {r.title} (confidence: {r.confidence_score:.2f})")
```

### J.4. Custom Adapter

```python
from vnarsnap.adapters import BaseSiteAdapter, register_adapter

@register_adapter
class MyCustomSiteAdapter(BaseSiteAdapter):
    DOMAIN_PATTERNS = ["mysite.com"]
    
    async def post_cleanup(self, page):
        await page.evaluate("document.querySelector('.custom-popup')?.remove()")
    
    def customize_h1_selector(self):
        return "h1.my-custom-title-class"

# Sau khi import module chứa adapter này, nó tự đăng ký
result = await snap("https://mysite.com/article/123")
```

---

## PHẦN K — QUYẾT ĐỊNH KỸ THUẬT QUAN TRỌNG & LÝ DO

### K.1. Tại sao Playwright chứ không phải Selenium/Puppeteer/requests+BeautifulSoup?

Playwright được chọn vì ba lý do kỹ thuật cụ thể. Thứ nhất, API device emulation tích hợp sẵn (`playwright.devices[...]`) cho phép simulate chính xác viewport, userAgent, deviceScaleFactor, và touch capability mà không cần config phức tạp. Thứ hai, `page.screenshot(clip={...})` và `locator.screenshot()` hỗ trợ trực tiếp việc chụp theo vùng hoặc element, đây là feature cốt lõi của thư viện. Thứ ba, `page.add_locator_handler()` (từ v1.42) cho phép đăng ký handler tự động cho overlay/popup mà không cần polling hay wait explicit, giúp code cleanup sạch hơn nhiều so với Selenium.

requests+BeautifulSoup không được chọn vì không render JavaScript, nghĩa là không thấy được ảnh lazy-load, không xử lý được SPA rendering, và không chụp được screenshot.

### K.2. Tại sao async-first?

Batch processing là use case rất phổ biến (chụp 50–100 bài/ngày). Async cho phép chạy đồng thời nhiều browser context trên cùng event loop, tận dụng tối đa I/O wait (network, render). Tuy nhiên thư viện vẫn cung cấp `snap_sync()` wrapper dùng `asyncio.run()` cho convenience.

### K.3. Tại sao không dùng newspaper3k/trafilatura cho extraction?

Các thư viện này rất tốt cho **text extraction** nhưng không giải quyết được bài toán chính của `vn-article-snap`: chúng không chụp screenshot, không xác định vùng header để crop, và không trả về DOM element positions. `structured_data.py` và `dom_heuristic.py` custom-built vì cần thông tin position/bounding box mà newspaper3k/trafilatura không cung cấp. Tuy nhiên, ở Pha 3, có thể dùng trafilatura làm cross-validation: so sánh title từ trafilatura với title từ heuristic để tăng confidence.

### K.4. Tại sao mobile-first viewport thay vì desktop?

Viewport mobile (390px wide) so với desktop (1280px wide) mang lại ba lợi ích: screenshot hẹp hơn nên tỷ lệ gần với ảnh dọc phù hợp hiển thị trên app/mobile; ít quảng cáo sidebar hơn (mobile thường ẩn sidebar); và bố cục 1 cột khiến header bài báo chiếm toàn chiều rộng, dễ crop hơn. Google cũng lưu ý tiêu đề dài có thể bị cắt khác nhau trên các thiết bị, nên thiết kế cho mobile trước giúp tối ưu cho kịch bản khó nhất.

### K.5. Tại sao dùng confidence score thay vì binary success/fail?

Vì các trang báo VN rất đa dạng về DOM structure, không phải lúc nào thuật toán cũng chắc chắn 100%. Confidence score cho phép hệ thống downstream quyết định: nếu confidence > 0.8 thì dùng screenshot làm thumbnail; nếu 0.5–0.8 thì dùng hero_image riêng thay vì screenshot; nếu < 0.5 thì cần review thủ công. Đây là cách tiếp cận thực tế hơn so với việc coi mọi kết quả đều đúng hoặc đều sai.

---

## PHẦN L — RISK & MITIGATION

| Risk | Xác suất | Impact | Mitigation |
|---|---|---|---|
| Site thay đổi DOM structure → adapter hỏng | Cao | Trung bình | CI chạy integration test hàng tuần, alert khi failure rate > 30% |
| Playwright update breaking change | Thấp | Cao | Pin version trong pyproject.toml, test trên CI trước upgrade |
| Quảng cáo mới không bị cleanup | Cao | Thấp | page_cleaner dùng heuristic (position:fixed) bên cạnh selector cứng |
| Lazy-load ảnh không trigger được | Trung bình | Trung bình | Scroll trick + network wait + fallback sang OG image |
| Memory leak từ browser contexts | Trung bình | Cao | Pool có idle timeout, force kill context sau 60 giây per request |
| Rate limiting / IP block từ các báo | Thấp | Trung bình | Respectful crawling: 1 request/2 giây, respects robots.txt |
| Performance chậm (>15s/URL) | Trung bình | Trung bình | Profile và tối ưu: skip networkidle, parallel context, cache browser |

---

Kế hoạch này đủ chi tiết để bắt đầu code ngay từ Tuần 1. Nếu bạn muốn, bước tiếp theo tôi có thể viết code thực cho bất kỳ module nào — ví dụ `structured_data.py`, `dom_heuristic.py`, `hero_image.py`, hoặc toàn bộ `snap_engine.py` orchestrator.