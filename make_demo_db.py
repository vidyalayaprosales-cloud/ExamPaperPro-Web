import os, shutil, sqlite3, datetime, sys
try:
    from werkzeug.security import generate_password_hash
except ImportError:
    print("pip install werkzeug"); sys.exit(1)

SRC      = r"E:\ExamPaperPro_Release\exam_paper.db"
DST_DIR  = r"E:\ExamPaperPro_Online\demo_build"
PAPERS   = os.path.join(DST_DIR, "exam_paper.db")
USERS    = os.path.join(DST_DIR, "exam_users.db")

os.makedirs(DST_DIR, exist_ok=True)
shutil.copy2(SRC, PAPERS)
print("Copied papers DB ->", PAPERS)

if os.path.exists(USERS): os.remove(USERS)
con = sqlite3.connect(USERS); c = con.cursor()
c.execute("""CREATE TABLE IF NOT EXISTS users (
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  username TEXT UNIQUE NOT NULL, full_name TEXT,
  pw_hash TEXT NOT NULL, role TEXT NOT NULL DEFAULT 'teacher',
  active INTEGER NOT NULL DEFAULT 1, created_at TEXT, last_login TEXT)""")
now = datetime.datetime.now().isoformat(timespec="seconds")
c.execute("INSERT INTO users (username, full_name, pw_hash, role, active, created_at) "
          "VALUES (?,?,?,?,?,?)",
          ("admin", "Demo Admin",
           generate_password_hash("demo12345"), "admin", 1, now))
con.commit(); con.close()
print("Created users DB  ->", USERS, "(admin / demo12345)")