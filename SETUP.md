# Hướng Dẫn Cài Đặt 1 Lần — AI Daily Radar App (Miễn Phí 100%)

Tài liệu này hướng dẫn từng bước bấm chuột để bạn đưa **AI Daily Radar** chạy tự động hoàn toàn trên đám mây (GitHub Actions + GitHub Pages + Web Push) mà **không cần bật máy tính, không cần Telegram, không cần thẻ tín dụng**.

---

## Bước 1: Lấy `GEMINI_API_KEY` miễn phí (Google AI Studio)

1. Mở trình duyệt và truy cập: https://aistudio.google.com/apikey
2. Đăng nhập bằng tài khoản Google của bạn.
3. Bấm nút **Create API key** -> chọn tạo mới -> bấm **Copy** để lưu lại chuỗi khóa (bắt đầu bằng `AIza...`).

> **Lưu ý:** Gemini API Free Tier hoàn toàn miễn phí và không yêu cầu thẻ tín dụng. Hệ thống chỉ gom tất cả tin vào **1 request duy nhất mỗi ngày**, đồng thời có sẵn cơ chế tự động chuyển sang `KeywordFallbackSummarizer` nếu gặp giới hạn.

---

## Bước 2: Sinh cặp khóa VAPID miễn phí bằng 1 lệnh

Mở Terminal (PowerShell / CMD / Terminal) tại thư mục dự án và chạy:

```bash
pip install -r requirements.txt
python scripts/generate_vapid.py
```

Màn hình sẽ in ra 2 chuỗi **base64url trên 1 dòng duy nhất** (không xuống dòng):
- **Khóa 1 (`VAPID_PUBLIC_KEY`):** dùng công khai cho ứng dụng PWA.
- **Khóa 2 (`VAPID_PRIVATE_KEY`):** giữ bí mật tuyệt đối, chỉ dán vào GitHub Secrets.

---

## Bước 3: Dán `VAPID_PUBLIC_KEY` vào PWA & Đẩy code lên GitHub

1. Mở file `docs/config.js` trong dự án.
2. Dán chuỗi **Khóa 1** vừa sinh vào dòng `VAPID_PUBLIC_KEY`:
   ```js
   VAPID_PUBLIC_KEY: "DÁN_CHUỖI_PUBLIC_KEY_1_DÒNG_VÀO_ĐÂY",
   ```
3. (Tùy chọn) Mở `config.yaml` để chỉnh lại danh sách `topics`, `priority_keywords`, `exclude_keywords` hoặc `github_min_stars` theo sở thích của bạn.
4. Tạo một repository mới trên https://github.com/new (có thể để **Public** để dùng GitHub Pages miễn phí; các khóa bí mật nằm hoàn toàn trong GitHub Secrets nên vẫn an toàn tuyệt đối).
5. Đẩy mã nguồn lên GitHub:
   ```bash
   git init
   git add .
   git commit -m "feat: initial AI Daily Radar App"
   git branch -M main
   git remote add origin https://github.com/<USERNAME>/<REPO_NAME>.git
   git push -u origin main
   ```

---

## Bước 4: Bật GitHub Pages từ thư mục `/docs`

1. Mở repository của bạn trên GitHub.
2. Bấm tab **Settings** (góc trên bên phải thanh menu repo).
3. Ở thanh bên trái, chọn mục **Pages** (trong nhóm *Code and automation*).
4. Tại mục **Build and deployment**:
   - **Source:** chọn **Deploy from a branch**.
   - **Branch:** chọn nhánh **`main`** và thư mục **`/docs`**.
   - Bấm **Save**.
5. Chờ khoảng 30–60 giây rồi tải lại trang. GitHub sẽ hiển thị đường link ứng dụng PWA của bạn dạng:
   `https://<USERNAME>.github.io/<REPO_NAME>/`

---

## Bước 5: Cài PWA ra màn hình chính điện thoại

### Trên iPhone (iOS 16.4+ — bắt buộc dùng Safari)
1. Mở **Safari** và truy cập đường link GitHub Pages ở Bước 4.
2. Bấm nút **Chia sẻ (Share)** (biểu tượng ô vuông có mũi tên hướng lên ở cạnh dưới).
3. Cuộn xuống và chọn **Thêm vào Màn hình chính (Add to Home Screen)** -> bấm **Thêm (Add)**.
4. Quay ra màn hình chính iPhone và **mở ứng dụng AI Radar từ icon vừa tạo** (iOS chỉ hỗ trợ Web Push khi mở từ icon trên màn hình chính).

