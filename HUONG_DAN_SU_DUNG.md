# Hướng dẫn sử dụng TFT Translator

App dịch TFT bản Trung / bản Nhật ngay trên màn hình game. Bấm một phím, bản dịch hiện đè lên đúng chỗ chữ gốc.

---

## 1. Cài đặt lần đầu

### 1.1. Cài Python 3.12

1. Tải Python 3.12 tại [python.org/downloads](https://www.python.org/downloads/).
2. Mở file cài, **tick ô "Add python.exe to PATH"**, rồi bấm **Install Now**.
3. Kiểm tra: mở PowerShell, gõ `py -3.12 --version`. Ra `Python 3.12.x` là được.

### 1.2. Lấy API key Gemini (miễn phí)

1. Vào [aistudio.google.com/app/apikey](https://aistudio.google.com/app/apikey?hl=en) và đăng nhập Google.
2. Bấm **Create API key**, chọn một project (hoặc tạo mới), rồi copy key (bắt đầu bằng `AIza...`).
3. ⚠️ **Không chia sẻ key cho ai**, không đăng lên mạng.

### 1.3. Cài app

1. Tải code về (nút **Code → Download ZIP** trên GitHub), giải nén ra một thư mục, ví dụ `D:\TFT TRANS`.
2. **Bấm đúp `setup.bat`**. Chờ đến khi thấy chữ `Setup finished`.
3. Trong thư mục đó, tạo file tên **`.env`** (có dấu chấm ở đầu) với nội dung:
   ```
   GEMINI_API_KEY=key_cua_ban
   ```
   Không có dấu cách, không có dấu ngoặc kép.

---

## 2. Chuẩn bị game

Vào **Settings → Video/Graphics** của game, đổi chế độ màn hình sang **Borderless** (hoặc **Windowed**).

> Ở chế độ **Fullscreen**, game chặn mọi cửa sổ vẽ đè lên, nên bản dịch sẽ không hiện ra.

---

## 3. Chạy app

**Bấm đúp `run.bat`.** Một cửa sổ đen hiện ra, đó là app. Cứ để nó chạy, chuyển sang game.

| Phím / thao tác | Tác dụng |
|---|---|
| **F7** | Dịch **tooltip đang mở** hoặc **các thẻ đang chọn** (ví dụ 3 lõi). Nhanh, dùng nhiều nhất khi đang đánh. |
| **F8** | Dịch **cả màn hình**: cửa hàng tướng, tộc hệ, menu, nút bấm. |
| **Click chuột** | Ẩn bản dịch. Nếu đang hiện "Translating..." thì click sẽ **hủy** lần dịch đó. |
| Chờ **20 giây** | Bản dịch tự ẩn. |
| **F10** | Tắt app. |

**Mẹo khi dùng:**
- Rê chuột lên tướng hoặc trang bị cho tooltip hiện ra, **giữ nguyên chuột**, rồi bấm **F7**.
- Bấm F7/F8 xong thì **đừng click** cho đến khi bản dịch hiện ra, vì click sẽ hủy lần dịch.
- Màn hình game thay đổi thì bấm F7/F8 lại. Bản dịch là "ảnh chụp" tại lúc bấm, không tự cập nhật.

---

## 4. Tùy chỉnh

Mở `overlay_app.py` bằng Notepad hoặc VS Code. Các cài đặt nằm ở **đầu file**:

| Cài đặt | Ý nghĩa |
|---|---|
| `LANGUAGE = "vi"` | Ngôn ngữ dịch: `"vi"` (tiếng Việt) hoặc `"en"` (tiếng Anh) |
| `TOOLTIP_KEY = "f7"` / `SCREEN_KEY = "f8"` | Đổi phím tắt |
| `AUTO_HIDE_SECONDS = 20` | Số giây trước khi bản dịch tự ẩn |
| `DESCRIPTION_IN_PLACE = True` | `True`: mô tả hiện ngay trên tooltip. `False`: mô tả luôn nằm trong khung bên cạnh |
| `PANEL_SIDE = "right"` | Khung mô tả nằm bên `"right"` (phải) hay `"left"` (trái) |
| `MODELS = [...]` | Danh sách model Gemini, thử lần lượt nếu model trước bị quá tải |

Sửa xong thì **lưu file**, tắt app (F10) rồi bấm đúp `run.bat` chạy lại.

> ⚠️ Nếu bạn mở file bằng VS Code, **đừng bấm nút ▶ trong VS Code**. Luôn chạy bằng `run.bat`.

---

## 5. Từ điển game (glossary)

Một số từ chỉ có nghĩa riêng trong game, dịch thô sẽ sai. Bạn tự "dạy" app bằng file **`glossary.json`**:

```json
{
  "羁绊": {"vi": "Tộc/Hệ", "en": "Trait"},
  "装备": {"vi": "Trang bị", "en": "Item"}
}
```

- Mỗi dòng gồm: **chữ gốc** (Trung hoặc Nhật), nghĩa **tiếng Việt**, nghĩa **tiếng Anh**.
- Các dòng cách nhau bằng **dấu phẩy**, riêng **dòng cuối không có dấu phẩy**.
- Lưu file là có hiệu lực ngay ở lần bấm F7/F8 tiếp theo, **không cần tắt app**.

Khi chơi thấy từ nào bị dịch sai, thêm từ đó vào đây.

---

## 6. Xử lý sự cố

| Hiện tượng | Cách xử lý |
|---|---|
| Bấm F7/F8 mà **không thấy gì trên game** | Đổi game sang **Borderless/Windowed** (mục 2). Nếu vẫn không được, chuột phải `run.bat` → **Run as administrator**. |
| Cửa sổ đen báo **`503 UNAVAILABLE`** hoặc **`... is busy`** | Máy chủ Google đang quá tải. App tự thử model khác. Nếu tất cả đều bận, chờ 1–2 phút rồi bấm lại. |
| Hiện **"Took too long"** | Mạng chậm hoặc Google quá tải. Bấm F7/F8 lại. |
| Hiện **"Error, see the terminal"** | Xem dòng lỗi cuối cùng trong cửa sổ đen. Lỗi có chữ `API key` thì kiểm tra lại file `.env`. |
| Bản dịch **lệch vị trí một chút** | Bình thường, vì vị trí chữ do AI ước lượng. |
| Bản dịch **sai nghĩa** một từ | Thêm từ đó vào `glossary.json` (mục 5). |
| Báo lỗi **`No module named ...`** | Bấm đúp `setup.bat` lại để cài thiếu thư viện. |

---

## 7. Lưu ý

- Key Gemini miễn phí có **giới hạn số lần gọi mỗi phút / mỗi ngày**. Đừng bấm liên tục.
- App **chỉ chụp màn hình**, không đọc hay can thiệp vào dữ liệu của game.
- Ảnh chụp màn hình được gửi tới Google Gemini để dịch. Đừng bấm F7/F8 khi màn hình đang hiện thông tin cá nhân.
