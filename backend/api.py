"""REST API of the Student Attendance Management System.

Access rules (enforced here, on the server, for every request):
  admin     - sees and manages every department; creates departments and HOD accounts.
  hod       - sees and manages ONLY the data of his / her own department (students, lecturers,
              subjects, attendance, notices) and creates the login accounts of its lecturers.
  lecturer  - sees the students of his / her department, records attendance, sends class-lecturer notices.
  guest     - (not logged in) can only read the public notice board.
"""
import datetime
import json
import re
import traceback
import uuid

from . import auth, db

CSRF_HEADER = ("X-Requested-With", "attendance-app")
ID_RE = re.compile(r"^[A-Za-z0-9][A-Za-z0-9._-]{0,39}$")
USERNAME_RE = re.compile(r"^[A-Za-z0-9._@-]{3,40}$")
DEPT_RE = re.compile(r"^[A-Z0-9]{2,8}$")
DATE_RE = re.compile(r"^\d{4}-\d{2}-\d{2}$")
MAX_DOC_BYTES = 120_000
PRIORITIES = {"Normal", "Important", "Urgent"}
AUDIENCE = {"Students", "Lecturers"}


class ApiError(Exception):
    def __init__(self, status, message):
        super().__init__(message)
        self.status = status
        self.message = message


# --------------------------------------------------------------------------- helpers
def text(value, limit, label, required=False):
    s = str(value if value is not None else "").strip()
    if required and not s:
        raise ApiError(400, f"{label} is required")
    return s[:limit]


def doc_size(doc):
    if len(db.dumps(doc)) > MAX_DOC_BYTES:
        raise ApiError(400, "One of the records is too large (a photo may be too big)")


def public_user(u):
    return {
        "id": u["id"], "username": u["username"], "name": u["display_name"],
        "role": u["role"], "dept": u["dept"], "lecturerId": u["lecturer_id"],
    }


def can_access(user, dept):
    return user["role"] == "admin" or user["dept"] == dept


def need_dept_access(user, dept, what="that department"):
    if not can_access(user, dept):
        raise ApiError(403, f"You can only work with your own department – {what} is not yours")


def require(user, *roles):
    if not user:
        raise ApiError(401, "Please log in")
    if user["role"] not in roles:
        raise ApiError(403, "You are not allowed to do this")


def dept_exists(conn, code):
    return conn.execute("SELECT 1 FROM departments WHERE code = ?", (code,)).fetchone() is not None


def today():
    return datetime.date.today().isoformat()


# --------------------------------------------------------------------------- session / login
def r_session(ctx, body):
    needs_setup = ctx.conn.execute("SELECT 1 FROM users WHERE role = 'admin'").fetchone() is None
    if ctx.user:
        return 200, {"authenticated": True, "user": public_user(ctx.user), "needsSetup": False}
    return 200, {"authenticated": False, "needsSetup": needs_setup}


def _new_user(conn, username, display_name, role, dept, password, lecturer_id=None):
    if not USERNAME_RE.match(username):
        raise ApiError(400, "The username must be 3–40 letters, numbers or . _ @ -")
    if len(password) < auth.MIN_PASSWORD:
        raise ApiError(400, f"The password must have at least {auth.MIN_PASSWORD} characters")
    if conn.execute("SELECT 1 FROM users WHERE username = ?", (username,)).fetchone():
        raise ApiError(409, f"The username “{username}” is already taken")
    salt, pw = auth.hash_password(password)
    cur = conn.execute(
        "INSERT INTO users (username, display_name, role, dept, lecturer_id, pw_salt, pw_hash, created_at) "
        "VALUES (?, ?, ?, ?, ?, ?, ?, ?)",
        (username, display_name, role, dept, lecturer_id, salt, pw, datetime.datetime.now(datetime.timezone.utc).isoformat(timespec="seconds")),
    )
    return cur.lastrowid


def r_setup(ctx, body):
    with db.transaction(ctx.conn):
        if ctx.conn.execute("SELECT 1 FROM users WHERE role = 'admin'").fetchone():
            raise ApiError(403, "The administrator already exists")
        name = text(body.get("name"), 60, "Name", True)
        uid = _new_user(ctx.conn, text(body.get("username"), 40, "Username", True), name, "admin", None,
                        str(body.get("password") or ""))
        token = auth.create_session(ctx.conn, uid)
    user = dict(ctx.conn.execute("SELECT * FROM users WHERE id = ?", (uid,)).fetchone())
    return 201, {"user": public_user(user)}, auth.cookie_header(token)


