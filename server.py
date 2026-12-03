#!/usr/bin/env python3
"""Student Attendance Management System – Python Mini Project

    Authors: ANAM AHMAD, ADNAN SAIF, RABBAT KHAN, SURANJAN MAHAPATRA

Run (Windows, macOS, Linux – Python 3.8+, nothing to install):

    python server.py              open http://localhost:8000      (this computer only)
    python server.py --lan        let other computers / phones on your Wi-Fi use it too
    python server.py --port 9000
    python server.py --demo       create sample logins for a presentation (see the console)
    python server.py --reset-password USERNAME     set a new password for a forgotten login

Data is stored in data/attendance.db (SQLite). Every HOD sees only his or her own department.
"""
from html import parser
import os
import argparse
import getpass
import socket
import sys
import threading
import webbrowser

from backend import api, auth, db
from backend.httpd import Handler, Server

AUTHORS = "ANAM AHMAD • ADNAN SAIF • RABBAT KHAN • SURANJAN MAHAPATRA"


def lan_ip():
    s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
    try:
        s.connect(("10.255.255.255", 1))
        return s.getsockname()[0]
    except OSError:
        return None
    finally:
        s.close()


def reset_password(username):
    conn = db.connect()
    try:
        row = conn.execute("SELECT id FROM users WHERE username = ?", (username,)).fetchone()
        if not row:
            raise SystemExit(f"No account named “{username}”.")
        pw = getpass.getpass("New password: ")
        if pw != getpass.getpass("Repeat the password: "):
            raise SystemExit("The two passwords are different.")
        if len(pw) < auth.MIN_PASSWORD:
            raise SystemExit(f"The password needs at least {auth.MIN_PASSWORD} characters.")
        salt, h = auth.hash_password(pw)
        with db.transaction(conn):
            conn.execute("UPDATE users SET pw_salt = ?, pw_hash = ? WHERE id = ?", (salt, h, row["id"]))
            conn.execute("DELETE FROM sessions WHERE user_id = ?", (row["id"],))
        print(f"Password of “{username}” changed.")
    finally:
        conn.close()


def make_demo():
    """Sample logins for a classroom demonstration (password: demo1234). Do not use in real life."""
    conn = db.connect()
    made = []
    try:
        with db.transaction(conn):
            if not conn.execute("SELECT 1 FROM users WHERE role = 'admin'").fetchone():
                api._new_user(conn, "admin", "Administrator", "admin", None, "demo1234")
                made.append(("admin", "Administrator (all departments)"))
            for dept, uname, name in (("CSE", "hod_cse", "HOD of CSE"), ("ECE", "hod_ece", "HOD of ECE"),
                                      ("ME", "hod_me", "HOD of ME"), ("CE", "hod_ce", "HOD of CE")):
                if not conn.execute("SELECT 1 FROM users WHERE username = ?", (uname,)).fetchone():
                    api._new_user(conn, uname, name, "hod", dept, "demo1234")
                    made.append((uname, f"{name} – sees only {dept}"))
    finally:
        conn.close()
    return made


def main():
    ap = argparse.ArgumentParser(description="Student Attendance Management System")
    ap.add_argument("--port", type=int, default=8000)
    ap.add_argument("--lan", action="store_true", help="allow other devices on your network")
    ap.add_argument("--no-browser", action="store_true")
    ap.add_argument("--demo", action="store_true", help="create demo logins (password demo1234)")
    ap.add_argument("--reset-password", metavar="USERNAME")
    parser.add_argument("--port", type=int, default=int(os.environ.get("PORT", 8000)))
    args = ap.parse_args()

    db.init_db()
    if args.reset_password:
        return reset_password(args.reset_password)
    demo = make_demo() if args.demo else []

    host = "0.0.0.0" if args.lan else "127.0.0.1"
    httpd, port = None, args.port
    for p in range(port, port + 20):              # use the next free port when 8000 is busy
        try:
            httpd = Server((host, p), Handler)
            port = p
            break
        except OSError:
            continue
    if httpd is None:
        raise SystemExit("Could not find a free port. Try: python server.py --port 9000")

    url = f"http://localhost:{port}/"
    print("=" * 66)
    print(" Student Attendance Management System  –  Python Mini Project")
    print(f" by {AUTHORS}")
    print("-" * 66)
    print(f"   Open:  {url}")
    if args.lan:
        ip = lan_ip()
        if ip:
            print(f"   Other devices on your network:  http://{ip}:{port}/")
        print("   (Use --lan only on a network you trust: it is plain HTTP.)")
    first = db.connect().execute("SELECT 1 FROM users WHERE role = 'admin'").fetchone() is None
    if first:
        print("   First start: the page asks you to create the administrator.")
    for uname, what in demo:
        print(f"   DEMO login  {uname:8s} / demo1234   ({what})")
    print("   Database: data/attendance.db      Stop: press Ctrl+C")
    print("=" * 66)

    if not args.no_browser:
        threading.Timer(0.8, lambda: webbrowser.open(url)).start()
    try:
        httpd.serve_forever()
    except KeyboardInterrupt:
        print("\nStopped.")
    finally:
        httpd.server_close()


if __name__ == "__main__":
    sys.exit(main())
