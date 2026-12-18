import math
import os
import re
import time
import uuid
from pathlib import Path
from typing import Optional
from urllib.parse import quote

from fastapi import Depends, FastAPI, File, Form, HTTPException, Query, Response, UploadFile, status
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles

from .auth import (
    COOKIE_NAME,
    RESET_TOKEN_TTL_SECONDS,
    TOKEN_EXPIRE_DAYS,
    create_access_token,
    generate_reset_code,
    get_optional_user,
    hash_password,
    hash_reset_token,
    require_admin,
    require_user,
    send_reset_email,
    verify_password,
)
from .database import UPLOAD_DIR, get_connection, init_db
from .schemas import (
    AdminUserItem,
    AuthResponse,
    ChangePasswordRequest,
    DocumentFilters,
    DocumentListResponse,
    DocumentPublic,
    DocumentUpdateRequest,
    ForgotPasswordRequest,
    LoginRequest,
    RegisterRequest,
    ResetPasswordRequest,
    UpdateUserRoleRequest,
    UserPublic,
)

ROOT_DIR = Path(__file__).resolve().parent.parent
MAX_UPLOAD_BYTES = 50 * 1024 * 1024  # 50 MB
EMAIL_REGEX = re.compile(r"^[^\s@]+@[^\s@]+\.[^\s@]+$")

DEFAULT_SUBJECTS = [
    "Công nghệ thông tin",
    "Kinh tế - Kế toán",
    "Toán - Khoa học cơ bản",
    "Ngoại ngữ",
    "Kỹ năng - Đại cương",
    "Khác",
]

BUNDLED_FILES = [
    {
        "id": "nlkt1-tn20",
        "course": "NLKT1_TN20%",
        "subject": "Kinh tế - Kế toán",
        "ownerId": None,
        "ownerName": "Hệ thống",
        "fileName": "NLKT1_TN20%.pdf",
        "fileUrl": "/file/NLKT1_TN20%25.pdf",
        "size": 14663961,
        "uploadedAt": 0,
        "bundled": True,
        "canEdit": False,
        "canDelete": False,
    },
    {
        "id": "kt-chinh-tri-mac-lenin",
        "course": "Kinh tế chính trị Mác - Lênin",
        "subject": "Kinh tế - Kế toán",
        "ownerId": None,
        "ownerName": "Hệ thống",
        "fileName": "tài liệu ôn tập kinh tế chính trị mac lênnin.pdf",
        "fileUrl": "/file/kinh-te-chinh-tri-mac-lenin.pdf",
        "size": 675950,
        "uploadedAt": 0,
        "bundled": True,
        "canEdit": False,
        "canDelete": False,
    },
    {
        "id": "ktldcb",
        "course": "KTLDCB",
        "subject": "Khác",
        "ownerId": None,
        "ownerName": "Hệ thống",
        "fileName": "KTLDCB.docx",
        "fileUrl": "/file/KTLDCB.docx",
        "size": 87344,
        "uploadedAt": 0,
        "bundled": True,
        "canEdit": False,
        "canDelete": False,
    },
]

app = FastAPI(title="Thư viện học liệu API", version="2.0.0")

app.add_middleware(
    CORSMiddleware,
    allow_origins=[
        "http://127.0.0.1:8000",
        "http://localhost:8000",
        "http://127.0.0.1:5500",
        "http://localhost:5500",
    ],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.on_event("startup")
def on_startup() -> None:
    init_db()


def _set_auth_cookie(response: Response, token: str, remember: bool) -> None:
    cookie_kwargs = {
        "key": COOKIE_NAME,
        "value": token,
        "httponly": True,
        "samesite": "lax",
        "secure": os.environ.get("COOKIE_SECURE", "").lower() == "true",
        "path": "/",
    }
    if remember:
        cookie_kwargs["max_age"] = TOKEN_EXPIRE_DAYS * 24 * 60 * 60
    response.set_cookie(**cookie_kwargs)


def _normalize_email(email: str) -> str:
    cleaned = email.strip().lower()
    if not EMAIL_REGEX.match(cleaned):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Vui lòng nhập địa chỉ email hợp lệ.",
        )
    return cleaned


