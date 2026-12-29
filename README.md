# NSHM JS Decode & Extraction Guide

Tài liệu mô tả cách hoạt động của tool giải mã source JavaScript đã build của `nshm` (ví dụ `js/main-WTF6WA6Z.js`) để sau này nếu mất file `decode_all.py` vẫn có thể viết lại nhanh chóng.

---

## 1. Cách sử dụng

- **Chạy nhanh (Windows):** double-click `decode_all.bat`
- **Chạy bằng dòng lệnh:**
  ```powershell
  python decode_all.py
  # hoặc truyền file JS khác:
  python decode_all.py js/main-XXXX.js
  ```

---

## 2. Đầu vào & Đầu ra

| Vai trò | Đường dẫn | Mô tả |
|---|---|---|
| Đầu vào | `js/main-*.js` | File bundle Angular đã minify, các ký tự tiếng Trung bị mã hóa dạng `\uXXXX`. |
| Đầu ra 1 | `main.decoded.js` | File gốc đã giải mã Unicode sang UTF-8 (vẫn giữ minify 1 dòng). |
| Đầu ra 2 | `decoded/main.formatted.js` | Toàn bộ source JS đã giải mã + xuống dòng & thụt lề dễ đọc/tìm kiếm. |
| Đầu ra 3 | `decoded/labels.zh.txt` | Danh sách nhãn tiếng Trung duy nhất đã sắp xếp. |
| Đầu ra 4 | `decoded/summary_report.txt` | Các hàm công thức PVE/PVP chính đã được tách riêng và format. |
| Đầu ra 5 | `decoded/buff_catalog.json` | Danh sách toàn bộ lời gọi `setBuff(...)` kèm nhãn `PVE` / `PVP`. |
| Đầu ra 6 | `decoded/equipment_maps.txt` | Các mục trang bị / độc trân có dạng `t.set("...", e)`. |

---

## 3. Logic chi tiết của từng bước (để viết lại từ đầu)

### Bước 1: Giải mã Unicode Escape (`\uXXXX` → UTF-8)
- Dùng regex tìm tất cả chuỗi `\u` theo sau bởi đúng 4 ký tự hex:
  ```python
  re.sub(r'\\u([0-9a-fA-F]{4})', _replace, text)
  ```
- Chuyển mã hex sang ký tự bằng `chr(int(hex_str, 16))`.
- **Quan trọng:** bỏ qua khoảng UTF-16 surrogate (`0xD800 <= code <= 0xDFFF`) để tránh lỗi `UnicodeEncodeError` khi ghi file UTF-8.

### Bước 2: Trích xuất nhãn tiếng Trung
- Quét bằng regex dải CJK Unified Ideographs:
  ```python
  sorted(set(m.strip() for m in re.findall(r'[\u4e00-\u9fff]{2,24}', decoded)))
  ```
- Ghi mỗi nhãn trên một dòng vào `decoded/labels.zh.txt`.

### Bước 3: Beautify nhẹ file JS đã minify (`light_format_js`)
- Duyệt từng ký tự một, theo dõi trạng thái chuỗi (`'`, `"`, `` ` ``) và ký tự thoát (`\`):
  - Khi **đang trong chuỗi**: giữ nguyên ký tự (không chèn xuống dòng).
  - Khi **ngoài chuỗi**:
    - Gặp `{`: ghi `{\n`, tăng `indent`, thêm khoảng trắng `'  ' * min(indent, 12)`.
    - Gặp `}`: giảm `indent`, ghi `\n` + khoảng trắng + `}`.
    - Gặp `;`: ghi `;\n` + khoảng trắng.
- Mục đích: đủ nhẹ để xử lý file ~1.5 MB trong vài giây mà không cần cài thêm thư viện ngoài (như `prettier` hay `jsbeautifier`).

### Bước 4: Tách các hàm công thức chính (`extract_brace_block` + `extract_named_methods`)
- Danh sách tên hàm mục tiêu:
  ```python
  [
      'getEquipmentBuff',
      'getSchoolBuff',
      'getSundayBuff',
      'getInternalSkillBuff',
      'getWuYunBuff',
      'getSkillBuff',
      'getOtherBuff',
      'getPVEBuff',
      'getPVPBuff',
  ]
  ```
- Tìm vị trí mở hàm bằng regex:
  ```python
  rf'\b{re.escape(name)}\s*\([^)]*\)\s*\{{'
  ```
- Đếm cặp ngoặc `{` / `}` cân bằng (bỏ qua dấu ngoặc nằm trong chuỗi `'`, `"`, `` ` ``) để lấy trọn thân hàm (giới hạn `max_len = 20000`).
- **Phân loại PVE / PVP:** trong bản bundle hiện tại, phần logic PVP nằm sau offset ~`1,300,000` ký tự (`pos > 1_300_000`). *(Nếu bản build mới đổi vị trí, có thể cập nhật lại mốc này hoặc kiểm tra hàm nào có `soilSundayLevel` / `schoolRestrainedPercentage`.)*

### Bước 5: Trích xuất `setBuff(...)` và bản đồ trang bị
- **Danh mục buff (`decoded/buff_catalog.json`):**
  ```python
  re.finditer(r'setBuff\(([^;)]{1,260})\)', decoded)
  ```
  Lưu `{ "offset": pos, "scope": "PVP" if pos > 1_300_000 else "PVE", "call": match }`.
- **Bản đồ trang bị / độc trân (`decoded/equipment_maps.txt`):**
  ```python
  re.findall(r'[^;{]{0,220}t\.set\("[^"]+",e\)', decoded)
  ```

---

## 4. Lưu ý khi đối chiếu dữ liệu với game

- Một số dữ liệu trong `nshm` có thể lệch hoặc chưa cập nhật so với trong game thực tế:
  - **Độc trân Khốc Tiếu Nữ – Song Sinh:** `nshm` nhân cứng kỳ vọng `0.9` (Quẻ Cười) và `0.1` (Quẻ Khóc), thay vì số gốc trên vật phẩm.
  - **Bộ Bách Luyện PVP (`听澜`, `靖渊`, `凝辉`, `昭岳`):** `nshm` chỉ cộng `+2.5% Tấn Công`, chưa cộng phần `+10.0%` (Lv.181) / `+10.2%` (Lv.183) sát thương/trị liệu như mô tả trong cửa hàng Dương Uy.
- Nên luôn dùng thư mục `decoded/` làm tài liệu tham khảo công thức gốc, và kiểm chứng lại chỉ số trang bị theo ảnh chụp trong game.
