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
2. Trong thư mục đó, tạo file tên **`.env`** (có dấu chấm ở đầu) với nội dung:
   ```
   GEMINI_API_KEY=key_cua_ban
   ```
   Không có dấu cách, không có dấu ngoặc kép.
4. (Không bắt buộc) Muốn đổi model AI thì thêm một dòng vào `.env`, các model cách nhau bằng dấu phẩy, app thử theo thứ tự:
   ```
   GEMINI_MODELS=gemini-4-neon,gemini-3.5-flash-lite
   ```
   Xóa dòng này là quay về mặc định. Model trả phí (như `gemini-4-neon`) cần bật thanh toán cho API key.

---

## 2. Chuẩn bị game

Vào **Settings → Video/Graphics** của game, đổi chế độ màn hình sang **Borderless** (hoặc **Windowed**).

> Ở chế độ **Fullscreen**, game chặn mọi cửa sổ vẽ đè lên, nên bản dịch sẽ không hiện ra.

---

## 3. Chạy app

**Bấm đúp `run.bat`.** Lần đầu app sẽ tự cài thư viện (chờ một lúc). Sau đó hiện ra:
- một **cửa sổ đen**: nơi app ghi lại những gì nó làm, cứ để đó;
- cửa sổ **TFT Translator** (bảng điều khiển): dòng chữ xanh trên cùng nhắc các phím đang dùng.
- một **icon "TFT" màu xanh** ở góc phải dưới màn hình, cạnh đồng hồ (nếu không thấy, bấm mũi tên **^** cạnh đồng hồ).

Bấm **X** trên bảng điều khiển chỉ **giấu nó đi**, app vẫn chạy. Muốn mở lại: **bấm vào icon TFT**.

Chuyển sang game và dùng các phím dưới đây.

| Phím / thao tác | Tác dụng |
|---|---|
| **F7** | Nếu đang mở **tooltip** hoặc **màn hình chọn thẻ** (ví dụ 3 lõi) thì chỉ dịch cái đó. Nếu không thì dịch **cả màn hình**: cửa hàng tướng, tộc hệ, menu, nút bấm. |
| **F8** | **Hiện lại bản dịch vừa rồi** ngay lập tức, không gọi AI. Dùng khi bản dịch lỡ tự ẩn hoặc bị click mất mà màn hình game vẫn như cũ. |
| **F9** | Đưa **bảng điều khiển** lên trên game. |
| **Click chuột** | Ẩn bản dịch. Nếu đang hiện "Translating..." thì click sẽ **hủy** lần dịch đó. |
| Chờ **20 giây** | Bản dịch tự ẩn. |
| **F10** | Tắt app. |
| **Icon TFT** cạnh đồng hồ | Bấm chuột trái: mở bảng điều khiển. Chuột phải: menu **Open control panel / Translation history** (xem lại bản dịch) **/ User guide** (mở hướng dẫn này) **/ Quit** (tắt app). |

**Nhớ thẻ đã dịch (thử nghiệm, tắt sẵn):** bật ô **"Remember translated cards"** trong Settings thì lần sau gặp lại đúng chỗ đó, bản dịch hiện **ngay lập tức** kèm dòng *"Checking for new text..."*. Vài giây sau AI kiểm tra lại cả màn hình và bổ sung những gì mới. Nếu lúc đó Google bị quá tải, bản dịch đã nhớ **vẫn được giữ** trên màn hình. Tướng thì **không** được nhớ, vì khung tướng thay đổi theo cấp sao và tiến độ mở khóa. Muốn app quên hết thì xóa thư mục `cache`. **Lưu ý:** khi thử trong game thật, tính năng này có lúc nhận nhầm một lõi khác nằm cùng chỗ và hiện sai bản dịch trong vài giây (trước khi AI sửa lại), nên nó được tắt sẵn.

**Mẹo khi dùng:**
- Rê chuột lên tướng hoặc trang bị cho tooltip hiện ra, **giữ nguyên chuột**, rồi bấm **F7**.
- Bấm F7 xong thì **đừng click** cho đến khi bản dịch hiện ra, vì click sẽ hủy lần dịch.
- Muốn dịch cả màn hình thì dời chuột ra chỗ trống cho tooltip tắt đi, rồi bấm **F7**.
- Màn hình game thay đổi thì bấm F7 lại. Bản dịch là "ảnh chụp" tại lúc bấm, không tự cập nhật.

---

## 4. Tùy chỉnh (tab Settings của bảng điều khiển)

Bấm **F9** để đưa bảng điều khiển lên, chọn tab **Settings**. Không cần sửa code.

**Đổi phím:**
1. Bấm vào nút có tên phím hiện tại (ví dụ **F7**). Nút sẽ đổi thành **"Press a key..."**.
2. Bấm phím bạn muốn dùng. Hỗ trợ **F1–F12**, chữ cái, chữ số, **Page Up/Down, Home, End, Insert, Delete**.
3. Bấm **Esc** nếu muốn hủy.

> ⚠️ App **không chặn** phím khỏi game. Nếu chọn phím TFT đang dùng (**D** đổi tướng, **F** mua XP, **E** bán tướng, **W** di chuyển tướng), cửa sổ sẽ cảnh báo: bấm phím đó sẽ vừa làm việc trong game vừa dịch. Hai chức năng không được dùng chung một phím.