def _admin_email_set() -> set[str]:
    raw = os.environ.get("ADMIN_EMAILS", "")
    return {item.strip().lower() for item in raw.split(",") if item.strip()}


def _row_to_document(row: dict, current_user: Optional[dict]) -> DocumentPublic:
    is_owner = bool(current_user and current_user.get("id") == row["owner_id"])
    return DocumentPublic(
        id=row["id"],
        course=row["course"],
        subject=row["subject"],
        ownerId=row["owner_id"],
        ownerName=row["owner_name"] or "Người dùng",
        fileName=row["file_name"],
        fileUrl=f"/api/documents/{row['id']}/file",
        size=row["size"],
        uploadedAt=row["uploaded_at"],
        bundled=False,
        canEdit=is_owner,
        canDelete=is_owner,
    )


# ==================== AUTH ENDPOINTS ====================


@app.post("/api/auth/register", response_model=AuthResponse, status_code=status.HTTP_201_CREATED)
def register(payload: RegisterRequest, response: Response) -> AuthResponse:
    name = payload.name.strip()
    if len(name) < 2:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Họ và tên cần có ít nhất 2 ký tự.",
        )
    email = _normalize_email(payload.email)

    with get_connection() as conn:
        existing = conn.execute("SELECT id FROM users WHERE email = ?", (email,)).fetchone()
        if existing:
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail="Email này đã được đăng ký. Vui lòng đăng nhập hoặc dùng email khác.",
            )

        user_count = conn.execute("SELECT COUNT(*) AS cnt FROM users").fetchone()["cnt"]
        role = "admin" if (user_count == 0 or email in _admin_email_set()) else "user"

        user_id = str(uuid.uuid4())
        salt, password_hash = hash_password(payload.password)
        created_at = int(time.time() * 1000)
        conn.execute(
            """
            INSERT INTO users (id, name, email, salt, password_hash, role, created_at)
            VALUES (?, ?, ?, ?, ?, ?, ?)
            """,
            (user_id, name, email, salt, password_hash, role, created_at),
        )

    token = create_access_token(user_id)
    _set_auth_cookie(response, token, remember=True)
    return AuthResponse(
        user=UserPublic(id=user_id, name=name, email=email, role=role),
        token=token,
    )


@app.post("/api/auth/login", response_model=AuthResponse)
def login(payload: LoginRequest, response: Response) -> AuthResponse:
    email = _normalize_email(payload.email)

    with get_connection() as conn:
        user = conn.execute(
            "SELECT id, name, email, role, salt, password_hash FROM users WHERE email = ?",
            (email,),
        ).fetchone()

    if not user or not verify_password(payload.password, user["salt"], user["password_hash"]):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Email hoặc mật khẩu không chính xác.",
        )

    token = create_access_token(user["id"])
    _set_auth_cookie(response, token, remember=payload.remember)
    return AuthResponse(
        user=UserPublic(
            id=user["id"],
            name=user["name"],
            email=user["email"],
            role=user["role"],
        ),
        token=token,
    )


@app.post("/api/auth/logout")
def logout(response: Response) -> dict:
    response.delete_cookie(key=COOKIE_NAME, path="/")
    return {"ok": True}


@app.get("/api/auth/me")
def me(user: Optional[dict] = Depends(get_optional_user)) -> dict:
    if not user:
        return {"user": None}
    return {
        "user": {
            "id": user["id"],
            "name": user["name"],
            "email": user["email"],
            "role": user["role"],
        }
    }


@app.post("/api/auth/change-password")
def change_password(payload: ChangePasswordRequest, user: dict = Depends(require_user)) -> dict:
    if payload.currentPassword == payload.newPassword:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Mật khẩu mới phải khác mật khẩu hiện tại.",
        )

    with get_connection() as conn:
        row = conn.execute(
            "SELECT salt, password_hash FROM users WHERE id = ?",
            (user["id"],),
        ).fetchone()
        if not row or not verify_password(payload.currentPassword, row["salt"], row["password_hash"]):
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Mật khẩu hiện tại không chính xác.",
            )

        new_salt, new_hash = hash_password(payload.newPassword)
        conn.execute(
            "UPDATE users SET salt = ?, password_hash = ? WHERE id = ?",
            (new_salt, new_hash, user["id"]),
        )

    return {"ok": True, "message": "Đổi mật khẩu thành công."}


