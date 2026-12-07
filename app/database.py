import os
import sqlite3
from datetime import datetime
from typing import Optional, Dict, Any, List
from app.config import settings
from app.utils.logger import logger

DB_FILE = settings.DATABASE_URL.replace("sqlite:///", "")

def get_db_connection() -> sqlite3.Connection:
    os.makedirs(os.path.dirname(os.path.abspath(DB_FILE)), exist_ok=True)
    conn = sqlite3.connect(DB_FILE)
    conn.row_factory = sqlite3.Row
    return conn

def init_db():
    conn = get_db_connection()
    cursor = conn.cursor()

    cursor.execute("""
    CREATE TABLE IF NOT EXISTS processed_reels (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        reel_id TEXT UNIQUE NOT NULL,
        reel_url TEXT NOT NULL,
        telegram_user_id INTEGER,
        original_language TEXT,
        original_transcript TEXT,
        english_transcript TEXT,
        blog_title TEXT,
        full_content TEXT,
        full_blog_content TEXT,
        seo_title TEXT,
        meta_description TEXT,
        keywords TEXT,
        category TEXT,
        url_slug TEXT,
        word_count INTEGER,
        status TEXT DEFAULT 'completed',
        error_message TEXT,
        created_at TEXT NOT NULL,
        updated_at TEXT NOT NULL
    );
    """)

    cursor.execute("""
    CREATE TABLE IF NOT EXISTS user_settings (
        user_id INTEGER PRIMARY KEY,
        preferred_word_count INTEGER DEFAULT 1000,
        preferred_llm TEXT DEFAULT 'nvidia',
        updated_at TEXT NOT NULL
    );
    """)

    conn.commit()

    # Automatic column migration for existing databases
    cursor.execute("PRAGMA table_info(processed_reels)")
    existing_columns = {row[1] for row in cursor.fetchall()}

    columns_to_add = [
        ("full_blog_content", "TEXT"),
        ("url_slug", "TEXT"),
        ("full_content", "TEXT")
    ]
    for col_name, col_type in columns_to_add:
        if col_name not in existing_columns:
            try:
                cursor.execute(f"ALTER TABLE processed_reels ADD COLUMN {col_name} {col_type}")
                conn.commit()
                logger.info(f"Added missing column '{col_name}' to processed_reels.")
            except Exception as e:
                logger.warning(f"Could not add column {col_name}: {e}")

    conn.close()
    logger.info("Database initialized successfully.")

def _get_table_columns() -> set:
    try:
        conn = get_db_connection()
        cursor = conn.cursor()
        cursor.execute("PRAGMA table_info(processed_reels)")
        cols = {row[1] for row in cursor.fetchall()}
        conn.close()
        return cols
    except Exception:
        return set()

def get_reel_by_id(reel_id: str) -> Optional[Dict[str, Any]]:
    conn = get_db_connection()
    cursor = conn.cursor()
    cursor.execute("SELECT * FROM processed_reels WHERE reel_id = ?", (reel_id,))
    row = cursor.fetchone()
    conn.close()
    if not row:
        return None
    d = dict(row)
    if not d.get("full_blog_content") and d.get("full_content"):
        d["full_blog_content"] = d["full_content"]
    elif not d.get("full_content") and d.get("full_blog_content"):
        d["full_content"] = d["full_blog_content"]
    return d

def create_or_update_reel(*args, **kwargs) -> int:
    """Flexible creation or update handling positional and keyword arguments safely."""
    reel_id = args[0] if len(args) > 0 else kwargs.pop("reel_id", "")
    reel_url = args[1] if len(args) > 1 else kwargs.pop("reel_url", "")
    telegram_user_id = args[2] if len(args) > 2 else kwargs.pop("telegram_user_id", None)
    status = args[3] if len(args) > 3 else kwargs.pop("status", "completed")

    # Clean up duplicated keys
    kwargs.pop("reel_id", None)
    kwargs.pop("reel_url", None)
    kwargs.pop("telegram_user_id", None)
    kwargs.pop("status", None)

    # Sync full_content and full_blog_content
    if "full_blog_content" in kwargs and "full_content" not in kwargs:
        kwargs["full_content"] = kwargs["full_blog_content"]
    elif "full_content" in kwargs and "full_blog_content" not in kwargs:
        kwargs["full_blog_content"] = kwargs["full_content"]

    # Filter kwargs to only include columns that actually exist in the table
    valid_cols = _get_table_columns()
    if valid_cols:
        clean_kwargs = {k: v for k, v in kwargs.items() if k in valid_cols}
    else:
        clean_kwargs = kwargs

    conn = get_db_connection()
    cursor = conn.cursor()
    now = datetime.utcnow().isoformat()

    existing = get_reel_by_id(reel_id)
    if existing:
        updates = ["status = ?", "updated_at = ?"]
        values = [status, now]
        for key, val in clean_kwargs.items():
            updates.append(f"{key} = ?")
            values.append(val)
        values.append(reel_id)
        query = f"UPDATE processed_reels SET {', '.join(updates)} WHERE reel_id = ?"
        cursor.execute(query, values)
        record_id = existing["id"]
    else:
        columns = ["reel_id", "reel_url", "telegram_user_id", "status", "created_at", "updated_at"]
        placeholders = ["?", "?", "?", "?", "?", "?"]
        values = [reel_id, reel_url, telegram_user_id, status, now, now]
        for key, val in clean_kwargs.items():
            columns.append(key)
            placeholders.append("?")
            values.append(val)
        query = f"INSERT INTO processed_reels ({', '.join(columns)}) VALUES ({', '.join(placeholders)})"
        cursor.execute(query, values)
        record_id = cursor.lastrowid

    conn.commit()
    conn.close()
    return record_id

def get_user_preferences(user_id: int) -> Dict[str, Any]:
    conn = get_db_connection()
    cursor = conn.cursor()
    cursor.execute("SELECT * FROM user_settings WHERE user_id = ?", (user_id,))
    row = cursor.fetchone()
    conn.close()
    if row:
        return dict(row)
    return {
        "user_id": user_id,
        "preferred_word_count": settings.DEFAULT_BLOG_LENGTH,
        "preferred_llm": settings.LLM_PROVIDER
    }

def update_user_preferences(user_id: int, preferred_word_count: Optional[int] = None, preferred_llm: Optional[str] = None):
    current = get_user_preferences(user_id)
    word_count = preferred_word_count if preferred_word_count is not None else current["preferred_word_count"]
    llm = preferred_llm if preferred_llm is not None else current["preferred_llm"]
    now = datetime.utcnow().isoformat()

    conn = get_db_connection()
    cursor = conn.cursor()
    cursor.execute("""
    INSERT INTO user_settings (user_id, preferred_word_count, preferred_llm, updated_at)
    VALUES (?, ?, ?, ?)
    ON CONFLICT(user_id) DO UPDATE SET
        preferred_word_count = excluded.preferred_word_count,
        preferred_llm = excluded.preferred_llm,
        updated_at = excluded.updated_at
    """, (user_id, word_count, llm, now))
    conn.commit()
    conn.close()

def get_recent_blogs(limit: int = 5) -> List[Dict[str, Any]]:
    conn = get_db_connection()
    cursor = conn.cursor()
    cursor.execute("""
    SELECT reel_id, reel_url, blog_title, status, created_at, word_count
    FROM processed_reels
    ORDER BY id DESC
    LIMIT ?
    """, (limit,))
    rows = cursor.fetchall()
    conn.close()
    return [dict(r) for r in rows]