def r_login(ctx, body):
    username = text(body.get("username"), 40, "Username", True)
    password = str(body.get("password") or "")
    wait = auth.too_many_failures(ctx.ip, username)
    if wait:
        raise ApiError(429, f"Too many wrong passwords. Please wait {wait // 60 + 1} minute(s) and try again")
    row = ctx.conn.execute("SELECT * FROM users WHERE username = ?", (username,)).fetchone()
    if row is None:
        auth.hash_password(password)                    # same work as a real check: no timing hint
        ok = False
    else:
        ok = auth.check_password(password, row["pw_salt"], row["pw_hash"])
    if not ok:
        auth.record_failure(ctx.ip, username)
        raise ApiError(401, "Wrong username or password")
    auth.clear_failures(ctx.ip, username)
    with db.transaction(ctx.conn):
        token = auth.create_session(ctx.conn, row["id"])
    return 200, {"user": public_user(dict(row))}, auth.cookie_header(token)


def r_logout(ctx, body):
    with db.transaction(ctx.conn):
        auth.destroy_session(ctx.conn, ctx.token)
    return 200, {"ok": True}, auth.clear_cookie_header()


def r_change_password(ctx, body):
    require(ctx.user, "admin", "hod", "lecturer")
    row = ctx.conn.execute("SELECT * FROM users WHERE id = ?", (ctx.user["id"],)).fetchone()
    if not auth.check_password(str(body.get("old") or ""), row["pw_salt"], row["pw_hash"]):
        raise ApiError(403, "The current password is wrong")
    new = str(body.get("new") or "")
    if len(new) < auth.MIN_PASSWORD:
        raise ApiError(400, f"The new password must have at least {auth.MIN_PASSWORD} characters")
    salt, pw = auth.hash_password(new)
    with db.transaction(ctx.conn):
        ctx.conn.execute("UPDATE users SET pw_salt = ?, pw_hash = ? WHERE id = ?", (salt, pw, row["id"]))
        ctx.conn.execute("DELETE FROM sessions WHERE user_id = ? AND token_hash != ?",
                         (row["id"], auth._token_hash(ctx.token)))
    return 200, {"ok": True}


def _check_username_free(conn, username, my_id):
    """Raise an error when the username is not valid or belongs to another account."""
    if not USERNAME_RE.match(username):
        raise ApiError(400, "The username must be 3–40 letters, numbers or . _ @ -")
    other = conn.execute("SELECT id FROM users WHERE username = ?", (username,)).fetchone()   # NOCASE column
    if other and other["id"] != my_id:
        raise ApiError(409, f"The username “{username}” is already taken")


def r_change_account(ctx, body):
    """A logged-in user changes his or her OWN username and/or password (current password required)."""
    require(ctx.user, "admin", "hod", "lecturer")
    old = str(body.get("old") or "")
    new_username = text(body.get("username"), 40, "Username")
    new_password = str(body.get("new") or "")
    if not new_username and not new_password:
        raise ApiError(400, "Type a new username or a new password")
    wait = auth.too_many_failures(ctx.ip, ctx.user["username"])
    if wait:
        raise ApiError(429, f"Too many wrong passwords. Please wait {wait // 60 + 1} minute(s) and try again")
    if new_password and len(new_password) < auth.MIN_PASSWORD:
        raise ApiError(400, f"The new password must have at least {auth.MIN_PASSWORD} characters")
    with db.transaction(ctx.conn):
        row = ctx.conn.execute("SELECT * FROM users WHERE id = ?", (ctx.user["id"],)).fetchone()
        if not auth.check_password(old, row["pw_salt"], row["pw_hash"]):
            auth.record_failure(ctx.ip, row["username"])
            raise ApiError(403, "The current password is wrong")
        auth.clear_failures(ctx.ip, row["username"])
        changed = False
        if new_username and new_username != row["username"]:
            _check_username_free(ctx.conn, new_username, row["id"])
            ctx.conn.execute("UPDATE users SET username = ? WHERE id = ?", (new_username, row["id"]))
            changed = True
        if new_password:
            salt, pw = auth.hash_password(new_password)
            ctx.conn.execute("UPDATE users SET pw_salt = ?, pw_hash = ? WHERE id = ?", (salt, pw, row["id"]))
            ctx.conn.execute("DELETE FROM sessions WHERE user_id = ? AND token_hash != ?",
                             (row["id"], auth._token_hash(ctx.token)))     # other devices must log in again
            changed = True
        if not changed:
            raise ApiError(400, "Nothing was changed")
    fresh = dict(ctx.conn.execute("SELECT * FROM users WHERE id = ?", (ctx.user["id"],)).fetchone())
    return 200, {"user": public_user(fresh)}


