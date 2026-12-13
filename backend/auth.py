import hashlib
import hmac
import os
import secrets
import smtplib
from datetime import datetime, timedelta, timezone
from email.message import EmailMessage
from typing import Optional

import jwt
from fastapi import Cookie, Header, HTTPException, status

from .database import get_connection

SECRET_KEY = os.environ.get("JWT_SECRET_KEY", "dev-secret-change-in-production-web-nki-2511")
JWT_ALGORITHM = "HS256"
TOKEN_EXPIRE_DAYS = 7
COOKIE_NAME = "access_token"
PBKDF2_ITERATIONS = 310_000
RESET_TOKEN_TTL_SECONDS = 15 * 60  # 15 minutes


def hash_password(password: str, salt: Optional[str] = None) -> tuple[str, str]:
    actual_salt = salt or secrets.token_hex(16)
    derived = hashlib.pbkdf2_hmac(
        "sha256",
        password.encode("utf-8"),
        actual_salt.encode("utf-8"),
        PBKDF2_ITERATIONS,
    )
    return actual_salt, derived.hex()


def verify_password(password: str, salt: str, expected_hash: str) -> bool:
    _, computed = hash_password(password, salt)
    return hmac.compare_digest(computed, expected_hash)


def hash_reset_token(token: str) -> str:
    return hashlib.sha256(token.strip().encode("utf-8")).hexdigest()


def generate_reset_code() -> str:
    return secrets.token_hex(4).upper()  # 8-character hex code


def send_reset_email(recipient_email: str, recipient_name: str, reset_code: str) -> bool:
    """Send reset code via SMTP if configured; returns True if emailed, False if dev fallback."""
    smtp_host = os.environ.get("SMTP_HOST", "").strip()
    if not smtp_host:
        print(f"[DEV PASSWORD RESET] Email: {recipient_email} | Ma dat lai: {reset_code}")
        return False

    smtp_port = int(os.environ.get("SMTP_PORT", "587"))
    smtp_user = os.environ.get("SMTP_USER", "").strip()
    smtp_pass = os.environ.get("SMTP_PASS", "").strip()
    smtp_from = os.environ.get("SMTP_FROM", smtp_user or "no-reply@thuvienhoclieu.local")

    msg = EmailMessage()
    msg["Subject"] = "Mã đặt lại mật khẩu - Thư viện học liệu"
    msg["From"] = smtp_from
    msg["To"] = recipient_email
    msg.set_content(
        f"Xin chào {recipient_name},\n\n"
        f"Mã đặt lại mật khẩu của bạn là: {reset_code}\n"
        f"Mã có hiệu lực trong 15 phút.\n\n"
        f"Nếu bạn không yêu cầu đặt lại mật khẩu, hãy bỏ qua email này.\n"
    )

    with smtplib.SMTP(smtp_host, smtp_port, timeout=15) as server:
        server.starttls()
        if smtp_user and smtp_pass:
            server.login(smtp_user, smtp_pass)
        server.send_message(msg)
    return True


def create_access_token(user_id: str) -> str:
    now = datetime.now(timezone.utc)
    payload = {
        "sub": user_id,
        "iat": int(now.timestamp()),
        "exp": int((now + timedelta(days=TOKEN_EXPIRE_DAYS)).timestamp()),
    }
    return jwt.encode(payload, SECRET_KEY, algorithm=JWT_ALGORITHM)


def decode_access_token(token: str) -> Optional[str]:
    try:
        payload = jwt.decode(token, SECRET_KEY, algorithms=[JWT_ALGORITHM])
        user_id = payload.get("sub")
        return str(user_id) if user_id else None
    except jwt.PyJWTError:
        return None


def _extract_token(
    authorization: Optional[str],
    cookie_token: Optional[str],
) -> Optional[str]:
    if authorization and authorization.lower().startswith("bearer "):
        return authorization[7:].strip()
    return cookie_token


def get_optional_user(
    authorization: Optional[str] = Header(default=None),
    access_token: Optional[str] = Cookie(default=None, alias=COOKIE_NAME),
) -> Optional[dict]:
    token = _extract_token(authorization, access_token)
    if not token:
        return None
    user_id = decode_access_token(token)
    if not user_id:
        return None

    with get_connection() as conn:
        row = conn.execute(
            "SELECT id, name, email, role, created_at FROM users WHERE id = ?",
            (user_id,),
        ).fetchone()
    return dict(row) if row else None


def require_user(
    authorization: Optional[str] = Header(default=None),
    access_token: Optional[str] = Cookie(default=None, alias=COOKIE_NAME),
) -> dict:
    user = get_optional_user(authorization=authorization, access_token=access_token)
    if not user:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Vui lòng đăng nhập để tiếp tục.",
        )
    return user


def require_admin(
    authorization: Optional[str] = Header(default=None),
    access_token: Optional[str] = Cookie(default=None, alias=COOKIE_NAME),
) -> dict:
    user = require_user(authorization=authorization, access_token=access_token)
    if user.get("role") != "admin":
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Chức năng này chỉ dành cho quản trị viên (Admin).",
        )
    return user
