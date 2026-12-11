# Hoa của Đảng

Landing page độc lập của Báo và Phát thanh, Truyền hình Thanh Hóa.

## Cấu trúc dự án
- index.html: trang chủ và metadata SEO.
- css/style.css: giao diện responsive theo phong cách chính luận – văn hóa – nghệ thuật.
- js/main.js: tải dữ liệu và chức năng chia sẻ.
- data/site.json: cấu hình logo, hero, SEO, nguồn bài, footer.
- data/articles.json: bài viết tự đồng bộ.
- data/social.json: video do biên tập viên nhập.
- .pages.yml: cấu hình Pages CMS.
- scripts/sync_articles.py: thu thập metadata bài viết.
- .github/workflows/sync-articles.yml: đồng bộ theo lịch 5 phút và thủ công.

## Nguồn bài báo
https://baothanhhoa.vn/topic/hoa-cua-dang-t67

GitHub Actions kiểm tra theo cron */5 * * * *. Đây là chu kỳ dự kiến; GitHub có thể chạy trễ khi hệ thống quá tải. Hệ thống chỉ lấy tiêu đề, URL, ngày xuất bản và ảnh đại diện, không sao chép toàn văn. Các thiết lập biên tập ẩn/hiện, ghim và thứ tự được giữ lại.

## Pages CMS
- Cấu hình trang: quản lý logo, banner PC/Mobile, thumbnail, SEO, nguồn bài và footer.
- Báo điện tử: ẩn/hiện, ghim và sắp xếp bài.
- Mạng xã hội: nhập link YouTube, Shorts, Facebook Reels hoặc TikTok và ảnh thumbnail.
- Nút Cập nhật bài báo ngay chạy workflow đồng bộ thủ công.

## GitHub Pages
Settings → Pages → Deploy from a branch → main → /(root).
