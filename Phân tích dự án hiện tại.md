  ---                                                                                                                     PHÂN TÍCH TÌNH TRẠNG DỰ ÁN HIỆN TẠI

  A. Tổng quan

  Dự án là thư viện Python dùng Selenium để chụp ảnh bài viết Facebook, bao gồm bình luận đa cấp, highlight từ khóa, và
  lưu file theo cấu trúc ngày. Kiến trúc module hóa tốt, chia rõ trách nhiệm. Tuy nhiên có nhiều vấn đề nghiêm trọng về
  logic và DOM selectors.

  ---
  B. CÁC VẤN ĐỀ NGHIÊM TRỌNG

  1. DOM Selectors - Vấn đề lớn nhất (config.yaml + comment_loader.py)

  Toàn bộ XPath selectors trong config.yaml đang được đoán mò, không xác minh trên DOM thực tế của Facebook. Facebook
  thay đổi DOM liên tục, và các selector hiện tại rất mong manh:

  - post_container_full: "//hr/ancestor::div[3]" — Giả định có thẻ <hr> và ancestor thứ 3 là container. Rất dễ sai.
  - post_container_content: "//hr[contains(@class, 'html-hr')]/ancestor::div[1]/following-sibling::div" — Giả định class
   html-hr tồn tại.
  - comment_sort_button dùng @aria-label='Sắp xếp bình luận' — Chỉ đúng với giao diện tiếng Việt, sai hoàn toàn nếu user
   dùng tiếng Anh hoặc ngôn ngữ khác.
  - comment_main_counter: "//div[@dir='auto' and @style='text-align: start;']/parent::div" — Selector này quá chung, có
  thể match hàng trăm element không phải comment.
  - comment_level1_counter, comment_level2_counter dùng aria-label tiếng Việt cứng — Không hoạt động với Facebook tiếng
  Anh.

  2. Mâu thuẫn logic giữa content_collector.py và comment_loader.py

  - content_collector.scroll_to_load_content() cuộn popup container bằng JS (document.querySelector('[role="dialog"]')),
   nhưng comment_loader lại dùng XPath selectors từ config để tìm nút trong toàn bộ driver (không giới hạn trong popup).
   Nếu bài viết mở dạng popup, các XPath tìm từ driver có thể match cả element ngoài popup.

  3. Mâu thuẫn logic trong screenshot_capture.py

  - Dùng element.screenshot_as_png để chụp element cụ thể, nhưng lại cuộn scroll container rồi chụp lại cùng element đó.
   element.screenshot_as_png của Selenium chụp toàn bộ element (không phải viewport), nên việc cuộn rồi chụp lại sẽ cho
  ra cùng một ảnh mỗi lần. Tức là tất cả 001.png, 002.png, 003.png... sẽ giống hệt nhau.

  4. max_comments parameter bị bỏ rơi

  - capture() nhận max_comments nhưng truyền vào scroll_to_load_content() rồi không dùng. Comment loader đọc config từ
  self.config chứ không dùng parameter này. Tham số max_comments trong API chính là dead code.

  5. CommentLoader không nhận facebook_selectors

  - ContentCollector.__init__() truyền comment_config = self.config.get('comments', {}) cho CommentLoader, nhưng
  CommentLoader lại truy cập self.dom.selectors (từ FacebookDOMHandler). Điều này hoạt động vì dom_handler được truyền
  riêng, nhưng CommentLoader.config chỉ chứa phần comments — không chứa facebook_selectors. Các method như
  _load_more_replies_in_comment() hardcode XPath trực tiếp thay vì dùng selectors từ config, tạo ra sự không nhất quán.

  6. _scroll_gradually() cuộn sai container

  - Hàm này cố cuộn post_container_content bằng scrollTop, nhưng element này có thể không phải scrollable container.
  Trên Facebook, scrollable container thường là một div cha có overflow-y: auto, không phải chính element nội dung.

  7. ui_processor.hide_unnecessary_elements() ẩn quá nhiều

  - Ẩn div[role="banner"], div[role="navigation"] — Nếu bài viết mở dạng popup, các element này nằm ngoài popup và không
   ảnh hưởng. Nhưng nếu mở dạng full page, ẩn navigation có thể phá layout.
  - div[data-pagelet*="FeedUnit"] — Selector này có thể ẩn chính bài viết cần chụp nếu nó nằm trong feed.

  8. Highlight keywords có lỗ hổng XSS

  - ui_processor.py:105 — node.nodeValue.replace(regex, '<mark>...</mark>') rồi gán vào span.innerHTML. Nếu nodeValue
  chứa HTML entities, chúng sẽ bị interpret. Không phải lỗ hổng bảo mật nghiêm trọng (vì chạy local), nhưng có thể phá
  layout.

  9. Hàm trùng lặp trong comment_loader.py

  - _load_more_replies_in_comment() (dòng 204) và _load_more_level1_in_comment() (dòng 367) làm gần như cùng một việc.
  - _load_level2_replies_in_comment() (dòng 244) và _load_level2_for_comment() (dòng 410) cũng trùng lặp.
  - _load_more_replies_in_level1() (dòng 283) và _load_more_level2_in_reply() (dòng 465) cũng trùng.

  Đây là dấu hiệu code được viết qua nhiều lần iteration mà không dọn dẹp.

  10. PathManager.handle_duplicate() không được gọi

  - Method này tồn tại nhưng không bao giờ được gọi trong flow chính. create_output_path() luôn tạo thư mục mới với
  exist_ok=True, nghĩa là nếu chụp cùng URL 2 lần, ảnh cũ bị ghi đè.

  ---
  C. HƯỚNG DẪN LẤY DOM TỪ FACEBOOK

  Đây là phần quan trọng nhất. Tôi không thể đoán DOM của Facebook vì nó thay đổi liên tục và khác nhau tùy ngôn ngữ,
  khu vực, A/B testing. Bạn cần kiểm tra trực tiếp và gửi lại cho tôi.

  Cách lấy DOM:

  1. Mở Chrome, vào một bài viết Facebook (dạng popup khi click vào bài viết)
  2. Nhấn F12 mở DevTools → tab Elements
  3. Tôi cần bạn lấy các phần sau:

  Phần 1: Post container
  - Click chuột phải vào vùng bài viết → Inspect
  - Tìm lên trên (parent elements) cho đến khi thấy div bao trọn toàn bộ bài viết + comments
  - Copy outerHTML của 2-3 cấp div ngoài cùng (không cần nội dung bên trong, chỉ cần thẻ mở với attributes)
  - Ví dụ: <div class="x1n2onr6 x1ja2u2z" role="article" ...>

  Phần 2: Popup dialog container
  - Trong DevTools, tìm element có role="dialog"
  - Copy thẻ mở của nó và 2-3 cấp con đầu tiên (chỉ attributes, không cần nội dung)

  Phần 3: Comment section
  - Inspect một comment bất kỳ
  - Copy thẻ mở của element comment đó (với tất cả attributes)
  - Làm tương tự với: nút "Xem thêm bình luận", nút "đã trả lời", nút sắp xếp bình luận

  Phần 4: Scrollable container
  - Trong popup, cuộn chuột để xem bình luận
  - Trong DevTools, tìm element nào thực sự scroll (hover qua các div, xem cái nào có scrollbar)
  - Copy thẻ mở của element đó

  Mẹo nhanh: Trong DevTools Console, chạy các lệnh sau và gửi kết quả cho tôi:

  // 1. Tìm popup dialog
  document.querySelector('[role="dialog"]')?.outerHTML.substring(0, 500)

    Kết quả: <div class="x78zum5 xdt5ytf x1iyjqo2" role="dialog"><div class="x1uvtmcs x4k7w5x x1h91t0o x1beo9mf xaigb6o x12ejxvf x3igimt xarpa2k xedcshv x1lytzrv x1t2pt76 x7ja8zs x1n2onr6 x1qrby5j x1jfb8zj" tabindex="-1"><div class="__fb-light-mode x1qjc9v5 x9f619 x78zum5 xdt5ytf x1iyjqo2 xl56j7k xshlqvt"><div class="x9f619 x78zum5 xl56j7k x2lwn1j xeuugli x47corl x1qjc9v5 x1bwycvy x135b78x x11lfxj5 x1miatn0 x1gan7if x2z19jh x2tomnu"><div aria-labelledby="_r_2k_" role="dialog" class="x1n2onr6 x1ja2u2z x1afcbs

  // 2. Tìm tất cả scrollable elements trong popup
  document.querySelectorAll('[role="dialog"] *').forEach(el => {
    const style = getComputedStyle(el);
    if ((style.overflowY === 'auto' || style.overflowY === 'scroll') && el.scrollHeight > el.clientHeight) {
      console.log('SCROLLABLE:', el.tagName, el.className.substring(0,100), 'scrollHeight:', el.scrollHeight);
    }
  });
    Kết quả: SCROLLABLE: DIV xb57i2i x1q594ok x5lxg6s x78zum5 xdt5ytf x6ikm8r x1ja2u2z x1pq812k x1rohswg xfk6m8 x1yqm8si xjx87ck  scrollHeight: 1232
  // 3. Tìm comment elements
  document.querySelectorAll('[aria-label*="Comment"], [aria-label*="comment"], [aria-label*="bình luận"],
  [aria-label*="Bình luận"]').forEach(el => console.log(el.tagName, el.getAttribute('aria-label')?.substring(0,80),
  el.getAttribute('role')));
