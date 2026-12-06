"""SQLite database: schema, connection helpers and first-run seeding.

Every table that holds department data has a `dept` column. The API layer filters on it, so a HOD
can only ever read or write the rows of his or her own department.
"""
import contextlib
import datetime
import json
import os
import sqlite3
import threading

from . import auth, curriculum

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DATA_DIR = os.path.join(ROOT, "data")
DB_PATH = os.environ.get("ATTENDANCE_DB", os.path.join(DATA_DIR, "attendance.db"))

# SQLite allows one writer at a time; this lock makes simultaneous HOD requests queue up politely.
WRITE_LOCK = threading.RLock()

SCHEMA = """
CREATE TABLE IF NOT EXISTS meta (key TEXT PRIMARY KEY, value TEXT);

CREATE TABLE IF NOT EXISTS departments (
    code TEXT PRIMARY KEY,
    name TEXT NOT NULL,
    term TEXT NOT NULL DEFAULT 'odd' CHECK (term IN ('odd', 'even'))   -- which semesters are running now
);

CREATE TABLE IF NOT EXISTS users (
    id           INTEGER PRIMARY KEY AUTOINCREMENT,
    username     TEXT NOT NULL UNIQUE COLLATE NOCASE,
    display_name TEXT NOT NULL,
    role         TEXT NOT NULL CHECK (role IN ('admin', 'hod', 'lecturer')),
    dept         TEXT REFERENCES departments(code),
    lecturer_id  TEXT,
    pw_salt      BLOB NOT NULL,
    pw_hash      BLOB NOT NULL,
    created_at   TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS sessions (
    token_hash TEXT PRIMARY KEY,
    user_id    INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    expires_at REAL NOT NULL
);

CREATE TABLE IF NOT EXISTS students (
    id   TEXT PRIMARY KEY,
    dept TEXT NOT NULL REFERENCES departments(code),
    data TEXT NOT NULL
);
CREATE INDEX IF NOT EXISTS idx_students_dept ON students(dept);

CREATE TABLE IF NOT EXISTS lecturers (
    id   TEXT PRIMARY KEY,
    dept TEXT NOT NULL REFERENCES departments(code),
    data TEXT NOT NULL
);
CREATE INDEX IF NOT EXISTS idx_lecturers_dept ON lecturers(dept);

CREATE TABLE IF NOT EXISTS hods (
    dept TEXT PRIMARY KEY REFERENCES departments(code),
    data TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS attendance (
    key        TEXT PRIMARY KEY,               -- date|slot|student id
    dept       TEXT NOT NULL REFERENCES departments(code),
    date       TEXT NOT NULL,
    student_id TEXT NOT NULL,
    data       TEXT NOT NULL
);
CREATE INDEX IF NOT EXISTS idx_attendance_dept_date ON attendance(dept, date);
CREATE INDEX IF NOT EXISTS idx_attendance_student ON attendance(student_id);

CREATE TABLE IF NOT EXISTS subjects (
    id       INTEGER PRIMARY KEY AUTOINCREMENT,
    dept     TEXT NOT NULL REFERENCES departments(code),
    semester INTEGER NOT NULL CHECK (semester BETWEEN 1 AND 8),
    kind     TEXT NOT NULL CHECK (kind IN ('Theory', 'Lab')),
    name     TEXT NOT NULL,
    stream   TEXT,                              -- e.g. AI / DS for CSE labs; NULL = whole department
    source   TEXT NOT NULL DEFAULT 'custom',    -- 'default' (seeded) or 'custom' (added by a HOD)
    UNIQUE (dept, semester, kind, name)
);

CREATE TABLE IF NOT EXISTS notices (
    id         TEXT PRIMARY KEY,
    dept       TEXT NOT NULL REFERENCES departments(code),
    created_at TEXT NOT NULL,
    data       TEXT NOT NULL
);
CREATE INDEX IF NOT EXISTS idx_notices_dept ON notices(dept);
"""


def connect():
    os.makedirs(os.path.dirname(DB_PATH), exist_ok=True)
    conn = sqlite3.connect(DB_PATH, timeout=20, isolation_level=None)   # autocommit; we open transactions ourselves
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON")
    conn.execute("PRAGMA busy_timeout = 20000")
    return conn


@contextlib.contextmanager
def transaction(conn):
    """BEGIN IMMEDIATE ... COMMIT (or ROLLBACK when anything raises)."""
    with WRITE_LOCK:
        conn.execute("BEGIN IMMEDIATE")
        try:
            yield conn
        except BaseException:
            conn.execute("ROLLBACK")
            raise
        else:
            conn.execute("COMMIT")


def seed_subjects(conn, dept):
    for sem, kind, name, stream in curriculum.default_subjects(dept):
        conn.execute(
            "INSERT OR IGNORE INTO subjects (dept, semester, kind, name, stream, source) VALUES (?, ?, ?, ?, ?, 'default')",
            (dept, sem, kind, name, stream),
        )


def sync_admin_from_env(conn):
    """Sync admin password with ADMIN_PASSWORD environment variable if set."""
    admin_pass = os.environ.get("ADMIN_PASSWORD", "").strip()
    if not admin_pass:
        return
    salt, pw_hash = auth.hash_password(admin_pass)
    row = conn.execute("SELECT id FROM users WHERE role = 'admin' LIMIT 1").fetchone()
    if row:
        conn.execute(
            "UPDATE users SET pw_salt = ?, pw_hash = ? WHERE id = ?",
            (salt, pw_hash, row["id"]),
        )
    else:
        now = datetime.datetime.now(datetime.timezone.utc).isoformat()
        conn.execute(
            """INSERT INTO users (username, display_name, role, dept, lecturer_id, pw_salt, pw_hash, created_at)
               VALUES ('admin', 'Administrator', 'admin', NULL, NULL, ?, ?, ?)""",
            (salt, pw_hash, now),
        )


def init_db():
    conn = connect()
    try:
        conn.execute("PRAGMA journal_mode = WAL")          # readers never block the writer
        conn.execute("PRAGMA synchronous = NORMAL")
        conn.executescript(SCHEMA)
        with transaction(conn):
            if not conn.execute("SELECT 1 FROM meta WHERE key = 'seeded_v1'").fetchone():
                for code, name in curriculum.DEFAULT_DEPARTMENTS:
                    conn.execute("INSERT OR IGNORE INTO departments (code, name) VALUES (?, ?)", (code, name))
                    seed_subjects(conn, code)
                conn.execute("INSERT INTO meta (key, value) VALUES ('seeded_v1', '1')")
            sync_admin_from_env(conn)
    finally:
        conn.close()


def loads(text):
    return json.loads(text)


def dumps(obj):
    return json.dumps(obj, ensure_ascii=False, separators=(",", ":"))