# --------------------------------------------------------------------------- reading data
def _scoped(user):
    """SQL fragment + params restricting a table to the department(s) the user may see."""
    if user["role"] == "admin":
        return "", ()
    return " WHERE dept = ?", (user["dept"],)


def _accounts(ctx):
    u = ctx.user
    if u["role"] == "admin":
        rows = ctx.conn.execute("SELECT * FROM users ORDER BY role, dept, username").fetchall()
    elif u["role"] == "hod":
        rows = ctx.conn.execute("SELECT * FROM users WHERE dept = ? AND role = 'lecturer' ORDER BY username", (u["dept"],)).fetchall()
    else:
        return []
    return [{"id": r["id"], "username": r["username"], "name": r["display_name"], "role": r["role"],
             "dept": r["dept"], "lecturerId": r["lecturer_id"]} for r in rows]


def _subject_rows(ctx):
    where, params = _scoped(ctx.user)
    rows = ctx.conn.execute(f"SELECT * FROM subjects{where} ORDER BY dept, semester, kind DESC, id", params).fetchall()
    return [dict(r) for r in rows]


def r_data(ctx, body):
    require(ctx.user, "admin", "hod", "lecturer")
    where, params = _scoped(ctx.user)
    c = ctx.conn
    if ctx.user["role"] == "admin":
        depts = c.execute("SELECT code, name, term FROM departments ORDER BY rowid").fetchall()
    else:
        depts = c.execute("SELECT code, name, term FROM departments WHERE code = ?", (ctx.user["dept"],)).fetchall()
    hods = {}
    for r in c.execute(f"SELECT dept, data FROM hods{where}", params):
        hods[r["dept"]] = db.loads(r["data"])
    return 200, {
        "user": public_user(ctx.user),
        "departments": [dict(d) for d in depts],
        "students": [db.loads(r["data"]) for r in c.execute(f"SELECT data FROM students{where} ORDER BY rowid", params)],
        "lecturers": [db.loads(r["data"]) for r in c.execute(f"SELECT data FROM lecturers{where} ORDER BY rowid", params)],
        "hods": hods,
        "attendance": [db.loads(r["data"]) for r in c.execute(f"SELECT data FROM attendance{where} ORDER BY date, rowid", params)],
        "subjects": _subject_rows(ctx),
        "accounts": _accounts(ctx),
    }


# --------------------------------------------------------------------------- saving data (sync)
def _clean_student(doc, user):
    if not isinstance(doc, dict):
        raise ApiError(400, "Invalid student record")
    sid = str(doc.get("id") or "")
    if not ID_RE.match(sid):
        raise ApiError(400, f"Student ID “{sid[:20]}” may only use letters, numbers, dot, dash and underscore")
    text(doc.get("name"), 80, "Student name", True)
    dept = str(doc.get("department") or "")
    doc_size(doc)
    return sid, dept


def _sync_students(ctx, part):
    c, u = ctx.conn, ctx.user
    n = 0
    for doc in part.get("upsert") or []:
        sid, dept = _clean_student(doc, u)
        need_dept_access(u, dept, f"student {sid}")
        if not dept_exists(c, dept):
            raise ApiError(400, f"Unknown department “{dept}”")
        old = c.execute("SELECT dept FROM students WHERE id = ?", (sid,)).fetchone()
        if old and old["dept"] != dept:
            raise ApiError(409, f"Student ID {sid} is already used in another department")
        c.execute("INSERT INTO students (id, dept, data) VALUES (?, ?, ?) "
                  "ON CONFLICT(id) DO UPDATE SET data = excluded.data", (sid, dept, db.dumps(doc)))
        n += 1
    for sid in part.get("delete") or []:
        old = c.execute("SELECT dept FROM students WHERE id = ?", (str(sid),)).fetchone()
        if old:
            need_dept_access(u, old["dept"], f"student {sid}")
            c.execute("DELETE FROM attendance WHERE student_id = ?", (str(sid),))
            c.execute("DELETE FROM students WHERE id = ?", (str(sid),))
            n += 1
    return n


