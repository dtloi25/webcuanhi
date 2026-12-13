# Kế Hoạch Học Tập: Xây Dựng Backend Python + FastAPI cho Dự Án "Thư Viện Học Liệu"

Tài liệu này tổng hợp lộ trình các kiến thức cần học để bạn có thể **tự hiểu, tự code lại từ đầu và mở rộng** phần backend của dự án `web_nki.2511`. Mỗi giai đoạn đều gắn trực tiếp với các file thực tế trong thư mục `backend/`.

---

## Tổng quan lộ trình (dự kiến 3–4 tuần)

1. **Giai đoạn 1:** Nền tảng Python & môi trường phát triển (2–3 ngày)
2. **Giai đoạn 2:** Giao thức HTTP, REST API & FastAPI cơ bản (4–5 ngày)
3. **Giai đoạn 3:** Cơ sở dữ liệu SQLite & ngôn ngữ SQL (4–5 ngày)
4. **Giai đoạn 4:** Xác thực & Bảo mật tài khoản (Auth, Hashing, JWT, Cookie) (4–5 ngày)
5. **Giai đoạn 5:** Xử lý Upload / Download File PDF & Kết nối Frontend (3–4 ngày)
6. **Giai đoạn 6:** Kiểm thử, Bảo mật nâng cao & Triển khai lên mạng (Deploy) (3–4 ngày)

---

## Giai đoạn 1: Nền tảng Python & Môi trường làm việc

### Kiến thức cần học
- [ ] **Python cơ bản:** biến, hàm, `dict`, `list`, vòng lặp, xử lý ngoại lệ (`try / except`).
- [ ] **Type Hints (Gợi ý kiểu dữ liệu):** `str`, `int`, `Optional[dict]`, `list[str]`, `tuple[str, str]` — FastAPI dựa rất mạnh vào Type Hints.
- [ ] **Làm việc với file & hệ thống:** thư viện chuẩn `pathlib.Path`, biến môi trường `os.environ`.
- [ ] **Môi trường ảo (`venv`) & `pip`:** hiểu tại sao phải tạo `.venv`, cách cài thư viện và quản lý bằng `requirements.txt`.
- [ ] **Cấu trúc module / package trong Python:** vai trò của `__init__.py` và import tương đối (`from .database import get_connection`).

### Áp dụng vào dự án
- Đọc lại `backend/requirements.txt` và thử tự tạo môi trường `.venv` từ đầu.
- Hiểu vì sao phải có `.gitignore` để không đẩy `.venv/`, `app.db`, `uploads/` lên Git.

---

## Giai đoạn 2: HTTP, REST API & FastAPI cơ bản

### Kiến thức cần học
- [ ] **Mô hình Client – Server & HTTP:**
  - HTTP Methods: `GET` (lấy), `POST` (tạo mới), `PUT/PATCH` (cập nhật), `DELETE` (xóa).
  - HTTP Status Codes: `200 OK`, `201 Created`, `204 No Content`, `400 Bad Request`, `401 Unauthorized`, `404 Not Found`, `409 Conflict`, `413 Payload Too Large`.
  - Cấu trúc Request/Response: URL, Path Parameter (`/documents/{doc_id}`), Headers, Body (JSON & FormData), Cookies.
- [ ] **FastAPI & Uvicorn:**
  - Cách khởi tạo `app = FastAPI()` và chạy server ASGI bằng `uvicorn`.
  - Viết route với `@app.get`, `@app.post`, `@app.delete`.
  - Sử dụng **Swagger UI** (`/docs`) để đọc và test API trực tiếp.
- [ ] **Pydantic (`BaseModel`):**
  - Định nghĩa schema dữ liệu vào/ra (`RegisterRequest`, `LoginRequest`, `DocumentPublic`).
  - Tự động kiểm tra (validate) độ dài chuỗi, kiểu dữ liệu bằng `Field(min_length=..., max_length=...)`.
- [ ] **Xử lý lỗi chuẩn trong FastAPI:** dùng `HTTPException(status_code=..., detail=...)`.
- [ ] **Phục vụ file tĩnh (Static Files):** `StaticFiles` và `FileResponse`.

