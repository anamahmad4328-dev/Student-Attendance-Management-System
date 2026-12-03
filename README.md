# 🎓 Student Attendance Management System

A **Python mini project** for managing student attendance across departments. The server, database (SQLite), logins and access control are written in pure Python (**standard library only — nothing to install**). The screens run in the browser.

**Authors:** Anam Ahmad · Adnan Saif · Rabbat Khan · Suranjan Mahapatra

---

## ✨ Features

- 🔐 **Secure login** – salted PBKDF2-SHA256 password hashing, brute-force limit (5 attempts per 5 minutes)
- 🏢 **Department-wise access** – each HOD sees and edits only his/her own department; enforced on the server
- 👥 **Multi-user** – many HODs and lecturers can work at the same time; data is saved separately per department
- 📝 **Take attendance** – tick one or more periods and mark Present/Absent; labs can be 1–4 periods (never across lunch break)
- 📊 **Weekly log & reports** – choose dates, view student names, download Excel
- 📥 **Add students easily** – form, paste from Excel, or CSV import
- 📚 **Subjects** – theory subjects for every semester (present and next), default lab subjects, fully editable
- 📢 **Notices** – HOD and class lecturers can send notices; students read them without logging in
- 💾 **Backup / Restore** – the whole database is a single file
- 🌐 **LAN mode** – let other computers and phones on the same Wi-Fi use it

---

## 🧰 Tech Stack

| Part | Technology |
|------|------------|
| Backend | Python 3.8+ (standard library only) |
| Database | SQLite |
| Web server | Multi-threaded HTTP server (`http.server`-based) |
| Frontend | HTML + JavaScript (single file, works offline) |

---

## 🚀 Getting Started

### Requirements
- Python **3.8 or newer** – [download here](https://www.python.org/downloads/)

### Run

**Windows:** double-click `start.bat`

**macOS / Linux:**
```bash
./start.sh
# if you get "permission denied":
sh start.sh
# or simply:
python3 server.py
```

Then open **http://localhost:8000** (the browser opens automatically).

### Command-line options

```bash
python server.py                   # this computer only
python server.py --lan             # other devices on your Wi-Fi can use it
python server.py --port 9000       # use another port
python server.py --demo            # create sample logins for a presentation
python server.py --reset-password USERNAME   # set a new password for a forgotten login
python server.py --no-browser      # do not open the browser automatically
```

> ⚠️ Opening `index.html` directly as a file does **not** work – logins and data live in the server.
> ⚠️ `--lan` uses plain HTTP. Use it only on a network you trust.

---

## 🧭 First-Time Setup

1. The page asks you to create the **Administrator** (name, username, password). This happens only once.
2. Go to Admin → **Accounts**. Departments are ready: CSE, IT, ECE, EEE, ME, CE, AEIE, BCA, MCA, MBA (add more if needed). Create a login for the HOD of every department.
3. Give each HOD their username and password. HODs can change it with the key button.

### Demo mode

`python server.py --demo` creates sample logins (password: `demo1234`):

| Username | Role |
|----------|------|
| `admin` | Administrator (all departments) |
| `hod_cse`, `hod_ece`, `hod_me`, `hod_ce` | HOD – sees only own department |

> Do not use demo logins in real life.

---

## 👤 Who Sees What

| Role | Access |
|------|--------|
| **Administrator** | All departments; creates departments and HOD logins |
| **HOD** | Only students, lecturers, subjects, attendance and notices of own department |
| **Lecturer** | Login created by the HOD. Takes attendance, sees department students, sends class-lecturer notices |
| **Student** | No login. Login page → *Student notice board* → choose department, section, semester |

---

## 📚 Subjects

- The **Subjects** tab lists every semester of every year, split into the **present** and **next** semester. The HOD chooses whether odd (1,3,5,7) or even (2,4,6,8) semesters are running.
- **Theory subjects** follow the Organizer app lists (CSE and IT share one list; ECE, EEE, ME, CE have their own; EEE, ME and CE use the ECE list in semesters 1–2).
- AEIE, BCA, MCA and MBA are "coming soon" in the Organizer, so add their subjects once.
- **Lab subjects** are typical defaults. The HOD can add or remove any subject to match the university syllabus.
- Under *Add a Lecturer*, tick **Subjects taught** – they appear first when that lecturer takes attendance.

---

## 📅 Daily Use

1. **Add Students** (form, paste from Excel, or CSV)
2. **Take Attendance** (tick one or more periods, mark P/A)
3. **Weekly Log & Reports** (choose dates, see names, download Excel)

Changes are saved to the server automatically – watch the **"Saved"** indicator at the top of the page.

---

## 📢 Notices

- **HOD** → students and/or lecturers of the department (all sections or chosen ones)
- **Class lecturer** → students of the sections he/she is class lecturer of
- **Students** read notices without logging in

---

## 💾 Data, Backup & Security

- All data is in `data/attendance.db` (created on first start). **Copy this file to back up everything.**
- **Save Backup** in the app exports what you can see; **Restore Backup** merges a backup file (backups from the earlier browser-only version can also be restored).
- Passwords are stored as salted PBKDF2-SHA256 hashes.
- Every request is checked on the server for login and department, even if someone tries to cheat from the browser.
- Data from the earlier browser-only version is not moved automatically – use its *Save Backup* and restore the file here.

---

## 📁 Project Structure

```
.
├── server.py              # Start the program (command-line options above)
├── start.bat              # One-click start (Windows)
├── start.sh               # One-click start (macOS / Linux)
├── backend/
│   ├── curriculum.py      # Subjects of every department and semester
│   ├── db.py              # SQLite database: tables, indexes, first-run data
│   ├── auth.py            # Password hashing, login sessions, brute-force limit
│   ├── api.py             # Server functions and department access rules
│   └── httpd.py           # Small multi-threaded web server
├── static/
│   └── index.html         # The screens (HTML + JavaScript, styles included)
└── data/
    └── attendance.db      # Created on first start (do not commit)
```

---

## 🙈 Recommended `.gitignore`

```
data/
*.db
__pycache__/
*.pyc
```

---

## 👨‍💻 Authors

- **Anam Ahmad**
- **Adnan Saif**
- **Rabbat Khan**
- **Suranjan Mahapatra**

Built as a Python Mini Project (B.Tech CSE).