def _sync_lecturers(ctx, part):
    c, u = ctx.conn, ctx.user
    n = 0
    for doc in part.get("upsert") or []:
        if not isinstance(doc, dict):
            raise ApiError(400, "Invalid lecturer record")
        lid = str(doc.get("id") or "")
        if not ID_RE.match(lid):
            raise ApiError(400, "Invalid lecturer ID")
        text(doc.get("name"), 80, "Lecturer name", True)
        dept = str(doc.get("department") or "")
        need_dept_access(u, dept, f"lecturer {lid}")
        if not dept_exists(c, dept):
            raise ApiError(400, f"Unknown department “{dept}”")
        doc_size(doc)
        old = c.execute("SELECT dept FROM lecturers WHERE id = ?", (lid,)).fetchone()
        if old and old["dept"] != dept:
            raise ApiError(409, f"Lecturer ID {lid} is already used in another department")
        c.execute("INSERT INTO lecturers (id, dept, data) VALUES (?, ?, ?) "
                  "ON CONFLICT(id) DO UPDATE SET data = excluded.data", (lid, dept, db.dumps(doc)))
        n += 1
    for lid in part.get("delete") or []:
        old = c.execute("SELECT dept FROM lecturers WHERE id = ?", (str(lid),)).fetchone()
        if old:
            need_dept_access(u, old["dept"], f"lecturer {lid}")
            c.execute("DELETE FROM users WHERE lecturer_id = ?", (str(lid),))     # the login goes with the lecturer
            c.execute("DELETE FROM lecturers WHERE id = ?", (str(lid),))
            n += 1
    return n


def _sync_hods(ctx, part):
    c, u = ctx.conn, ctx.user
    n = 0
    for doc in part.get("upsert") or []:
        dept = str((doc or {}).get("dept") or "")
        need_dept_access(u, dept, "that HOD profile")
        if not dept_exists(c, dept):
            raise ApiError(400, f"Unknown department “{dept}”")
        text(doc.get("name"), 80, "HOD name", True)
        doc_size(doc)
        c.execute("INSERT INTO hods (dept, data) VALUES (?, ?) ON CONFLICT(dept) DO UPDATE SET data = excluded.data",
                  (dept, db.dumps(doc)))
        n += 1
    for dept in part.get("delete") or []:
        need_dept_access(u, str(dept), "that HOD profile")
        c.execute("DELETE FROM hods WHERE dept = ?", (str(dept),))
        n += 1
    return n


def _sync_attendance(ctx, part):
    c, u = ctx.conn, ctx.user
    n = 0
    students = {}
    for doc in part.get("upsert") or []:
        if not isinstance(doc, dict):
            raise ApiError(400, "Invalid attendance record")
        date, slot, sid = str(doc.get("date") or ""), text(doc.get("slot"), 90, "Period", True), str(doc.get("studentId") or "")
        if not DATE_RE.match(date):
            raise ApiError(400, "Invalid class date")
        if doc.get("status") not in ("Present", "Absent"):
            raise ApiError(400, "Attendance must be Present or Absent")
        text(doc.get("subject"), 120, "Subject", True)
        doc_size(doc)
        if sid not in students:
            row = c.execute("SELECT dept FROM students WHERE id = ?", (sid,)).fetchone()
            students[sid] = row["dept"] if row else None
        dept = students[sid]
        if dept is None:
            raise ApiError(400, f"Student {sid} does not exist")
        need_dept_access(u, dept, f"student {sid}")
        key = f"{date}|{slot}|{sid}"
        c.execute("INSERT INTO attendance (key, dept, date, student_id, data) VALUES (?, ?, ?, ?, ?) "
                  "ON CONFLICT(key) DO UPDATE SET data = excluded.data", (key, dept, date, sid, db.dumps(doc)))
        n += 1
    for key in part.get("delete") or []:
        old = c.execute("SELECT dept FROM attendance WHERE key = ?", (str(key),)).fetchone()
        if old:
            need_dept_access(u, old["dept"], "that attendance record")
            c.execute("DELETE FROM attendance WHERE key = ?", (str(key),))
            n += 1
    return n


def r_sync(ctx, body):
    require(ctx.user, "admin", "hod", "lecturer")
    allowed = {"attendance"} if ctx.user["role"] == "lecturer" else {"students", "lecturers", "hods", "attendance"}
    handlers = {"students": _sync_students, "lecturers": _sync_lecturers, "hods": _sync_hods, "attendance": _sync_attendance}
    for name, part in body.items():
        if name in handlers and part and (part.get("upsert") or part.get("delete")) and name not in allowed:
            raise ApiError(403, "Lecturers can only record attendance")
    counts = {}
    with db.transaction(ctx.conn):
        for name in ("students", "lecturers", "hods", "attendance"):
            part = body.get(name)
            if isinstance(part, dict):
                counts[name] = handlers[name](ctx, part)
    return 200, {"ok": True, "applied": counts}


