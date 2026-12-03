"""Passwords, login sessions and brute-force protection (standard library only)."""
import hashlib
import hmac
import http.cookies
import os
import secrets
import threading
import time

PBKDF2_ROUNDS = 200_000
SESSION_SECONDS = 12 * 60 * 60
COOKIE_NAME = "sid"
MIN_PASSWORD = 6

_FAILS = {}                       # (ip, username) -> [count, first_time]
_FAIL_LOCK = threading.Lock()
MAX_FAILS, FAIL_WINDOW = 5, 300   # 5 wrong passwords per 5 minutes


def hash_password(password, salt=None):
    salt = salt or os.urandom(16)
    return salt, hashlib.pbkdf2_hmac("sha256", password.encode("utf-8"), salt, PBKDF2_ROUNDS)


def check_password(password, salt, expected):
    _, got = hash_password(password, bytes(salt))
    return hmac.compare_digest(got, bytes(expected))


def _token_hash(token):
    return hashlib.sha256(token.encode("ascii")).hexdigest()


def create_session(conn, user_id):
    token = secrets.token_urlsafe(32)
    now = time.time()
    conn.execute("DELETE FROM sessions WHERE expires_at < ?", (now,))
    conn.execute(
        "INSERT INTO sessions (token_hash, user_id, expires_at) VALUES (?, ?, ?)",
        (_token_hash(token), user_id, now + SESSION_SECONDS),
    )
    return token


def destroy_session(conn, token):
    if token:
        conn.execute("DELETE FROM sessions WHERE token_hash = ?", (_token_hash(token),))


def token_from_cookie(cookie_header):
    if not cookie_header:
        return None
    try:
        jar = http.cookies.SimpleCookie(cookie_header)
        return jar[COOKIE_NAME].value if COOKIE_NAME in jar else None
    except http.cookies.CookieError:
        return None


def user_from_token(conn, token):
    if not token:
        return None
    row = conn.execute(
        """SELECT u.* FROM sessions s JOIN users u ON u.id = s.user_id
           WHERE s.token_hash = ? AND s.expires_at > ?""",
        (_token_hash(token), time.time()),
    ).fetchone()
    return dict(row) if row else None


def cookie_header(token):
    return f"{COOKIE_NAME}={token}; Path=/; HttpOnly; SameSite=Lax; Max-Age={SESSION_SECONDS}"


def clear_cookie_header():
    return f"{COOKIE_NAME}=; Path=/; HttpOnly; SameSite=Lax; Max-Age=0"


# ---- brute force protection
def too_many_failures(ip, username):
    key = (ip, username.lower())
    with _FAIL_LOCK:
        entry = _FAILS.get(key)
        if not entry:
            return 0
        if time.time() - entry[1] > FAIL_WINDOW:
            _FAILS.pop(key, None)
            return 0
        return max(0, int(FAIL_WINDOW - (time.time() - entry[1]))) if entry[0] >= MAX_FAILS else 0


def record_failure(ip, username):
    key = (ip, username.lower())
    with _FAIL_LOCK:
        entry = _FAILS.get(key)
        if not entry or time.time() - entry[1] > FAIL_WINDOW:
            _FAILS[key] = [1, time.time()]
        else:
            entry[0] += 1


def clear_failures(ip, username):
    with _FAIL_LOCK:
        _FAILS.pop((ip, username.lower()), None)
