Exam Paper Pro - installer banane ke steps (Windows, ek baar)
=============================================================
1. Ye poora folder E:\ExamPaperPro_Release mein rakhein (purane dev folder se alag).
   Is folder mein koi exampaper.env, database ya .bak file nahi honi chahiye.
2. build_exampaper.bat par double-click. 2-5 minute lagte hain.
   Bana: dist\ExamPaperPro\ExamPaperPro.exe  (pehle ise akele chalakar dekh lein)
3. Inno Setup (jrsoftware.org) kholein, ExamPaperPro.iss open karein, Compile (Ctrl+F9).
   Bana: Output\ExamPaperProSetup.exe  <- ye school ko dena hai.
4. School ke PC par Setup chalayein. Desktop par "Exam Paper Pro" icon aayega.
5. Pehli baar icon kholne par:
   a) Admin banane ka page aayega (username/password chunein)
   b) Settings mein Gemini key paste karke "Save karke test karein"
   c) Firewall ka popup aaye to "Allow access" (phone par chalane ke liye)
   d) Kruti Dev chahiye to school PC par Kruti Dev 010 font install hona chahiye.
6. Phone: launcher window mein "Phone par" wala link usi WiFi ke phone mein kholein.
Update karne par: naya Setup chalayein. School ka data (database, users, key) badalta nahi.
Admin ka password bhool jayein: install folder mein "python paper_auth.py reset-admin" (ya mujhse poochhein).