# --------------------------------------------------------------------------- departments / term
def r_dept_add(ctx, body):
    require(ctx.user, "admin")
    code = text(body.get("code"), 8, "Short code", True).upper()
    name = text(body.get("name"), 70, "Department name", True)
    if not DEPT_RE.match(code):
        raise ApiError(400, "The short code must be 2–8 letters or numbers, like MBA or BT")
    with db.transaction(ctx.conn):
        if ctx.conn.execute("SELECT 1 FROM departments WHERE code = ? OR lower(name) = lower(?)", (code, name)).fetchone():
            raise ApiError(409, "A department with this code or name already exists")
        ctx.conn.execute("INSERT INTO departments (code, name) VALUES (?, ?)", (code, name))
        db.seed_subjects(ctx.conn, code)
    return 201, {"code": code, "name": name, "term": "odd"}


def r_dept_delete(ctx, body, code):
    require(ctx.user, "admin")
    c = ctx.conn
    with db.transaction(c):
        if not dept_exists(c, code):
            raise ApiError(404, "No such department")
        if c.execute("SELECT COUNT(*) FROM departments").fetchone()[0] <= 1:
            raise ApiError(400, "At least one department must remain")
        for table, label in (("students", "students"), ("lecturers", "lecturers")):
            n = c.execute(f"SELECT COUNT(*) FROM {table} WHERE dept = ?", (code,)).fetchone()[0]
            if n:
                raise ApiError(409, f"{code} still has {n} {label}. Remove or move them first")
        if c.execute("SELECT 1 FROM users WHERE dept = ?", (code,)).fetchone():
            raise ApiError(409, f"{code} still has login accounts. Delete them first")
        for table in ("subjects", "hods", "notices", "attendance"):
            c.execute(f"DELETE FROM {table} WHERE dept = ?", (code,))
        c.execute("DELETE FROM departments WHERE code = ?", (code,))
    return 200, {"deleted": code}


def r_dept_term(ctx, body, code):
    require(ctx.user, "admin", "hod")
    need_dept_access(ctx.user, code)
    term = body.get("term")
    if term not in ("odd", "even"):
        raise ApiError(400, "Choose the odd or the even semesters")
    with db.transaction(ctx.conn):
        ctx.conn.execute("UPDATE departments SET term = ? WHERE code = ?", (term, code))
    return 200, {"code": code, "term": term}


# --------------------------------------------------------------------------- subjects
def r_subject_add(ctx, body):
    require(ctx.user, "admin", "hod")
    dept = ctx.user["dept"] if ctx.user["role"] == "hod" else str(body.get("dept") or "")
    need_dept_access(ctx.user, dept)
    try:
        sem = int(body.get("semester"))
    except (TypeError, ValueError):
        raise ApiError(400, "Choose the semester")
    kind = body.get("kind")
    if not 1 <= sem <= 8 or kind not in ("Theory", "Lab"):
        raise ApiError(400, "Choose a semester (1–8) and Theory or Lab")
    name = re.sub(r"\s+", " ", text(body.get("name"), 80, "Subject name", True))
    if len(name) < 2:
        raise ApiError(400, "Please type the subject name")
    stream = text(body.get("stream"), 20, "Stream") or None
    with db.transaction(ctx.conn):
        if not dept_exists(ctx.conn, dept):
            raise ApiError(400, "Unknown department")
        if ctx.conn.execute("SELECT 1 FROM subjects WHERE dept=? AND semester=? AND kind=? AND lower(name)=lower(?)",
                            (dept, sem, kind, name)).fetchone():
            raise ApiError(409, "This subject is already in the list")
        cur = ctx.conn.execute(
            "INSERT INTO subjects (dept, semester, kind, name, stream, source) VALUES (?, ?, ?, ?, ?, 'custom')",
            (dept, sem, kind, name, stream))
        row = ctx.conn.execute("SELECT * FROM subjects WHERE id = ?", (cur.lastrowid,)).fetchone()
    return 201, dict(row)


def r_subject_delete(ctx, body, sid):
    require(ctx.user, "admin", "hod")
    c = ctx.conn
    with db.transaction(c):
        row = c.execute("SELECT * FROM subjects WHERE id = ?", (int(sid),)).fetchone()
        if not row:
            raise ApiError(404, "No such subject")
        need_dept_access(ctx.user, row["dept"])
        c.execute("DELETE FROM subjects WHERE id = ?", (row["id"],))
        for lec in c.execute("SELECT id, data FROM lecturers WHERE dept = ?", (row["dept"],)).fetchall():
            d = db.loads(lec["data"])
            ids = d.get("subjectIds") or []
            if row["id"] in ids:
                d["subjectIds"] = [i for i in ids if i != row["id"]]
                c.execute("UPDATE lecturers SET data = ? WHERE id = ?", (db.dumps(d), lec["id"]))
    return 200, {"deleted": row["id"]}


