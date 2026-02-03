import sqlite3
from pathlib import Path
from typing import Any, Dict, List, Optional

DB_PATH = Path("data") / "audit.db"


def _connect():
    conn = sqlite3.connect(DB_PATH, timeout=30, check_same_thread=False)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA journal_mode=WAL;")
    conn.execute("PRAGMA synchronous=NORMAL;")
    conn.execute("PRAGMA busy_timeout=5000;")
    return conn


def init_db():
    DB_PATH.parent.mkdir(parents=True, exist_ok=True)
    conn = _connect()
    cur = conn.cursor()
    cur.execute("""
    CREATE TABLE IF NOT EXISTS review_log (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        created_at TEXT NOT NULL,
        image_sha256 TEXT NOT NULL,
        decision TEXT NOT NULL,          -- OK / NO
        review INTEGER NOT NULL,         -- 0/1
        ocr_conf REAL NOT NULL,
        hits TEXT,                       -- JSON string
        ocr_text TEXT                    -- truncated
    )
    """)
    cur.execute("CREATE INDEX IF NOT EXISTS idx_review_sha ON review_log(image_sha256)")
    
    # 用户表
    cur.execute("""
    CREATE TABLE IF NOT EXISTS users (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        handle TEXT UNIQUE NOT NULL,
        email TEXT UNIQUE NOT NULL,
        password_hash TEXT NOT NULL,
        created_at TEXT NOT NULL
    )
    """)
    
    # 用户敏感词表
    cur.execute("""
    CREATE TABLE IF NOT EXISTS user_sensitive_words (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        user_id INTEGER NOT NULL,
        word TEXT NOT NULL,
        level TEXT NOT NULL,  -- red / gray
        created_at TEXT NOT NULL,
        FOREIGN KEY (user_id) REFERENCES users(id) ON DELETE CASCADE
    )
    """)
    cur.execute("CREATE INDEX IF NOT EXISTS idx_user_words ON user_sensitive_words(user_id)")
    
    conn.commit()
    conn.close()


def insert_log(row: Dict[str, Any]):
    conn = _connect()
    cur = conn.cursor()
    cur.execute(
        """
    INSERT INTO review_log (created_at, image_sha256, decision, review, ocr_conf, hits, ocr_text)
    VALUES (?, ?, ?, ?, ?, ?, ?)
    """,
        (
            row["created_at"],
            row["image_sha256"],
            row["decision"],
            row["review"],
            row["ocr_conf"],
            row.get("hits"),
            row.get("ocr_text"),
        ),
    )
    conn.commit()
    conn.close()


def get_user_by_handle(handle: str) -> Optional[Dict[str, Any]]:
    conn = _connect()
    cur = conn.cursor()
    cur.execute("SELECT id, handle, email, password_hash FROM users WHERE handle = ?", (handle,))
    row = cur.fetchone()
    conn.close()
    if row:
        return {
            "id": row[0],
            "handle": row[1],
            "email": row[2],
            "password_hash": row[3]
        }
    return None


def get_user_by_email(email: str) -> Optional[Dict[str, Any]]:
    conn = _connect()
    cur = conn.cursor()
    cur.execute("SELECT id, handle, email, password_hash FROM users WHERE email = ?", (email,))
    row = cur.fetchone()
    conn.close()
    if row:
        return {
            "id": row[0],
            "handle": row[1],
            "email": row[2],
            "password_hash": row[3]
        }
    return None


def create_user(handle: str, email: str, password_hash: str, created_at: str) -> int:
    conn = _connect()
    cur = conn.cursor()
    cur.execute(
        "INSERT INTO users (handle, email, password_hash, created_at) VALUES (?, ?, ?, ?)",
        (handle, email, password_hash, created_at)
    )
    user_id = cur.lastrowid
    conn.commit()
    conn.close()
    return user_id


def get_user_sensitive_words(user_id: int) -> List[Dict[str, Any]]:
    conn = _connect()
    cur = conn.cursor()
    cur.execute(
        "SELECT id, word, level, created_at FROM user_sensitive_words WHERE user_id = ? ORDER BY created_at DESC",
        (user_id,)
    )
    rows = cur.fetchall()
    conn.close()
    return [
        {
            "id": row[0],
            "word": row[1],
            "level": row[2],
            "created_at": row[3]
        }
        for row in rows
    ]


def add_user_sensitive_word(user_id: int, word: str, level: str, created_at: str) -> int:
    conn = _connect()
    cur = conn.cursor()
    cur.execute(
        "INSERT INTO user_sensitive_words (user_id, word, level, created_at) VALUES (?, ?, ?, ?)",
        (user_id, word, level, created_at)
    )
    word_id = cur.lastrowid
    conn.commit()
    conn.close()
    return word_id


def delete_user_sensitive_word(word_id: int, user_id: int) -> bool:
    conn = _connect()
    cur = conn.cursor()
    cur.execute(
        "DELETE FROM user_sensitive_words WHERE id = ? AND user_id = ?",
        (word_id, user_id)
    )
    affected = cur.rowcount
    conn.commit()
    conn.close()
    return affected > 0
