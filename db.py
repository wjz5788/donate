import sqlite3
from pathlib import Path
from typing import Any, Dict, List, Optional

DB_PATH = Path("data") / "audit.db"


def _connect():
    conn = sqlite3.connect(DB_PATH, timeout=30, check_same_thread=False)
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