### Áp dụng vào dự án
- Đọc file `backend/schemas.py` và các route cơ bản trong `backend/main.py`.
- **Bài tập nhỏ:** Tự viết thêm endpoint `GET /api/health` trả về `{"status": "ok"}` và test trên `/docs`.

---

## Giai đoạn 3: Cơ sở dữ liệu (SQLite & SQL)

### Kiến thức cần học
- [ ] **Thiết kế bảng quan hệ (Relational Database):**
  - Khóa chính (`PRIMARY KEY`), ràng buộc duy nhất (`UNIQUE`), không rỗng (`NOT NULL`).
  - Khóa ngoại (`FOREIGN KEY`) và quan hệ **1-nhiều** (1 `user` có nhiều `documents`), `ON DELETE CASCADE`.
  - Index (`CREATE INDEX`) để tăng tốc truy vấn theo `owner_id` và `uploaded_at`.
- [ ] **Các câu lệnh SQL cơ bản:**
  - `CREATE TABLE IF NOT EXISTS`
  - `INSERT INTO ... VALUES (?, ?, ?)`
  - `SELECT ... FROM ... WHERE ... ORDER BY ...`
  - `DELETE FROM ... WHERE ...`
- [ ] **Phòng chống SQL Injection:** luôn dùng **Parameterized Queries** (dấu `?` trong `sqlite3`), tuyệt đối không cộng chuỗi SQL trực tiếp.
- [ ] **Thư viện `sqlite3` trong Python:** `connect`, `row_factory = sqlite3.Row`, context manager `with get_connection() as conn:` để tự động commit/rollback.

### Áp dụng vào dự án
- Đọc kỹ `backend/database.py` và các câu truy vấn SQL trong `backend/main.py`.
- **Bài tập nhỏ:** Viết thêm tính năng **sửa tên học phần** (`PATCH /api/documents/{doc_id}`) sử dụng câu lệnh `UPDATE documents SET course = ? WHERE id = ? AND owner_id = ?`.

---

## Giai đoạn 4: Xác thực người dùng & Bảo mật (Authentication)

### Kiến thức cần học
- [ ] **Không bao giờ lưu mật khẩu dạng chữ thường (plain text):**
  - Hiểu khái niệm **Hash** (hàm băm một chiều), **Salt** (chuỗi ngẫu nhiên chống bảng cầu vồng Rainbow Table).
  - Cách dùng `hashlib.pbkdf2_hmac("sha256", ...)` (hoặc `bcrypt` / `argon2`) và so sánh an toàn thời gian hằng bằng `hmac.compare_digest`.
- [ ] **JWT (JSON Web Token):**
  - Cấu trúc 3 phần của JWT: `Header.Payload.Signature`.
  - Tạo token (`jwt.encode`) có thời gian hết hạn (`exp`), giải mã & xác thực (`jwt.decode`) bằng thư viện `PyJWT`.
- [ ] **Quản lý phiên đăng nhập bằng `HttpOnly` Cookie:**
  - Khác biệt giữa lưu token ở `localStorage` vs `HttpOnly Cookie` (chống XSS).
  - Ý nghĩa các thuộc tính cookie: `httponly=True`, `samesite="lax"`, `secure=True`, `max_age` (ghi nhớ đăng nhập vs phiên tạm thời).
- [ ] **Dependency Injection trong FastAPI (`Depends`):**
  - Viết hàm phụ thuộc `get_optional_user` và `require_user` để bảo vệ các route cần đăng nhập.
- [ ] **Phân quyền (Authorization):**
  - Luôn kiểm tra `WHERE id = ? AND owner_id = ?` khi xem/xóa tài liệu để người dùng A không thể truy cập hoặc xóa file của người dùng B (chống lỗi IDOR).

### Áp dụng vào dự án
- Đọc toàn bộ `backend/auth.py` và các route `/api/auth/*` trong `backend/main.py`.
- **Bài tập nhỏ:** Viết thêm endpoint `POST /api/auth/change-password` cho phép người dùng đang đăng nhập đổi mật khẩu (phải xác minh mật khẩu cũ trước).

---

## Giai đoạn 5: Xử lý File Upload / Download & Kết nối Frontend