**Chỉ dịch khi đang ở trong game:** ở mục **Game window**, bấm **Detect** rồi trong 5 giây click vào cửa sổ game, sau đó bấm **Save**. Từ đó phím dịch, F8 và nút chuột chỉ hoạt động khi game đang được chọn; ở ngoài game bấm Q vẫn gõ ra chữ bình thường. F9 và F10 vẫn dùng được ở mọi nơi. Bấm **Clear** rồi **Save** để dịch ở mọi cửa sổ như trước.

**Dùng nút chuột:** ở mục **Mouse buttons**, chọn nút chuột để **dịch** hoặc **hiện lại bản dịch vừa rồi**: **Middle button** (bấm con lăn), **Side button 1** hoặc **Side button 2** (2 nút bên hông chuột; nút nào là 1, nút nào là 2 tùy loại chuột, cứ thử). Chuột trái và chuột phải không chọn được vì game cần dùng. Nếu nút hông không ăn, kiểm tra phần mềm của chuột xem nút đó có đang được gán việc khác không.

**Các cài đặt khác:**

| Cài đặt | Ý nghĩa |
|---|---|
| **Language** | Ngôn ngữ dịch: Vietnamese hoặc English |
| **Auto-hide after (seconds)** | Số giây trước khi bản dịch tự ẩn (5–120) |
| **Show descriptions under the name** | Bật: mô tả hiện ngay trên tooltip. Tắt: mô tả luôn nằm trong khung bên cạnh |
| **Side panel position** | Khung mô tả nằm bên phải (Right) hay bên trái (Left) |

Bấm **Save** là **áp dụng ngay**, không cần tắt app. **Undo changes** bỏ những thay đổi chưa lưu. **Reset to defaults** đưa mọi thứ về mặc định.

**Tab History** (xem lại bản dịch): mọi bản dịch đều được lưu lại, mới nhất ở trên. Bấm vào một dòng để xem lại **ảnh gốc** (tấm thẻ / khung tooltip, cắt từ màn hình lúc dịch) cùng tên và mô tả, **không cần dịch lại**. Ảnh chỉ lưu trên máy bạn, trong thư mục `cache`. Gõ vào ô **Search** để tìm (tên, chữ gốc hoặc mô tả). Mở nhanh: chuột phải icon TFT → **Translation history**.

**Tab Tools** (dành cho người phát triển app):

| Nút | Tác dụng |
|---|---|
| **Update game data** | Tải tên chính thức mới nhất của game (khi game ra mùa mới). Dùng được ngay, không cần tắt app. |
| **Run tests** | Chạy unit test. Cuối cùng phải ra `... passed`. |
| **Run evaluation** | Chấm điểm độ chính xác và tốc độ dịch. Trong lúc chạy, F7 tạm khóa. |

Cài đặt được lưu trong file `settings.json`. Nếu lỡ làm hỏng file này, cứ xóa nó đi, app sẽ tự tạo lại file mặc định.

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
- Lưu file là có hiệu lực ngay ở lần bấm F7 tiếp theo, **không cần tắt app**.

Khi chơi thấy từ nào bị dịch sai, thêm từ đó vào đây.

**Mùa mới chưa có tên chính thức?** Khi game vừa ra mùa mới, dữ liệu tên chính thức (nút **Update game data**) thường chưa kịp cập nhật, nên AI có thể tự đặt sai tên tộc/hệ (ví dụ gọi フロントマン là "Big Shot"). Thêm tên đúng vào glossary, app sẽ **tự thay** tên AI đặt bằng tên của bạn:

```json
"フロントマン": {"en": "Frontman"}
```

Chỉ có `"en"` cũng được: thiếu ngôn ngữ nào thì app bỏ qua ngôn ngữ đó.

---

## 6. Xử lý sự cố

| Hiện tượng | Cách xử lý |
|---|---|
| Bấm F7 mà **không thấy gì trên game** | Đổi game sang **Borderless/Windowed** (mục 2). Nếu vẫn không được, chuột phải `run.bat` → **Run as administrator**. |
| Dịch **chậm** | Xem dòng **`Timing:`** trong cửa sổ đen sau mỗi lần dịch: nó ghi thời gian chụp màn hình, AI trả lời (kèm số giây phải chờ vì Google bận) và bước kiểm tra. Phần lớn thời gian thường là **AI**; nếu có chữ "Google busy" thì là do máy chủ Google quá tải. |
| Hiện **"Google is busy, trying again..."** hoặc cửa sổ đen báo **`503 UNAVAILABLE`** | Máy chủ Google đang quá tải. App tự thử model khác, rồi tự chờ 2 giây, 4 giây và thử lại. Nếu vẫn bận, chờ 1–2 phút rồi bấm lại. |
| Hiện **"Took too long"** | Mạng chậm hoặc Google quá tải. Bấm F7 lại. |
| Hiện **"Error, see the terminal"** | Xem dòng lỗi cuối cùng trong cửa sổ đen. Lỗi có chữ `API key` thì kiểm tra lại file `.env`. |
| Bản dịch **lệch vị trí một chút** | Bình thường, vì vị trí chữ do AI ước lượng. |
| Bản dịch **sai nghĩa** một từ | Thêm từ đó vào `glossary.json` (mục 5). |
| Báo lỗi **`No module named ...`** | Bấm đúp `setup.bat` để cài lại thư viện. |

---

## 7. Lưu ý

- Key Gemini miễn phí có **giới hạn số lần gọi mỗi phút / mỗi ngày**. Đừng bấm liên tục.
- App **chỉ chụp màn hình**, không đọc hay can thiệp vào dữ liệu của game.
- Ảnh chụp màn hình được gửi tới Google Gemini để dịch. Đừng bấm F7 khi màn hình đang hiện thông tin cá nhân.
