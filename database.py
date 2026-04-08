"""
database.py – VisionBot Complete System Database
Tables:
  - admins        : Admin login accounts
  - persons       : Enrolled people (NFC card UID + face image path)
  - entry_logs    : Every access attempt (success or denied)
"""

import sqlite3
from pathlib import Path
import bcrypt
from datetime import datetime
from typing import Optional

DB_PATH = Path(__file__).parent / "visionbot.db"


def get_conn():
    conn = sqlite3.connect(str(DB_PATH))
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA journal_mode=WAL")
    return conn


def init_db():
    with get_conn() as conn:
        conn.executescript("""
            CREATE TABLE IF NOT EXISTS admins (
                id            INTEGER PRIMARY KEY AUTOINCREMENT,
                username      TEXT    UNIQUE NOT NULL,
                email         TEXT    UNIQUE NOT NULL,
                password_hash TEXT    NOT NULL,
                created_at    TEXT    DEFAULT (datetime('now', 'localtime'))
            );

            CREATE TABLE IF NOT EXISTS persons (
                id            INTEGER PRIMARY KEY AUTOINCREMENT,
                name          TEXT    NOT NULL,
                rfid_uid      TEXT    UNIQUE NOT NULL,
                face_image    TEXT    NOT NULL,
                enrolled_at   TEXT    DEFAULT (datetime('now', 'localtime'))
            );

            CREATE TABLE IF NOT EXISTS entry_logs (
                id            INTEGER PRIMARY KEY AUTOINCREMENT,
                person_id     INTEGER,
                rfid_uid      TEXT    NOT NULL,
                name          TEXT,
                face_matched  INTEGER DEFAULT 0,
                confidence    REAL    DEFAULT 0.0,
                status        TEXT    NOT NULL,
                timestamp     TEXT    DEFAULT (datetime('now', 'localtime')),
                FOREIGN KEY (person_id) REFERENCES persons(id)
            );
        """)


# ─── Admin Auth ────────────────────────────────────────────────────────────────

def create_admin(username: str, email: str, password: str):
    try:
        hashed = bcrypt.hashpw(password.encode('utf-8'), bcrypt.gensalt()).decode('utf-8')
        with get_conn() as conn:
            conn.execute(
                "INSERT INTO admins (username, email, password_hash) VALUES (?, ?, ?)",
                (username, email, hashed)
            )
        return True, "Admin created successfully."
    except sqlite3.IntegrityError as e:
        msg = "Username already exists." if "username" in str(e) else "Email already exists."
        return False, msg


def authenticate_admin(username_or_email: str, password: str):
    with get_conn() as conn:
        row = conn.execute(
            "SELECT * FROM admins WHERE username=? OR email=?",
            (username_or_email, username_or_email)
        ).fetchone()
    if row and bcrypt.checkpw(password.encode('utf-8'), row["password_hash"].encode('utf-8')):
        return dict(row)
    return None


# ─── Person / Enrollment Management ───────────────────────────────────────────

def enroll_person(name: str, rfid_uid: str, face_image_path: str):
    """Register a new person with their NFC UID and face image."""
    uid = rfid_uid.strip().upper()
    try:
        with get_conn() as conn:
            conn.execute(
                "INSERT INTO persons (name, rfid_uid, face_image) VALUES (?, ?, ?)",
                (name.strip(), uid, face_image_path)
            )
        return True, f"'{name}' enrolled successfully."
    except sqlite3.IntegrityError:
        return False, f"RFID UID '{uid}' is already registered to someone."


def get_person_by_rfid(rfid_uid: str):
    """Look up who owns a particular NFC card."""
    uid = rfid_uid.strip().upper()
    with get_conn() as conn:
        row = conn.execute(
            "SELECT * FROM persons WHERE rfid_uid=?", (uid,)
        ).fetchone()
    return dict(row) if row else None


def get_all_persons():
    with get_conn() as conn:
        rows = conn.execute(
            "SELECT * FROM persons ORDER BY enrolled_at DESC"
        ).fetchall()
    return [dict(r) for r in rows]


def delete_person(person_id: int):
    with get_conn() as conn:
        conn.execute("DELETE FROM persons WHERE id=?", (person_id,))
    return True


def update_person_rfid(person_id: int, new_rfid: str):
    uid = new_rfid.strip().upper()
    try:
        with get_conn() as conn:
            conn.execute(
                "UPDATE persons SET rfid_uid=? WHERE id=?", (uid, person_id)
            )
        return True, "RFID updated."
    except sqlite3.IntegrityError:
        return False, "That RFID UID is already assigned to another person."


# ─── Entry Logging ─────────────────────────────────────────────────────────────

def log_entry(rfid_uid: str, name: Optional[str], person_id: Optional[int],
              face_matched: bool, confidence: float, status: str):
    with get_conn() as conn:
        conn.execute(
            """INSERT INTO entry_logs
               (rfid_uid, name, person_id, face_matched, confidence, status)
               VALUES (?, ?, ?, ?, ?, ?)""",
            (rfid_uid.upper(), name, person_id,
             1 if face_matched else 0, round(confidence, 4), status)
        )


def get_entry_logs(limit: int = 100):
    with get_conn() as conn:
        rows = conn.execute(
            "SELECT * FROM entry_logs ORDER BY timestamp DESC LIMIT ?", (limit,)
        ).fetchall()
    return [dict(r) for r in rows]


# Initialise on import
init_db()