@app.post("/api/auth/forgot-password")
def forgot_password(payload: ForgotPasswordRequest) -> dict:
    email = _normalize_email(payload.email)
    now_sec = int(time.time())

    with get_connection() as conn:
        user = conn.execute(
            "SELECT id, name, email FROM users WHERE email = ?",
            (email,),
        ).fetchone()

        if not user:
            return {
                "ok": True,
                "emailSent": False,
                "message": "Nếu email tồn tại trong hệ thống, mã đặt lại mật khẩu đã được gửi.",
            }

        reset_code = generate_reset_code()
        token_hash = hash_reset_token(reset_code)
        expires_at = now_sec + RESET_TOKEN_TTL_SECONDS

        # Invalidate previous unused tokens for this user
        conn.execute(
            "UPDATE password_resets SET used = 1 WHERE user_id = ? AND used = 0",
            (user["id"],),
        )
        conn.execute(
            """
            INSERT INTO password_resets (token_hash, user_id, expires_at, used, created_at)
            VALUES (?, ?, ?, 0, ?)
            """,
            (token_hash, user["id"], expires_at, now_sec),
        )

    try:
        email_sent = send_reset_email(user["email"], user["name"], reset_code)
    except Exception as exc:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Không thể gửi email đặt lại mật khẩu: {exc}",
        )

    response_data = {
        "ok": True,
        "emailSent": email_sent,
        "message": (
            "Đã gửi mã đặt lại mật khẩu tới email của bạn (hiệu lực 15 phút)."
            if email_sent
            else "Chưa cấu hình SMTP nên mã đặt lại được hiển thị trực tiếp ở chế độ phát triển."
        ),
    }
    if not email_sent:
        response_data["devResetCode"] = reset_code
    return response_data


@app.post("/api/auth/reset-password")
def reset_password(payload: ResetPasswordRequest) -> dict:
    email = _normalize_email(payload.email)
    token_hash = hash_reset_token(payload.code)
    now_sec = int(time.time())

    with get_connection() as conn:
        user = conn.execute("SELECT id FROM users WHERE email = ?", (email,)).fetchone()
        if not user:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Mã đặt lại không hợp lệ hoặc đã hết hạn.",
            )

        reset_row = conn.execute(
            """
            SELECT token_hash, expires_at, used
            FROM password_resets
            WHERE token_hash = ? AND user_id = ?
            """,
            (token_hash, user["id"]),
        ).fetchone()

        if not reset_row or reset_row["used"] or reset_row["expires_at"] < now_sec:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Mã đặt lại không hợp lệ hoặc đã hết hạn.",
            )

        new_salt, new_hash = hash_password(payload.newPassword)
        conn.execute(
            "UPDATE users SET salt = ?, password_hash = ? WHERE id = ?",
            (new_salt, new_hash, user["id"]),
        )
        conn.execute(
            "UPDATE password_resets SET used = 1 WHERE token_hash = ?",
            (token_hash,),
        )

    return {"ok": True, "message": "Đặt lại mật khẩu thành công. Bạn có thể đăng nhập bằng mật khẩu mới."}


# ==================== DOCUMENT ENDPOINTS ====================


@app.get("/api/documents", response_model=DocumentListResponse)
def list_documents(
    q: str = Query(default="", max_length=120),
    subject: str = Query(default="", max_length=80),
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=10, ge=1, le=50),
    user: Optional[dict] = Depends(get_optional_user),
) -> DocumentListResponse:
    all_items: list[DocumentPublic] = []

    if user:
        with get_connection() as conn:
            rows = conn.execute(
                """
                SELECT d.id, d.owner_id, d.course, d.subject,
                       d.file_name, d.size, d.uploaded_at, u.name AS owner_name
                FROM documents d
                LEFT JOIN users u ON u.id = d.owner_id
                WHERE d.owner_id = ?
                ORDER BY d.uploaded_at DESC
                """,
                (user["id"],),
            ).fetchall()

        for row in rows:
            all_items.append(_row_to_document(dict(row), user))

    for bundled in BUNDLED_FILES:
        all_items.append(DocumentPublic(**bundled))

    subjects_set = list(DEFAULT_SUBJECTS)
    for item in all_items:
        if item.subject and item.subject not in subjects_set:
            subjects_set.append(item.subject)

    query_lower = q.strip().lower()
    subject_filter = subject.strip()

    filtered: list[DocumentPublic] = []
    for item in all_items:
        if subject_filter and item.subject != subject_filter:
            continue
        if query_lower:
            haystack = f"{item.course} {item.fileName} {item.ownerName} {item.subject}".lower()
            if query_lower not in haystack:
                continue
        filtered.append(item)

    total = len(filtered)
    total_pages = max(1, math.ceil(total / page_size))
    safe_page = min(page, total_pages)
    start = (safe_page - 1) * page_size
    end = start + page_size

    return DocumentListResponse(
        items=filtered[start:end],
        total=total,
        page=safe_page,
        pageSize=page_size,
        totalPages=total_pages,
        filters=DocumentFilters(subjects=subjects_set),
    )