Kết quả: Uncaught SyntaxError: Invalid or unexpected token. Có thể nghiên cứu xpath thực tế trong chương trình tôi đã lấy thực tế từ DOM.
  // 4. Tìm nút "Xem thêm bình luận" hoặc "View more comments"
  document.querySelectorAll('[role="button"]').forEach(el => {
    const text = el.textContent?.trim();
    if (text && (text.includes('Xem thêm') || text.includes('View more') || text.includes('replied') ||
  text.includes('trả lời') || text.includes('phản hồi'))) {
      console.log('BUTTON:', text.substring(0,80), '| HTML:', el.outerHTML.substring(0,200));
    }
  });
Tương tự Có thể nghiên cứu xpath thực tế trong chương trình tôi đã lấy thực tế từ DOM.
  // 5. Tìm nút sắp xếp bình luận
  document.querySelectorAll('[aria-label*="sort"], [aria-label*="Sort"], [aria-label*="Sắp xếp"],
  [aria-label*="filter"], [aria-label*="Filter"]').forEach(el => console.log('SORT:', el.tagName,
  el.getAttribute('aria-label'), el.getAttribute('role')));
Có thể nghiên cứu xpath thực tế trong chương trình tôi đã lấy thực tế từ DOM.
  // 6. Tìm thẻ <hr> (dùng cho post_container selector hiện tại)
  document.querySelectorAll('hr').forEach(el => console.log('HR:', el.className, '| Parent:',
  el.parentElement?.className?.substring(0,80)));