### Trên Android (Chrome)
1. Mở **Chrome** và truy cập đường link GitHub Pages ở Bước 4.
2. Bấm biểu tượng **3 chấm (⋮)** góc trên bên phải -> chọn **Cài đặt ứng dụng (Install app)** hoặc **Thêm vào màn hình chính**.
3. Mở ứng dụng **AI Radar** vừa cài trên màn hình chính.

---

## Bước 6: Bật thông báo đẩy & Copy mã thiết bị (`PushSubscription JSON`)

1. Trong ứng dụng **AI Daily Radar** trên điện thoại, bấm biểu tượng **Cái chuông (🔔)** ở góc trên bên phải.
2. Bấm nút **"Bật thông báo trên máy này"**.
3. Chọn **Cho phép (Allow)** khi điện thoại hỏi quyền gửi thông báo.
4. Ngay khi đăng ký thành công, một ô chứa chuỗi JSON sẽ hiện ra -> bấm nút **"Copy 1 chạm"**.

> **Mẹo dùng nhiều thiết bị (ví dụ: cả iPhone và máy tính):**
> Copy JSON của từng máy rồi ghép chúng vào một mảng JSON ngăn cách bằng dấu phẩy:
> `[{"endpoint":"...máy 1..."}, {"endpoint":"...máy 2..."}]`

---

## Bước 7: Dán Secrets lên GitHub

1. Trên GitHub, vào repo của bạn -> **Settings** -> menu trái chọn **Secrets and variables** -> **Actions**.
2. Bấm nút **New repository secret** và tạo lần lượt 4 secret sau:

| Tên Secret | Giá trị cần dán |
| :--- | :--- |
| `GEMINI_API_KEY` | Khóa Gemini API lấy ở Bước 1 (`AIza...`) |
| `VAPID_PRIVATE_KEY` | **Khóa 2** (chuỗi base64url 1 dòng) sinh ở Bước 2 |
| `VAPID_CLAIMS_EMAIL` | Email của bạn, ví dụ: `mailto:tenban@gmail.com` |
| `PUSH_SUBSCRIPTION_JSON` | Chuỗi JSON vừa copy ở Bước 6 (1 object hoặc mảng nhiều thiết bị) |

> **Lưu ý:** `GITHUB_TOKEN` đã được GitHub Actions tự cấp sẵn, bạn **không cần** tạo thủ công.

---

## Bước 8: Chạy thử lần đầu & Kiểm tra thông báo đẩy

1. Vào tab **Actions** trên repository GitHub của bạn.
2. Chọn workflow **AI Daily Radar Digest** ở cột bên trái.
3. Bấm nút **Run workflow** (bên phải) -> chọn nhánh `main` -> bấm **Run workflow** màu xanh.
4. Theo dõi tiến trình (khoảng 1–2 phút):
   - Bước `Run unit tests (pytest)` chạy kiểm thử tự động.
   - Bước `Run AI Daily Radar Agent` thu thập dữ liệu, lọc Quality Gate, tóm tắt bằng Gemini và xuất JSON.
   - Bước `Commit and push` đẩy bản tin mới lên nhánh `main` và đợi **45 giây** để GitHub Pages cập nhật.
   - Bước `Send Web Push notification` gửi thông báo đẩy về điện thoại của bạn.
5. Bấm vào thông báo trên điện thoại — ứng dụng **AI Daily Radar** sẽ mở thẳng vào bản tin hôm nay!

Từ ngày mai trở đi, hệ thống sẽ tự động chạy mỗi sáng lúc **08:00 giờ Việt Nam (01:00 UTC)** mà bạn không cần làm gì thêm.

---

## Chạy thử trên máy cá nhân (Tùy chọn cho lập trình viên)

```bash
# Chạy toàn bộ unit test
pytest -v

# Chạy thử lấy dữ liệu thật từ API, xuất JSON vào docs/data/ nhưng KHÔNG gửi Web Push
python main.py --dry-run

# Xem trước giao diện PWA tại http://localhost:8000
python -m http.server 8000 --directory docs
```

---

## Nâng cấp & Mở rộng sau này (Không cần sửa `main.py`)

- **Đổi chủ đề / từ khóa / ngưỡng lọc / model LLM:** chỉ cần sửa `config.yaml`.
- **Tinh chỉnh văn phong tóm tắt:** chỉ cần sửa `prompts/summarize.md`.
- **Thêm nguồn tin mới:** tạo 1 file `.py` mới trong `src/fetchers/`, kế thừa `BaseFetcher`, gắn decorator `@FetcherRegistry.register("ten_nguon")` và bật nó trong `config.yaml`.