@app.post("/api/documents", response_model=DocumentPublic, status_code=status.HTTP_201_CREATED)
async def upload_document(
    course: str = Form(...),
    subject: str = Form(default="Khác"),
    file: UploadFile = File(...),
    user: dict = Depends(require_user),
) -> DocumentPublic:
    cleaned_course = course.strip()
    if not cleaned_course:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Vui lòng nhập tên học phần.",
        )
    if len(cleaned_course) > 120:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Tên học phần không được vượt quá 120 ký tự.",
        )

    cleaned_subject = subject.strip() or "Khác"

    original_name = Path(file.filename or "document.pdf").name
    if not original_name.lower().endswith(".pdf"):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Định dạng file chưa hợp lệ. Vui lòng chọn file PDF.",
        )

    content = await file.read()
    if not content:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="File PDF bị rỗng.",
        )
    if len(content) > MAX_UPLOAD_BYTES:
        raise HTTPException(
            status_code=status.HTTP_413_REQUEST_ENTITY_TOO_LARGE,
            detail="Dung lượng file vượt quá giới hạn 50 MB.",
        )
    if not content.startswith(b"%PDF-"):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Nội dung file không phải định dạng PDF hợp lệ.",
        )

    doc_id = str(uuid.uuid4())
    stored_name = f"{doc_id}.pdf"
    UPLOAD_DIR.mkdir(parents=True, exist_ok=True)
    target_path = UPLOAD_DIR / stored_name
    target_path.write_bytes(content)

    uploaded_at = int(time.time() * 1000)
    with get_connection() as conn:
        conn.execute(
            """
            INSERT INTO documents (
                id, owner_id, course, subject, is_public,
                file_name, stored_name, size, uploaded_at
            )
            VALUES (?, ?, ?, ?, 0, ?, ?, ?, ?)
            """,
            (
                doc_id,
                user["id"],
                cleaned_course,
                cleaned_subject,
                original_name,
                stored_name,
                len(content),
                uploaded_at,
            ),
        )

    return DocumentPublic(
        id=doc_id,
        course=cleaned_course,
        subject=cleaned_subject,
        ownerId=user["id"],
        ownerName=user["name"],
        fileName=original_name,
        fileUrl=f"/api/documents/{doc_id}/file",
        size=len(content),
        uploadedAt=uploaded_at,
        bundled=False,
        canEdit=True,
        canDelete=True,
    )


@app.patch("/api/documents/{doc_id}", response_model=DocumentPublic)
def update_document(
    doc_id: str,
    payload: DocumentUpdateRequest,
    user: dict = Depends(require_user),
) -> DocumentPublic:
    with get_connection() as conn:
        row = conn.execute(
            """
            SELECT d.id, d.owner_id, d.course, d.subject,
                   d.file_name, d.size, d.uploaded_at, u.name AS owner_name
            FROM documents d
            LEFT JOIN users u ON u.id = d.owner_id
            WHERE d.id = ? AND d.owner_id = ?
            """,
            (doc_id, user["id"]),
        ).fetchone()

        if not row:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Không tìm thấy tài liệu.")

        new_course = payload.course.strip() if payload.course is not None else row["course"]
        if not new_course:
            raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Tên học phần không được để trống.")
        new_subject = payload.subject.strip() if payload.subject is not None else row["subject"]

        conn.execute(
            """
            UPDATE documents
            SET course = ?, subject = ?
            WHERE id = ? AND owner_id = ?
            """,
            (new_course, new_subject, doc_id, user["id"]),
        )

        updated = dict(row)
        updated["course"] = new_course
        updated["subject"] = new_subject

    return _row_to_document(updated, user)


