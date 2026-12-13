import os
import sqlite3
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent
DB_PATH = Path(os.environ.get("APP_DB_PATH", str(BASE_DIR / "app.db")))
UPLOAD_DIR = Path(os.environ.get("APP_UPLOAD_DIR", str(BASE_DIR / "uploads")))


def get_connection() -> sqlite3.Connection:
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON;")
    return conn


def _ensure_column(conn: sqlite3.Connection, table: str, column: str, definition: str) -> None:
    existing = {row["name"] for row in conn.execute(f"PRAGMA table_info({table})").fetchall()}
    if column not in existing:
        conn.execute(f"ALTER TABLE {table} ADD COLUMN {column} {definition}")


def init_db() -> None:
    UPLOAD_DIR.mkdir(parents=True, exist_ok=True)
    with get_connection() as conn:
        conn.executescript(
            """
            CREATE TABLE IF NOT EXISTS users (
                id TEXT PRIMARY KEY,
                name TEXT NOT NULL,
                email TEXT NOT NULL UNIQUE,
                salt TEXT NOT NULL,
                password_hash TEXT NOT NULL,
                role TEXT NOT NULL DEFAULT 'user',
                created_at INTEGER NOT NULL
            );

            CREATE TABLE IF NOT EXISTS documents (
                id TEXT PRIMARY KEY,
                owner_id TEXT NOT NULL,
                course TEXT NOT NULL,
                subject TEXT NOT NULL DEFAULT 'Chung',
                semester TEXT NOT NULL DEFAULT 'HK1 2025-2026',
                is_public INTEGER NOT NULL DEFAULT 1,
                file_name TEXT NOT NULL,
                stored_name TEXT NOT NULL,
                size INTEGER NOT NULL,
                uploaded_at INTEGER NOT NULL,
                FOREIGN KEY (owner_id) REFERENCES users (id) ON DELETE CASCADE
            );

            CREATE TABLE IF NOT EXISTS password_resets (
                token_hash TEXT PRIMARY KEY,
                user_id TEXT NOT NULL,
                expires_at INTEGER NOT NULL,
                used INTEGER NOT NULL DEFAULT 0,
                created_at INTEGER NOT NULL,
                FOREIGN KEY (user_id) REFERENCES users (id) ON DELETE CASCADE
            );

            CREATE INDEX IF NOT EXISTS idx_documents_owner_uploaded
                ON documents (owner_id, uploaded_at DESC);

            CREATE INDEX IF NOT EXISTS idx_documents_public_uploaded
                ON documents (is_public, uploaded_at DESC);
            """
        )

        # Safe migrations for databases created with v1 schema
        _ensure_column(conn, "users", "role", "TEXT NOT NULL DEFAULT 'user'")
        _ensure_column(conn, "documents", "subject", "TEXT NOT NULL DEFAULT 'Chung'")
        _ensure_column(conn, "documents", "semester", "TEXT NOT NULL DEFAULT 'HK1 2025-2026'")
        _ensure_column(conn, "documents", "is_public", "INTEGER NOT NULL DEFAULT 1")
