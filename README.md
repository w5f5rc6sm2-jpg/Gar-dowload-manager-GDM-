# ⚡ Gar Download Manager (GDM)

![Platform](https://shields.io)
![Language](https://shields.io)
![License](https://shields.io)
![Status](https://shields.io)

**Gar Download Manager (GDM)** là trình quản lý tải xuống mã nguồn mở siêu nhẹ dành cho Windows 10/11, lấy cảm hứng từ tốc độ chia luồng của MDM và giao diện hiện đại, dễ dùng của FDM — hỗ trợ tiếng Việt 100% và đi kèm tiện ích tích hợp trình duyệt.

---

## ✨ Tính năng nổi bật

* **Tăng tốc tải chia luồng (4 / 8 / 16 luồng):** Chia tệp thành nhiều khúc tải song song và ghi trực tiếp vào một tệp duy nhất bằng cơ chế đệm 128KB (tối ưu cho ổ cứng SSD, không tạo tệp rác tạm thời).
* **Tạm dừng & Tải tiếp (Pause / Resume):** Tự động lưu tiến độ từng khúc vào `gar_dm_tasks.json`, tắt ứng dụng mở lại vẫn tải tiếp được.
* **Siêu nhẹ & Chạy ngầm khay hệ thống (System Tray):** Thu nhỏ gọn xuống góc phải thanh Taskbar khi bấm nút đóng (`X`), tự động bật cửa sổ khi nhận liên kết tải mới.
* **Giao diện tiếng Việt trực quan:** Phân loại rõ ràng (*Tất cả tải xuống*, *Đang tải*, *Tạm dừng*, *Hoàn tất*) cùng thanh hiển thị tiến độ từng khúc dữ liệu theo thời gian thực.
* **Tiện ích trình duyệt đi kèm (`GDM-Extension`):** Tương thích Brave, Chromium và Firefox; tự động bắt liên kết tải về kèm Cookie/User-Agent trình duyệt và thêm tùy chọn chuột phải.

---

## 📥 Hướng dẫn cài đặt & Sử dụng

### 1. Cài đặt ứng dụng chính (`GDM.exe`)
1. Truy cập mục **[Releases](../../releases)** ở cột bên phải và tải tệp **`GDM.exe`** (bản `v1.0.0 Stable`).
2. Mở chạy trực tiếp không cần cài đặt (khuyên dùng: mở sẵn `GDM.exe` hoặc bấm `X` cho ứng dụng chạy ngầm ở khay hệ thống).

### 2. Cài đặt tiện ích bắt link trình duyệt (`GDM-Extension`)
1. Tải tệp **`GDM-Extension.zip`** trong mục **[Releases](../../releases)** và giải nén ra một thư mục.
2. Mở trình duyệt **Brave** hoặc **Chromium**, truy cập địa chỉ `brave://extensions` (hoặc `chrome://extensions`).
3. Bật **Chế độ dành cho nhà phát triển (Developer mode)** ở góc trên bên phải.
4. Bấm **Tải tiện ích đã giải nén (Load unpacked)** và chọn thư mục `GDM-Extension` vừa giải nén.

---

## 🛠️ Tự chạy & Đóng gói từ mã nguồn

Yêu cầu cài sẵn Python 3.10 trở lên trên Windows:

```bash
# 1. Cài đặt các thư viện cần thiết
pip install pywebview requests pystray pillow pyinstaller

# 2. Chạy trực tiếp ứng dụng
python GDM.py

# 3. Đóng gói thành tệp GDM.exe độc lập
python -m PyInstaller --noconsole --onefile --add-data "ui.html;." --hidden-import=requests --hidden-import=pystray --hidden-import=PIL --name "GDM" GDM.py
```

---

## 📂 Cấu trúc dự án

```text
├── GDM.py              # Khởi chạy giao diện chính & chạy ngầm System Tray
├── downloader.py       # Lõi chia luồng tải đa nhiệm, quản lý tiến độ & cổng nhận link
├── ui.html             # Giao diện người dùng tiếng Việt phong cách FDM
├── GDM-Extension/      # Mã nguồn tiện ích mở rộng cho Brave / Chromium / Firefox
└── LICENSE             # Giấy phép mã nguồn mở MIT
```

---

## 📄 Giấy phép

Dự án được phát hành miễn phí dưới giấy phép **[MIT License](LICENSE)** — bạn có thể tự do sử dụng, chỉnh sửa và đóng góp mã nguồn.
