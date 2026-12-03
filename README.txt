STUDENT ATTENDANCE MANAGEMENT SYSTEM  -  PYTHON MINI PROJECT
=============================================================
Project by:  ANAM AHMAD  |  ADNAN SAIF  |  RABBAT KHAN  |  SURANJAN MAHAPATRA

The server, the database (SQLite), the logins and the access control are written in Python (standard
library only: nothing to install). The screens run in the browser.


1. START  (Windows, macOS, Linux - needs Python 3.8 or newer)
--------------------------------------------------------------
  Windows : double-click  start.bat
  Mac/Linux: ./start.sh   (if it says "permission denied":  sh start.sh   or   python3 server.py)
  Then open  http://localhost:8000  (the browser opens by itself).

  python server.py --lan                other computers / phones on the same Wi-Fi can use it
  python server.py --port 9000          use another port
  python server.py --demo               create sample logins for a presentation
                                        (admin, hod_cse, hod_ece, hod_me, hod_ce - password demo1234)
  python server.py --reset-password NAME   set a new password for a forgotten login

  Opening index.html as a plain file does NOT work any more: logins and data live in the server.


2. FIRST TIME
-------------
  1) The page asks you to create the ADMINISTRATOR (name, username, password). Asked only once.
  2) Admin -> "Accounts" tab: departments are ready (CSE, IT, ECE, EEE, ME, CE, AEIE, BCA, MCA, MBA;
     add more if needed). Create a LOGIN for the HOD of every department.
  3) Give each HOD the username and password. HODs can change it with the key button.


3. WHO SEES WHAT
----------------
  Administrator : all departments; creates departments and HOD logins.
  HOD           : ONLY the students, lecturers, subjects, attendance and notices of his / her own
                  department. Many HODs of different departments can work at the same moment; each
                  one's data is saved separately and no HOD can read or change another department
                  (the server refuses it, even if someone tries to cheat from the browser).
  Lecturer      : login is created by the HOD (Lecturers & HODs -> "Login for this lecturer").
                  Takes attendance, sees the department's students, sends class-lecturer notices.
  Student       : no login. Login page -> "Student notice board" -> choose department, section, semester.


4. SUBJECTS
-----------
  * Subjects tab: every semester of every year, split into the PRESENT semester (running now) and the
    NEXT semester. The HOD chooses whether odd (1,3,5,7) or even (2,4,6,8) semesters are running.
  * THEORY subjects come from the Organizer app (CSE and IT share one list; ECE, EEE, ME, CE have their
    own; EEE, ME and CE use the ECE list in semesters 1-2, like the Organizer does).
    AEIE, BCA, MCA and MBA are "coming soon" in the Organizer, so add their subjects once.
  * LAB subjects are typical defaults (they are not in the Organizer). The HOD can add or remove any
    subject so the lists match the university syllabus.
  * Lecturers: "Add a Lecturer" has "Subjects taught" (tick them) - they appear first when that
    lecturer takes attendance.
  * Practical labs can be 1, 2, 3 or 4 periods (the lecturer chooses); never across the lunch break.


5. DAILY USE
------------
  Add Students (form, paste from Excel, or CSV) -> Take Attendance (tick one or more periods, mark P/A)
  -> Weekly Log & Reports (choose dates, see student names, download Excel).
  Changes are saved to the server automatically - watch "Saved" at the top of the page.


6. NOTICES
----------
  HOD            -> students and/or lecturers of the department (all sections or chosen ones).
  Class lecturer -> students of the sections he / she is class lecturer of.
  Students read them without logging in.


7. DATA, BACKUP, SECURITY
-------------------------
  * All data is in  data/attendance.db  (created on first start). COPY THIS FILE to back everything up.
    "Save Backup" in the app also exports what you can see; "Restore Backup" merges a backup file
    (backups of the earlier browser-only version can be restored too).
  * Passwords are stored as salted PBKDF2-SHA256 hashes; wrong passwords are limited (5 per 5 minutes);
    every request is checked on the server for login and department.
  * With --lan the connection is plain HTTP: use it only on a network you trust.
  * Data entered in the earlier browser-only version is not moved automatically: use its
    "Save Backup" and restore the file here.


8. PROJECT FILES
----------------
  server.py              start the program (command line options above)
  backend/curriculum.py  subjects of every department and semester (Organizer lists + default labs)
  backend/db.py          SQLite database: tables, indexes, first-run data
  backend/auth.py        password hashing, login sessions, brute-force limit
  backend/api.py         all server functions and the department access rules
  backend/httpd.py       small multi-threaded web server
  static/index.html      the screens (HTML + JavaScript, styles included, works offline)
  start.bat / start.sh   one-click start