### Kiến thức cần học
- [ ] **Upload file với `multipart/form-data`:**
  - Dùng `Form(...)` và `UploadFile = File(...)` cùng `python-multipart`.
  - `async / await` cơ bản khi đọc file (`await file.read()`).
- [ ] **Bảo mật khi nhận file người dùng:**
  - Không dùng trực tiếp tên file gốc làm đường dẫn lưu trên ổ đĩa (chống Path Traversal) → đổi tên file lưu thành `UUID` (`<doc_id>.pdf`).
  - Kiểm tra đuôi file (`.pdf`), giới hạn dung lượng (50 MB) và kiểm tra **Magic Bytes** (`%PDF-`) để chắc chắn đúng định dạng PDF.
- [ ] **Trả file về trình duyệt:**
  - `FileResponse` với `media_type="application/pdf"`.
  - Mã hóa tên file tiếng Việt UTF-8 trong header `Content-Disposition` bằng `urllib.parse.quote` (`filename*=UTF-8''...`).
- [ ] **Kết nối Frontend với Backend:**
  - Hiểu **CORS** (`CORSMiddleware`) và lý do cần `allow_credentials=True` khi gửi cookie khác cổng.
  - Gọi API từ JavaScript bằng `fetch(..., { credentials: "include" })`, gửi JSON và `FormData`, xử lý mã lỗi từ backend.

### Áp dụng vào dự án
- Đọc hàm `upload_document`, `download_document` trong `backend/main.py` và hàm `apiRequest` trong `index.html`.
- **Bài tập nhỏ:** Thêm cột `is_public` vào bảng `documents` để người dùng chọn chia sẻ tài liệu công khai cho mọi người cùng xem hoặc giữ riêng tư.

---

## Giai đoạn 6: Kiểm thử & Triển khai lên mạng (Testing & Deployment)

### Kiến thức cần học
- [ ] **Kiểm thử tự động (Testing):**
  - Học `pytest` và `fastapi.testclient.TestClient` (hoặc `httpx`) để tự động kiểm tra các luồng đăng ký, đăng nhập, upload, xóa mỗi khi sửa code.
- [ ] **Cấu hình theo môi trường (`.env`):**
  - Quản lý `JWT_SECRET_KEY`, `COOKIE_SECURE`, đường dẫn DB bằng biến môi trường (thư viện `python-dotenv`).
- [ ] **Đưa ứng dụng lên Internet (Deploy):**
  - Deploy FastAPI miễn phí lên **Render** hoặc **Railway**.
  - Khi lên production thực tế, nâng cấp dần:
    - Chuyển từ **SQLite** → **PostgreSQL** (dùng thêm **SQLAlchemy** + **Alembic** để quản lý migration).
    - Chuyển lưu file PDF từ ổ đĩa cục bộ (`uploads/`) → **Cloudflare R2** hoặc **AWS S3** để file không bị mất khi server khởi động lại.

---

## Tài liệu học miễn phí chất lượng

- **FastAPI Official Tutorial (cực kỳ dễ hiểu):** https://fastapi.tiangolo.com/tutorial/
- **SQL cơ bản tương tác trực tiếp trên web:** https://sqlbolt.com/
- **MDN Web Docs — HTTP & Fetch API:** https://developer.mozilla.org/en-US/docs/Web/HTTP
- **OWASP Cheat Sheet (Bảo mật Auth & Password):** https://cheatsheetseries.owasp.org/

---

## Mẹo học hiệu quả với chính dự án này

1. **Đọc – Hiểu – Tự viết lại:** Mở từng file trong `backend/`, đọc hiểu từng dòng, sau đó tạo một thư mục nháp và thử tự code lại không nhìn mẫu.
2. **Tận dụng `/docs`:** Mỗi lần viết xong một API, mở `http://127.0.0.1:8000/docs` để bấm **Try it out** và quan sát Request/Response thực tế.
3. **Mở rộng từng tính năng nhỏ:** Sau khi nắm vững bản hiện tại, hãy lần lượt tự làm thêm: *Sửa tên học phần* → *Đổi mật khẩu* → *Chia sẻ tài liệu công khai/riêng tư* → *Phân trang danh sách*.