Kết quả HR: html-hr xexx8yu xyri2b x18d9i69 x1c1uobl x1ejq31n x18oe1m7 x1sy0etr xstzfhl x972fbf x10w94by x1qhh985 x14e42zd xdj266r x14z9mp xat24cr x1lziwak x14nfmen x9f619 xjm9jq1 | Parent: html-div xdj266r x14z9mp xat24cr x1lziwak xexx8yu xyri2b x18d9i69 x1c1uobl xh8ye
  Gửi cho tôi output của 6 lệnh trên, tôi sẽ viết lại toàn bộ selectors chính xác.

  ---
  D. KẾ HOẠCH HOÀN THIỆN DỰ ÁN

  Phase 1: Sửa lỗi nghiêm trọng (cần DOM thực tế từ bạn)

  ┌─────┬────────────────────────────────────────────────────────────────────────┬───────────────────────┬──────────┐
  │  #  │                              Việc cần làm                              │         File          │   Phụ    │
  │     │                                                                        │                       │  thuộc   │
  ├─────┼────────────────────────────────────────────────────────────────────────┼───────────────────────┼──────────┤
  │ 1.1 │ Viết lại toàn bộ XPath selectors trong config.yaml dựa trên DOM thực   │ config.yaml           │ Cần DOM  │
  │     │ tế                                                                     │                       │ từ bạn   │
  ├─────┼────────────────────────────────────────────────────────────────────────┼───────────────────────┼──────────┤
  │ 1.2 │ Sửa screenshot_capture.py — thay element.screenshot_as_png bằng        │ screenshot_capture.py │ Không    │
  │     │ viewport-based screenshot (cuộn + chụp viewport + crop)                │                       │          │
  ├─────┼────────────────────────────────────────────────────────────────────────┼───────────────────────┼──────────┤
  │ 1.3 │ Sửa content_collector._scroll_gradually() — tìm đúng scrollable        │ content_collector.py  │ Cần DOM  │
  │     │ container                                                              │                       │ từ bạn   │
  ├─────┼────────────────────────────────────────────────────────────────────────┼───────────────────────┼──────────┤
  │ 1.4 │ Sửa comment_loader._set_filter() — hỗ trợ đa ngôn ngữ hoặc dùng        │ comment_loader.py     │ Cần DOM  │
  │     │ selector không phụ thuộc ngôn ngữ                                      │                       │ từ bạn   │
  └─────┴────────────────────────────────────────────────────────────────────────┴───────────────────────┴──────────┘

  Phase 2: Sửa mâu thuẫn logic

  ┌─────┬─────────────────────────────────────────────────────────────────────┬─────────────────────────────────────┐
  │  #  │                            Việc cần làm                             │                File                 │
  ├─────┼─────────────────────────────────────────────────────────────────────┼─────────────────────────────────────┤
  │ 2.1 │ Xóa parameter max_comments khỏi capture() và                        │ facebook_screenshot.py,             │
  │     │ scroll_to_load_content(), hoặc kết nối nó với config                │ content_collector.py                │
  ├─────┼─────────────────────────────────────────────────────────────────────┼─────────────────────────────────────┤
  │ 2.2 │ Xóa các hàm trùng lặp trong comment_loader.py (giữ bộ mới, xóa bộ   │ comment_loader.py                   │
  │     │ cũ)                                                                 │                                     │
  ├─────┼─────────────────────────────────────────────────────────────────────┼─────────────────────────────────────┤
  │ 2.3 │ Gọi handle_duplicate() trong flow chính hoặc xóa nó                 │ path_manager.py,                    │
  │     │                                                                     │ facebook_screenshot.py              │
  ├─────┼─────────────────────────────────────────────────────────────────────┼─────────────────────────────────────┤
  │ 2.4 │ Giới hạn scope tìm kiếm element trong popup (nếu đang ở dạng popup) │ comment_loader.py,                  │
  │     │                                                                     │ facebook_dom_handler.py             │
  └─────┴─────────────────────────────────────────────────────────────────────┴─────────────────────────────────────┘

  Phase 3: Cải thiện chất lượng

  ┌─────┬─────────────────────────────────────────────────────────────────────────────────┬──────────────────────┐
  │  #  │                                  Việc cần làm                                   │         File         │
  ├─────┼─────────────────────────────────────────────────────────────────────────────────┼──────────────────────┤
  │ 3.1 │ Sửa highlight_keywords — dùng textContent thay vì innerHTML để tránh phá layout │ ui_processor.py      │
  ├─────┼─────────────────────────────────────────────────────────────────────────────────┼──────────────────────┤
  │ 3.2 │ Xem lại hide_unnecessary_elements() — chỉ ẩn khi cần, tránh ẩn nhầm bài viết    │ ui_processor.py      │
  ├─────┼─────────────────────────────────────────────────────────────────────────────────┼──────────────────────┤
  │ 3.3 │ Thêm retry logic cho các thao tác click (Facebook hay load chậm)                │ comment_loader.py    │
  ├─────┼─────────────────────────────────────────────────────────────────────────────────┼──────────────────────┤
  │ 3.4 │ Cải thiện _scroll_gradually() — cuộn từng bước thay vì nhảy thẳng xuống cuối    │ content_collector.py │
  └─────┴─────────────────────────────────────────────────────────────────────────────────┴──────────────────────┘

  ---
  Bước tiếp theo

  Bạn chạy 6 lệnh JS ở phần C trên DevTools Console của một bài viết Facebook (mở dạng popup) rồi gửi kết quả cho tôi.
  Từ đó tôi sẽ viết lại selectors chính xác và bắt tay sửa code.