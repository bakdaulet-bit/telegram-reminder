import sqlite3
from datetime import datetime, date
from pathlib import Path

DB_PATH = Path(__file__).resolve().parent.parent / "reminders.db"


def get_connection():
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    return conn


def init_db():
    with get_connection() as conn:
        conn.execute("""
        CREATE TABLE IF NOT EXISTS users (
            user_id INTEGER PRIMARY KEY,
            username TEXT,
            full_name TEXT,
            created_at TEXT NOT NULL
        )
        """)
        conn.execute("""
        CREATE TABLE IF NOT EXISTS messages (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            user_id INTEGER,
            message_text TEXT,
            bot_answer TEXT,
            created_at TEXT NOT NULL
        )
        """)
        conn.execute("""
        CREATE TABLE IF NOT EXISTS reminders (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            user_id INTEGER NOT NULL,
            text TEXT NOT NULL,
            remind_at TEXT NOT NULL,
            status TEXT NOT NULL DEFAULT 'active',
            created_at TEXT NOT NULL,
            done_at TEXT
        )
        """)


def add_user(user):
    with get_connection() as conn:
        conn.execute(
            """
            INSERT OR IGNORE INTO users(user_id, username, full_name, created_at)
            VALUES (?, ?, ?, ?)
            """,
            (
                user.id,
                user.username,
                user.full_name,
                datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
            ),
        )


def log_message(user_id: int, message_text: str, bot_answer: str):
    with get_connection() as conn:
        conn.execute(
            """
            INSERT INTO messages(user_id, message_text, bot_answer, created_at)
            VALUES (?, ?, ?, ?)
            """,
            (user_id, message_text, bot_answer, datetime.now().strftime("%Y-%m-%d %H:%M:%S")),
        )


def add_reminder(user_id: int, text: str, remind_at: datetime):
    with get_connection() as conn:
        cur = conn.execute(
            """
            INSERT INTO reminders(user_id, text, remind_at, status, created_at)
            VALUES (?, ?, ?, 'active', ?)
            """,
            (
                user_id,
                text,
                remind_at.strftime("%Y-%m-%d %H:%M:%S"),
                datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
            ),
        )
        return cur.lastrowid


def list_active_reminders(user_id: int):
    with get_connection() as conn:
        return conn.execute(
            """
            SELECT * FROM reminders
            WHERE user_id = ? AND status = 'active'
            ORDER BY remind_at ASC
            """,
            (user_id,),
        ).fetchall()


def list_reminders_by_date(user_id: int, day: date):
    start = datetime.combine(day, datetime.min.time()).strftime("%Y-%m-%d %H:%M:%S")
    end = datetime.combine(day, datetime.max.time()).strftime("%Y-%m-%d %H:%M:%S")
    with get_connection() as conn:
        return conn.execute(
            """
            SELECT * FROM reminders
            WHERE user_id = ? AND status = 'active' AND remind_at BETWEEN ? AND ?
            ORDER BY remind_at ASC
            """,
            (user_id, start, end),
        ).fetchall()


def get_due_reminders():
    now = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    with get_connection() as conn:
        return conn.execute(
            """
            SELECT * FROM reminders
            WHERE status = 'active' AND remind_at <= ?
            ORDER BY remind_at ASC
            """,
            (now,),
        ).fetchall()


def set_status(reminder_id: int, status: str):
    with get_connection() as conn:
        conn.execute(
            "UPDATE reminders SET status = ?, done_at = ? WHERE id = ?",
            (status, datetime.now().strftime("%Y-%m-%d %H:%M:%S"), reminder_id),
        )


def delete_reminder(user_id: int, reminder_id: int):
    with get_connection() as conn:
        cur = conn.execute(
            "UPDATE reminders SET status = 'deleted', done_at = ? WHERE user_id = ? AND id = ? AND status = 'active'",
            (datetime.now().strftime("%Y-%m-%d %H:%M:%S"), user_id, reminder_id),
        )
        return cur.rowcount > 0


def mark_done(user_id: int, reminder_id: int):
    with get_connection() as conn:
        cur = conn.execute(
            "UPDATE reminders SET status = 'done', done_at = ? WHERE user_id = ? AND id = ? AND status = 'active'",
            (datetime.now().strftime("%Y-%m-%d %H:%M:%S"), user_id, reminder_id),
        )
        return cur.rowcount > 0


def clear_active(user_id: int):
    with get_connection() as conn:
        cur = conn.execute(
            "UPDATE reminders SET status = 'deleted', done_at = ? WHERE user_id = ? AND status = 'active'",
            (datetime.now().strftime("%Y-%m-%d %H:%M:%S"), user_id),
        )
        return cur.rowcount


def stats(user_id: int):
    with get_connection() as conn:
        active = conn.execute("SELECT COUNT(*) FROM reminders WHERE user_id=? AND status='active'", (user_id,)).fetchone()[0]
        done = conn.execute("SELECT COUNT(*) FROM reminders WHERE user_id=? AND status='done'", (user_id,)).fetchone()[0]
        sent = conn.execute("SELECT COUNT(*) FROM reminders WHERE user_id=? AND status='sent'", (user_id,)).fetchone()[0]
        messages = conn.execute("SELECT COUNT(*) FROM messages WHERE user_id=?", (user_id,)).fetchone()[0]
        return active, done, sent, messages