# --------------------------------------------------------------------------- accounts
def r_users_list(ctx, body):
    require(ctx.user, "admin", "hod", "lecturer")
    return 200, _accounts(ctx)


def r_user_add(ctx, body):
    require(ctx.user, "admin", "hod")
    role = body.get("role")
    username = text(body.get("username"), 40, "Username", True)
    name = text(body.get("name"), 60, "Name", True)
    password = str(body.get("password") or "")
    c = ctx.conn
    with db.transaction(c):
        if ctx.user["role"] == "hod":
            if role != "lecturer":
                raise ApiError(403, "A HOD can only create lecturer accounts")
            dept = ctx.user["dept"]
        else:
            if role not in ("admin", "hod", "lecturer"):
                raise ApiError(400, "Choose the account type")
            dept = None if role == "admin" else str(body.get("dept") or "")
        lecturer_id = None
        if role != "admin":
            if not dept_exists(c, dept):
                raise ApiError(400, "Choose the department of this account")
        if role == "lecturer":
            lecturer_id = str(body.get("lecturerId") or "")
            lec = c.execute("SELECT dept FROM lecturers WHERE id = ?", (lecturer_id,)).fetchone()
            if not lec or lec["dept"] != dept:
                raise ApiError(400, "Save the lecturer first, then create the login")
            if c.execute("SELECT 1 FROM users WHERE lecturer_id = ?", (lecturer_id,)).fetchone():
                raise ApiError(409, "This lecturer already has a login")
        uid = _new_user(c, username, name, role, dept, password, lecturer_id)
        row = c.execute("SELECT * FROM users WHERE id = ?", (uid,)).fetchone()
    return 201, {"id": uid, "username": row["username"], "name": row["display_name"], "role": role,
                 "dept": dept, "lecturerId": lecturer_id}


def _manageable_user(ctx, uid):
    row = ctx.conn.execute("SELECT * FROM users WHERE id = ?", (int(uid),)).fetchone()
    if not row:
        raise ApiError(404, "No such account")
    if ctx.user["role"] == "hod" and not (row["role"] == "lecturer" and row["dept"] == ctx.user["dept"]):
        raise ApiError(403, "You can only manage the lecturer accounts of your own department")
    return row


def r_user_password(ctx, body, uid):
    require(ctx.user, "admin", "hod")
    new = str(body.get("password") or "")
    if len(new) < auth.MIN_PASSWORD:
        raise ApiError(400, f"The password must have at least {auth.MIN_PASSWORD} characters")
    with db.transaction(ctx.conn):
        row = _manageable_user(ctx, uid)
        salt, pw = auth.hash_password(new)
        ctx.conn.execute("UPDATE users SET pw_salt = ?, pw_hash = ? WHERE id = ?", (salt, pw, row["id"]))
        ctx.conn.execute("DELETE FROM sessions WHERE user_id = ?", (row["id"],))
    return 200, {"ok": True}


def r_user_update(ctx, body, uid):
    """Administrator (any account) or HOD (lecturer logins of own department) changes username and/or password."""
    require(ctx.user, "admin", "hod")
    new_username = text(body.get("username"), 40, "Username")
    new_password = str(body.get("password") or "")
    if not new_username and not new_password:
        raise ApiError(400, "Type a new username or a new password")
    if new_password and len(new_password) < auth.MIN_PASSWORD:
        raise ApiError(400, f"The password must have at least {auth.MIN_PASSWORD} characters")
    with db.transaction(ctx.conn):
        row = _manageable_user(ctx, uid)
        changed = False
        if new_username and new_username != row["username"]:
            _check_username_free(ctx.conn, new_username, row["id"])
            ctx.conn.execute("UPDATE users SET username = ? WHERE id = ?", (new_username, row["id"]))
            changed = True
        if new_password:
            salt, pw = auth.hash_password(new_password)
            ctx.conn.execute("UPDATE users SET pw_salt = ?, pw_hash = ? WHERE id = ?", (salt, pw, row["id"]))
            if row["id"] == ctx.user["id"]:                      # editing myself: keep this browser logged in
                ctx.conn.execute("DELETE FROM sessions WHERE user_id = ? AND token_hash != ?",
                                 (row["id"], auth._token_hash(ctx.token)))
            else:
                ctx.conn.execute("DELETE FROM sessions WHERE user_id = ?", (row["id"],))
            changed = True
        if not changed:
            raise ApiError(400, "Nothing was changed")
    fresh = dict(ctx.conn.execute("SELECT * FROM users WHERE id = ?", (row["id"],)).fetchone())
    return 200, {"user": public_user(fresh)}


