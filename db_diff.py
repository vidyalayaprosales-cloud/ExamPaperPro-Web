import sqlite3

A = r"E:\ExamPaperPro_Final\exam_paper.db"
B = r"E:\ExamPaperPro_Final\ExamPaperPro_Release\exam_paper.db"


def load(path):
    con = sqlite3.connect("file:%s?mode=ro" % path.replace("\\", "/"), uri=True)
    q = set(con.execute("SELECT class_level, subject, qtype, text FROM questions").fetchall())
    p = set(con.execute("SELECT exam_name, class_level, subject, created_at FROM papers").fetchall())
    con.close()
    return q, p


qa, pa = load(A)
qb, pb = load(B)
print("A = Final (root)         : sawal=%d  paper=%d" % (len(qa), len(pa)))
print("B = Final\\ExamPaperPro_Release: sawal=%d  paper=%d" % (len(qb), len(pb)))
print()
print("Sawal  : dono mein =%d | sirf A mein =%d | sirf B mein =%d" % (len(qa & qb), len(qa - qb), len(qb - qa)))
print("Paper  : dono mein =%d | sirf A mein =%d | sirf B mein =%d" % (len(pa & pb), len(pa - pb), len(pb - pa)))
for name, s in (("sirf A ke sawal", qa - qb), ("sirf B ke sawal", qb - qa)):
    print("\n%s (pehle 3):" % name)
    for r in sorted(s, key=str)[:3]:
        print("  Class %s %s %s: %s" % (r[0], r[1], r[2], str(r[3])[:50].replace("\n", " ")))