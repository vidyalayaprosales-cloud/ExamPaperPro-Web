import os, sqlite3, time

ROOTS = [r"E:\ExamPaperPro_Final", r"E:\ExamPaperPro_Release"]
TABLES = {"exam_paper.db": ["questions", "papers", "scans"], "exam_users.db": ["users"]}


def count(db, table):
    try:
        con = sqlite3.connect("file:%s?mode=ro" % db.replace("\\", "/"), uri=True)
        n = con.execute("SELECT COUNT(*) FROM %s" % table).fetchone()[0]
        con.close()
        return str(n)
    except Exception:
        return "-"


for root in ROOTS:
    for dp, dn, fn in os.walk(root):
        for f in fn:
            if f in TABLES:
                p = os.path.join(dp, f)
                st = os.stat(p)
                dt = time.strftime("%d-%m %H:%M", time.localtime(st.st_mtime))
                info = "  ".join("%s=%s" % (t, count(p, t)) for t in TABLES[f])
                print("%5s KB  %s  %s  %s" % (st.st_size // 1024, dt, info, p))