def r_user_delete(ctx, body, uid):
    require(ctx.user, "admin", "hod")
    with db.transaction(ctx.conn):
        row = _manageable_user(ctx, uid)
        if row["id"] == ctx.user["id"]:
            raise ApiError(400, "You cannot delete your own account")
        if row["role"] == "admin" and ctx.conn.execute("SELECT COUNT(*) FROM users WHERE role = 'admin'").fetchone()[0] <= 1:
            raise ApiError(400, "The last administrator cannot be deleted")
        ctx.conn.execute("DELETE FROM users WHERE id = ?", (row["id"],))
    return 200, {"deleted": row["id"]}


# --------------------------------------------------------------------------- notices
def _notice_out(row):
    n = db.loads(row["data"])
    n.update({"id": row["id"], "createdAt": row["created_at"], "dept": row["dept"]})
    return n


def r_public_notices(ctx, body):
    depts = [{"code": r["code"], "name": r["name"]} for r in ctx.conn.execute("SELECT code, name FROM departments ORDER BY rowid")]
    notices = [_notice_out(r) for r in ctx.conn.execute("SELECT * FROM notices ORDER BY created_at DESC LIMIT 500")]
    notices = [n for n in notices if not n.get("expires") or n["expires"] >= today()]
    return 200, {"departments": depts, "notices": notices}


def r_notices_list(ctx, body):
    require(ctx.user, "admin", "hod", "lecturer")
    where, params = _scoped(ctx.user)
    rows = ctx.conn.execute(f"SELECT * FROM notices{where} ORDER BY created_at DESC LIMIT 500", params).fetchall()
    return 200, [_notice_out(r) for r in rows]


def r_notice_add(ctx, body):
    require(ctx.user, "hod", "lecturer")
    u, c = ctx.user, ctx.conn
    title = text(body.get("title"), 120, "The title", True)
    msg = text(body.get("body"), 2000, "The message", True)
    if len(title) < 3 or len(msg) < 3:
        raise ApiError(400, "A title and a message are required")
    audience = [a for a in (body.get("audience") or []) if a in AUDIENCE]
    if not audience:
        raise ApiError(400, "Choose students, lecturers or both")
    sections = [text(s, 60, "Section") for s in (body.get("sections") or []) if text(s, 60, "Section")][:20] or ["ALL"]
    expires = text(body.get("expires"), 10, "Date")
    if expires and not DATE_RE.match(expires):
        raise ApiError(400, "The 'show until' date is not valid")
    priority = body.get("priority") if body.get("priority") in PRIORITIES else "Normal"
    dept, lecturer_id = u["dept"], ""
    if u["role"] == "hod":
        hod = c.execute("SELECT data FROM hods WHERE dept = ?", (dept,)).fetchone()
        author_name = (db.loads(hod["data"]).get("name") if hod else None) or u["display_name"]
        role_label = "HOD"
    else:
        lec = c.execute("SELECT data FROM lecturers WHERE id = ?", (u["lecturer_id"] or "",)).fetchone()
        info = db.loads(lec["data"]) if lec else {}
        mine = info.get("classSections") or []
        if not mine:
            raise ApiError(403, "Only a class lecturer can send notices. Ask your HOD to mark your sections")
        if audience != ["Students"]:
            raise ApiError(403, "Class lecturers can only write to students")
        sections = mine if "ALL" in sections else sections
        if any(s not in mine for s in sections):
            raise ApiError(403, "You can only write to the sections you are class lecturer of")
        author_name, role_label, lecturer_id = info.get("name") or u["display_name"], "Class Lecturer", u["lecturer_id"]
    notice = {
        "title": title, "body": msg, "audience": audience, "sections": sections,
        "semester": text(body.get("semester"), 30, "Semester") or "ALL", "priority": priority, "expires": expires,
        "author": {"role": role_label, "name": author_name, "dept": dept, "lecturerId": lecturer_id or ""},
    }
    nid = uuid.uuid4().hex[:12]
    created = datetime.datetime.now(datetime.timezone.utc).isoformat(timespec="seconds")
    with db.transaction(c):
        c.execute("INSERT INTO notices (id, dept, created_at, data) VALUES (?, ?, ?, ?)", (nid, dept, created, db.dumps(notice)))
        c.execute("DELETE FROM notices WHERE id NOT IN (SELECT id FROM notices ORDER BY created_at DESC LIMIT 1000)")
    notice.update({"id": nid, "createdAt": created, "dept": dept})
    return 201, notice


