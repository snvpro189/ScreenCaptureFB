# CONTEXT.md - Bộ Não Dự Án Facebook Screenshot Library

## 1. TỔNG QUAN DỰ ÁN
**Tên dự án:** Facebook Screenshot Library  
**Mục đích:** Thư viện Python chụp ảnh màn hình các bài viết Facebook với khả năng tùy chỉnh cao  
**Ngôn ngữ chính:** Python 3.8+

## 2. TECH STACK

### Thư viện chính:
- **selenium**: Điều khiển trình duyệt tự động
- **webdriver-manager**: Quản lý driver tự động
- **Pillow (PIL)**: Xử lý ảnh (nếu cần)
- **PyYAML**: Đọc file cấu hình
- **pathlib**: Quản lý đường dẫn file

### Trình duyệt:
- Chrome/Edge (ưu tiên Chrome)
- Sử dụng profile người dùng đã đăng nhập Facebook

## 3. CẤU TRÚC THƯ MỤC

```
facebook-screenshot-lib/
├── CONTEXT.md                    # File này - Nguồn sự thật duy nhất
├── README.md                     # Hướng dẫn sử dụng
├── requirements.txt              # Thư viện Python
├── config.yaml                   # Cấu hình mẫu
│
├── src/
│   ├── __init__.py
│   ├── facebook_screenshot.py    # API chính
│   ├── browser_manager.py        # Quản lý trình duyệt
│   ├── url_parser.py             # Phân tích URL
│   ├── content_collector.py      # Thu thập nội dung
│   ├── ui_processor.py           # Xử lý giao diện
│   ├── screenshot_capture.py     # Chụp màn hình
│   ├── path_manager.py           # Quản lý đường dẫn
│   └── utils/
│       ├── __init__.py
│       ├── logger.py             # Logging
│       └── validators.py         # Kiểm tra dữ liệu
│
├── examples/
│   ├── basic_usage.py            # Ví dụ cơ bản
│   └── advanced_usage.py         # Ví dụ nâng cao
│
├── tests/
│   └── test_basic.py
│
└── _debug/                       # Thư mục debug
```

## 4. LUỒNG HOẠT ĐỘNG CHÍNH

### Luồng chụp ảnh màn hình:
1. **Khởi tạo trình duyệt** (browser_manager.py)
   - Tải profile người dùng
   - Cấu hình chế độ hiển thị (có/không thanh địa chỉ)

2. **Phân tích URL** (url_parser.py)
   - Kiểm tra URL hợp lệ
   - Chuẩn hóa URL
   - Tạo tên thư mục từ URL

3. **Truy cập và thu thập** (content_collector.py)
   - Mở URL
   - Cuộn trang để tải nội dung
   - Tải bình luận (nếu cần)
   - Đợi ảnh/video tải xong

4. **Xử lý giao diện** (ui_processor.py)
   - Ẩn sidebar, quảng cáo, chat
   - Highlight từ khóa địa điểm
   - Điều chỉnh viewport

5. **Chụp màn hình** (screenshot_capture.py)
   - Tính toán số phần cần chụp
   - Chụp từng phần (001.png, 002.png...)
   - Cuộn và chụp tiếp

6. **Lưu file** (path_manager.py)
   - Tạo cấu trúc: năm/tháng/ngày/tên_url/
   - Hoặc đường dẫn tùy chỉnh
   - Lưu các file ảnh đã đánh số

## 5. QUY ƯỚC CODE

### Đặt tên:
- **File/Module:** snake_case (vd: `browser_manager.py`)
- **Class:** PascalCase (vd: `FacebookScreenshot`)
- **Function/Method:** snake_case (vd: `capture_screenshot()`)
- **Hằng số:** UPPER_SNAKE_CASE (vd: `DEFAULT_TIMEOUT`)

### Comment:
- Tất cả comment PHẢI bằng tiếng Việt
- Mỗi function phải có docstring giải thích:
  - Mục đích
  - Tham số
  - Giá trị trả về
  - Ví dụ (nếu cần)

### Xử lý lỗi:
- Sử dụng try-except cho các thao tác có thể lỗi
- Log lỗi chi tiết vào file log
- Trả về thông báo lỗi rõ ràng cho người dùng

## 6. THAM SỐ API CHÍNH

```python
FacebookScreenshot.capture(
    url: str,                          # URL bài viết Facebook (bắt buộc)
    include_comments: bool = False,    # Có chụp bình luận không
    max_comments: int = 0,             # Số bình luận tối đa (0 = tất cả)
    show_address_bar: bool = True,     # Hiện thanh địa chỉ trình duyệt
    highlight_keywords: list = [],     # Danh sách từ khóa cần tô sáng
    output_dir: str = None,            # Đường dẫn tùy chỉnh (None = tự động)
    use_date_structure: bool = True    # Dùng cấu trúc năm/tháng/ngày
)
```

## 7. CẤU HÌNH MẶC ĐỊNH

```yaml
browser:
  type: chrome                    # chrome hoặc edge
  headless: false                 # Chạy ẩn hay hiện giao diện
  window_size: [1920, 1080]       # Kích thước cửa sổ

capture:
  scroll_pause: 2                 # Thời gian đợi sau mỗi lần cuộn (giây)
  load_timeout: 30                # Timeout tải trang (giây)
  viewport_height: 1080           # Chiều cao mỗi phần chụp

highlight:
  background_color: "#FFFF00"     # Màu nền highlight (vàng)
  text_color: "#000000"           # Màu chữ (đen)

output:
  format: "png"                   # Định dạng ảnh
  quality: 95                     # Chất lượng (1-100)
  prefix: ""                      # Tiền tố tên file
```

## 8. XỬ LÝ LỖI THƯỜNG GẶP

### Lỗi 1: Không tìm thấy profile
- **Nguyên nhân:** Đường dẫn profile sai
- **Giải pháp:** Kiểm tra đường dẫn, hướng dẫn tìm profile Chrome

### Lỗi 2: Facebook phát hiện bot
- **Nguyên nhân:** Hành vi cuộn/click quá nhanh
- **Giải pháp:** Thêm delay ngẫu nhiên, sử dụng profile thật

### Lỗi 3: Không tải được bình luận
- **Nguyên nhân:** Selector thay đổi hoặc timeout
- **Giải pháp:** Tăng timeout, cập nhật selector

### Lỗi 4: Ảnh bị cắt/thiếu
- **Nguyên nhân:** Cuộn quá nhanh, lazy loading chưa kịp
- **Giải pháp:** Tăng scroll_pause, đợi element xuất hiện

## 9. GHI CHÚ QUAN TRỌNG

- **Profile Facebook:** Người dùng PHẢI cung cấp đường dẫn profile đã đăng nhập
- **Không ghép ảnh:** Các phần chụp được lưu riêng lẻ, KHÔNG ghép thành 1 file
- **Không watermark:** KHÔNG thêm URL hoặc thông tin vào ảnh
- **Thanh địa chỉ:** URL hiển thị trên thanh địa chỉ trình duyệt khi chụp
- **Phân loại:** Thư viện KHÔNG phân loại page/nhóm/profile, chỉ chụp ảnh

## 10. ROADMAP TƯƠNG LAI (Tùy chọn)

- [ ] Hỗ trợ chụp Instagram, Twitter
- [ ] Chế độ batch (chụp nhiều URL cùng lúc)
- [ ] Export metadata (JSON) kèm ảnh
- [ ] Hỗ trợ proxy
- [ ] GUI đơn giản
