# gow-web-ui

Giao diện web điều khiển **Gow (`kinetic-agent-core`)** thiết kế theo phong cách tối giản của **OpenCode** và **OpenHands**, đã tách thành từng file/module riêng (ES Modules + CSS tách biệt).

## Cấu trúc thư mục

```text
gow-web-ui/
├── index.html                  # Khung HTML chính, nạp CSS và ES modules
├── styles/
│   ├── tokens.css              # Biến màu & easing chuẩn monochrome dark
│   └── app.css                 # Layout, scrollbar, hiệu ứng GPU cho drawer & modal
└── src/
    ├── main.js                 # Entry point khởi chạy ứng dụng
    ├── app.js                  # Luồng UI chính, timeline, composer, workspace & settings
    ├── tailwind.config.js      # Cấu hình Tailwind theme
    ├── data/
    │   ├── providers.js        # 27 provider từ OpenHands + DeepSeek (Gow)
    │   ├── prompts.js          # Prompt mẫu cho menu đính kèm (+)
    │   ├── files.js            # Danh sách file mẫu của repo
    │   └── settings-meta.js    # Tiêu đề & mô tả cho 7 tab Settings
    ├── utils/
    │   ├── dom.js              # Helper DOM & escape HTML
    │   └── icons.js            # Bộ icon SVG nét mảnh đồng bộ (không emoji)
    └── services/
        └── api.js              # Lớp kết nối FastAPI + SSE tới backend Gow thật
```

## Chạy local

Do dùng ES Modules (`type="module"`), hãy chạy qua HTTP server (không mở trực tiếp bằng `file://`):

```bash
cd gow-web-ui
python3 -m http.server 8080
```

Sau đó mở `http://localhost:8080` trên trình duyệt.

## Nối vào backend Gow thật

Mở `src/services/api.js` và đổi `API_BASE_URL` (mặc định `/api`) sang địa chỉ server FastAPI của bạn, hoặc chạy reverse proxy cùng origin để tránh CORS.