def r_notice_delete(ctx, body, nid):
    require(ctx.user, "admin", "hod", "lecturer")
    with db.transaction(ctx.conn):
        row = ctx.conn.execute("SELECT * FROM notices WHERE id = ?", (nid,)).fetchone()
        if not row:
            raise ApiError(404, "No such notice")
        n = db.loads(row["data"])
        u = ctx.user
        if u["role"] == "lecturer":
            if (n.get("author") or {}).get("lecturerId") != u["lecturer_id"]:
                raise ApiError(403, "You can only delete your own notices")
        else:
            need_dept_access(u, row["dept"])
        ctx.conn.execute("DELETE FROM notices WHERE id = ?", (nid,))
    return 200, {"deleted": nid}


# --------------------------------------------------------------------------- routing
ROUTES = [
    ("GET", r"/api/session", r_session),
    ("POST", r"/api/setup", r_setup),
    ("POST", r"/api/login", r_login),
    ("POST", r"/api/logout", r_logout),
    ("POST", r"/api/password", r_change_password),
    ("POST", r"/api/account", r_change_account),
    ("GET", r"/api/data", r_data),
    ("POST", r"/api/sync", r_sync),
    ("POST", r"/api/departments", r_dept_add),
    ("DELETE", r"/api/departments/([A-Z0-9]{2,8})", r_dept_delete),
    ("POST", r"/api/departments/([A-Z0-9]{2,8})/term", r_dept_term),
    ("POST", r"/api/subjects", r_subject_add),
    ("DELETE", r"/api/subjects/(\d{1,9})", r_subject_delete),
    ("GET", r"/api/users", r_users_list),
    ("POST", r"/api/users", r_user_add),
    ("POST", r"/api/users/(\d{1,9})/password", r_user_password),
    ("POST", r"/api/users/(\d{1,9})", r_user_update),
    ("DELETE", r"/api/users/(\d{1,9})", r_user_delete),
    ("GET", r"/api/public/notices", r_public_notices),
    ("GET", r"/api/notices", r_notices_list),
    ("POST", r"/api/notices", r_notice_add),
    ("DELETE", r"/api/notices/([A-Za-z0-9]{1,20})", r_notice_delete),
]
_COMPILED = [(m, re.compile("^" + p + "$"), fn) for m, p, fn in ROUTES]


class Ctx:
    def __init__(self, conn, user, token, ip):
        self.conn, self.user, self.token, self.ip = conn, user, token, ip


def dispatch(method, path, headers, raw_body, ip):
    """Return (status, payload, set_cookie_header_or_None)."""
    path = path.split("?", 1)[0].rstrip("/") or "/"
    match = None
    path_known = False
    for m, rx, fn in _COMPILED:
        found = rx.match(path)
        if found:
            path_known = True
            if m == method:
                match = (fn, found.groups())
                break
    if match is None:
        return (405 if path_known else 404), {"error": "Not found"}, None
    if method != "GET" and headers.get(CSRF_HEADER[0]) != CSRF_HEADER[1]:
        return 403, {"error": "Request refused (missing security header)"}, None
    body = {}
    if method in ("POST", "PUT", "PATCH") and raw_body:
        try:
            body = json.loads(raw_body.decode("utf-8"))
        except (ValueError, UnicodeDecodeError):
            return 400, {"error": "The request is not valid JSON"}, None
        if not isinstance(body, dict):
            return 400, {"error": "The request must be a JSON object"}, None
    conn = db.connect()
    try:
        token = auth.token_from_cookie(headers.get("Cookie"))
        ctx = Ctx(conn, auth.user_from_token(conn, token), token, ip)
        fn, groups = match
        result = fn(ctx, body, *groups)
        status, payload = result[0], result[1]
        cookie = result[2] if len(result) > 2 else None
        return status, payload, cookie
    except ApiError as e:
        return e.status, {"error": e.message}, None
    except Exception:                                    # never leave the browser without an answer
        traceback.print_exc()
        return 500, {"error": "The server had a problem. Please try again"}, None
    finally:
        conn.close()