@app.get("/api/documents/{doc_id}/file")
def download_document(
    doc_id: str,
    user: dict = Depends(require_user),
) -> FileResponse:
    with get_connection() as conn:
        row = conn.execute(
            """
            SELECT file_name, stored_name
            FROM documents
            WHERE id = ? AND owner_id = ?
            """,
            (doc_id, user["id"]),
        ).fetchone()

    if not row:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Bạn không có quyền xem tài liệu này.",
        )

    file_path = UPLOAD_DIR / row["stored_name"]
    if not file_path.exists():
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="File không còn tồn tại trên máy chủ.")

    encoded_name = quote(row["file_name"])
    return FileResponse(
        path=file_path,
        media_type="application/pdf",
        headers={"Content-Disposition": f"inline; filename*=UTF-8''{encoded_name}"},
    )


@app.delete("/api/documents/{doc_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_document(doc_id: str, user: dict = Depends(require_user)) -> Response:
    with get_connection() as conn:
        row = conn.execute(
            "SELECT stored_name FROM documents WHERE id = ? AND owner_id = ?",
            (doc_id, user["id"]),
        ).fetchone()

        if not row:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Không tìm thấy tài liệu để xóa.")

        conn.execute("DELETE FROM documents WHERE id = ? AND owner_id = ?", (doc_id, user["id"]))

    file_path = UPLOAD_DIR / row["stored_name"]
    if file_path.exists():
        file_path.unlink(missing_ok=True)

    return Response(status_code=status.HTTP_204_NO_CONTENT)


# ==================== ADMIN ENDPOINTS ====================


@app.get("/api/admin/users", response_model=list[AdminUserItem])
def admin_list_users(_admin: dict = Depends(require_admin)) -> list[AdminUserItem]:
    with get_connection() as conn:
        rows = conn.execute(
            """
            SELECT u.id, u.name, u.email, u.role, u.created_at,
                   COUNT(d.id) AS doc_count
            FROM users u
            LEFT JOIN documents d ON d.owner_id = u.id
            GROUP BY u.id
            ORDER BY u.created_at DESC
            """
        ).fetchall()

    return [
        AdminUserItem(
            id=row["id"],
            name=row["name"],
            email=row["email"],
            role=row["role"],
            documentCount=row["doc_count"],
            createdAt=row["created_at"],
        )
        for row in rows
    ]


@app.patch("/api/admin/users/{user_id}/role", response_model=UserPublic)
def admin_update_user_role(
    user_id: str,
    payload: UpdateUserRoleRequest,
    admin: dict = Depends(require_admin),
) -> UserPublic:
    with get_connection() as conn:
        target = conn.execute(
            "SELECT id, name, email, role FROM users WHERE id = ?",
            (user_id,),
        ).fetchone()
        if not target:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Không tìm thấy người dùng.")

        if target["role"] == "admin" and payload.role == "user":
            admin_count = conn.execute(
                "SELECT COUNT(*) AS cnt FROM users WHERE role = 'admin'"
            ).fetchone()["cnt"]
            if admin_count <= 1:
                raise HTTPException(
                    status_code=status.HTTP_400_BAD_REQUEST,
                    detail="Không thể hạ quyền quản trị viên cuối cùng của hệ thống.",
                )

        conn.execute("UPDATE users SET role = ? WHERE id = ?", (payload.role, user_id))

    return UserPublic(
        id=target["id"],
        name=target["name"],
        email=target["email"],
        role=payload.role,
    )


# ==================== STATIC FRONTEND ====================

file_dir = ROOT_DIR / "file"
if file_dir.exists():
    app.mount("/file", StaticFiles(directory=str(file_dir)), name="bundled-files")


@app.get("/", include_in_schema=False)
def serve_index() -> FileResponse:
    return FileResponse(ROOT_DIR / "index.html")
