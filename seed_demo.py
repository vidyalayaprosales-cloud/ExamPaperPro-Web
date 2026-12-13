#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
seed_demo.py - VidyalayaPro DEMO data generator
================================================
Ye script SIRF demo database me fake data bharti hai.

SAFETY (Mahadev ka data bachane ke liye):
  1. DATABASE_URL ke database naam me "demo" hona zaroori hai, warna script turant ruk jati hai.
  2. Database "vidyalayapro" (real) ko script kabhi touch nahi karti.
  3. Script ka folder 05_Production ya "mahadev" wala ho to ruk jati hai.
  4. static/uploads me demo_ ke alawa koi file mili to ruk jati hai
     (matlab real photos copy ho gayi hain).
  5. DB me pehle se students hain to ruk jati hai (jab tak --reset na do).

Use:
  set DATABASE_URL=postgresql://postgres:PASSWORD@localhost:5432/vidyalayapro_demo
  python seed_demo.py            (khali demo DB me fake data)
  python seed_demo.py --reset    (demo DB saaf karke dobara fresh data)
"""
import os
import sys
import random
import argparse
import datetime as dt
from pathlib import Path

HERE = Path(__file__).resolve().parent

# =====================  EDITABLE SETTINGS  =====================
ADMIN_USER = 'demo'
ADMIN_PASS = 'demo123'
TEACHER_PASS = 'demo123'
ROLE_ADMIN = 'admin'
ROLE_TEACHER = 'teacher'
PASSWORD_MODE = 'werkzeug'        # 'werkzeug' (generate_password_hash) ya 'plain'

SCHOOL_NAME = 'Demo Public School'
ACADEMIC_YEAR = '2026-27'
YEAR_START = dt.date(2026, 4, 1)
TODAY = dt.date.today()

ST_PRESENT, ST_ABSENT, ST_LEAVE = 'Present', 'Absent', 'Leave'
FEE_PAID, FEE_PARTIAL, FEE_PENDING = 'Paid', 'Partial', 'Pending'
RECEIPT_ACTIVE = 'Active'
MARK_STATUS = 'Verified'
PAYROLL_MONTH_FMT = '%Y-%m'
# ===============================================================

CLASSES = ['P', 'LKG', 'UKG', '1', '2', '3', '4', '5', '6', '7', '8']
SECTIONS = ['A', 'B']
AGE = {'P': 3, 'LKG': 4, 'UKG': 5, '1': 6, '2': 7, '3': 8, '4': 9, '5': 10, '6': 11, '7': 12, '8': 13}
ANNUAL = {'P': 12000, 'LKG': 12000, 'UKG': 13000, '1': 14400, '2': 15000, '3': 16000,
          '4': 17000, '5': 18000, '6': 19500, '7': 21000, '8': 22500}
INST_DUE = ['2026-04-10', '2026-06-10', '2026-08-10', '2026-10-10', '2026-12-10', '2027-02-10', '2027-03-10']

SUBJECTS = {
    'pre': ['English', 'Hindi', 'Maths', 'EVS', 'Drawing', 'Rhymes'],
    'low': ['English', 'Hindi', 'Maths', 'EVS', 'Drawing', 'Computer'],
    'mid': ['English', 'Hindi', 'Maths', 'Science', 'Social Science', 'Computer'],
    'high': ['English', 'Hindi', 'Maths', 'Science', 'Social Science', 'Sanskrit', 'Computer'],
}


def subjects_for(cls):
    if cls in ('P', 'LKG', 'UKG'):
        return SUBJECTS['pre']
    if cls in ('1', '2'):
        return SUBJECTS['low']
    if cls in ('3', '4', '5'):
        return SUBJECTS['mid']
    return SUBJECTS['high']


BOYS = ['Aarav', 'Vivaan', 'Aditya', 'Arjun', 'Reyansh', 'Krish', 'Ishaan', 'Kabir', 'Rohan', 'Yash',
        'Dev', 'Harsh', 'Ayaan', 'Rudra', 'Shaurya', 'Atharv', 'Nikhil', 'Pranav', 'Sahil', 'Tanmay',
        'Zayan', 'Faizan', 'Armaan', 'Rehan', 'Aman', 'Karan', 'Manav', 'Lakshya', 'Om', 'Veer']
GIRLS = ['Aanya', 'Diya', 'Ananya', 'Myra', 'Saanvi', 'Kiara', 'Riya', 'Pari', 'Navya', 'Ishita',
         'Tanya', 'Kavya', 'Sara', 'Anika', 'Mahi', 'Prisha', 'Aditi', 'Shreya', 'Naina', 'Khushi',
         'Zoya', 'Ayesha', 'Meher', 'Sana', 'Muskan', 'Palak', 'Simran', 'Tanvi', 'Vani', 'Jiya']
SURNAMES = ['Sharma', 'Verma', 'Gupta', 'Singh', 'Yadav', 'Mishra', 'Pandey', 'Tiwari', 'Srivastava', 'Chauhan',
            'Khan', 'Ansari', 'Siddiqui', 'Kumar', 'Patel', 'Jaiswal', 'Maurya', 'Rai', 'Dubey', 'Shukla',
            'Saxena', 'Agarwal', 'Kushwaha', 'Nishad', 'Chaudhary', 'Ahmad', 'Qureshi', 'Mehra', 'Bose', 'Joshi']
FATHERS = ['Rajesh', 'Suresh', 'Mahesh', 'Dinesh', 'Ramesh', 'Anil', 'Sunil', 'Vijay', 'Ajay', 'Sanjay',
           'Manoj', 'Pramod', 'Arvind', 'Ashok', 'Rakesh', 'Mukesh', 'Naveen', 'Deepak', 'Amit', 'Vikas',
           'Imran', 'Salman', 'Irfan', 'Shahid', 'Nadeem']
MOTHERS = ['Sunita', 'Anita', 'Kavita', 'Savita', 'Geeta', 'Meena', 'Rekha', 'Seema', 'Poonam', 'Neha',
           'Pooja', 'Ritu', 'Shweta', 'Preeti', 'Madhu', 'Sarita', 'Anju', 'Rani', 'Shabnam', 'Nazia']
TEACHER_FIRST_F = ['Sunita', 'Neha', 'Priya', 'Kavita', 'Ritu', 'Anjali', 'Pooja', 'Shalini', 'Meenakshi', 'Swati']
TEACHER_FIRST_M = ['Rahul', 'Amit', 'Sandeep', 'Vivek', 'Manish', 'Pankaj', 'Rohit', 'Anand', 'Gaurav', 'Alok']
LOCALITIES = ['Demo Nagar', 'Sample Colony', 'Model Town', 'Test Vihar', 'Sector 5 Demo Enclave', 'Green Park Demo',
              'Civil Lines Demo', 'Station Road Demo']
TEACHER_SUBJECTS = ['English', 'English', 'English', 'Hindi', 'Hindi', 'Hindi', 'Maths', 'Maths', 'Maths',
                    'Science', 'Science', 'Science', 'Social Science', 'Social Science', 'EVS', 'Drawing',
                    'Rhymes', 'Computer', 'Computer', 'Sanskrit']
PASTELS = [(255, 214, 165), (253, 255, 182), (202, 255, 191), (155, 246, 255), (160, 196, 255),
           (189, 178, 255), (255, 198, 255), (255, 173, 173), (222, 238, 234), (255, 228, 205)]
SKINS = [(224, 172, 135), (198, 134, 96), (233, 190, 150), (180, 120, 84), (210, 160, 120)]
HAIRS = [(25, 20, 18), (40, 28, 22), (55, 40, 30), (18, 18, 28)]
SHIRTS = [(255, 255, 255), (230, 240, 255), (255, 244, 230), (210, 225, 250)]


def die(msg):
    print('\n[ROK DIYA] ' + msg + '\n')
    sys.exit(1)


# ----------------------------------------------------------------- SAFETY
def guard():
    url = os.environ.get('DATABASE_URL', '').strip()
    if not url:
        die('DATABASE_URL set nahi hai. Pehle set karo, jaise:\n'
            '  set DATABASE_URL=postgresql://postgres:PASSWORD@localhost:5432/vidyalayapro_demo')
    dbname = url.rsplit('/', 1)[-1].split('?')[0].strip().lower()
    if 'demo' not in dbname:
        die('Database naam "%s" me "demo" nahi hai. Real DB par seed nahi chalega.' % dbname)
    if dbname == 'vidyalayapro':
        die('Ye real database hai. Seed nahi chalega.')
    low = str(HERE).lower()
    if 'mahadev' in low or '05_production' in low:
        die('Script real/Mahadev folder (%s) se chal rahi hai. Ise demo folder se chalao.' % HERE)
    stu = HERE / 'static' / 'uploads' / 'students'
    if stu.is_dir():
        foreign = [p.name for p in stu.iterdir() if p.is_file() and not p.name.startswith('demo_')]
        if foreign:
            die('static\\uploads\\students me %d non-demo files hain (jaise %s). Ye real photos lagti hain.\n'
                'Demo folder ki uploads saaf karo, phir chalao.' % (len(foreign), foreign[0]))
    return url


# ----------------------------------------------------------------- HELPERS
def hash_pw(pw):
    if PASSWORD_MODE == 'plain':
        return pw
    from werkzeug.security import generate_password_hash
    return generate_password_hash(pw)


def iso(d):
    return d.strftime('%Y-%m-%d')


def insert_many(conn, table, rows):
    from sqlalchemy import text
    if not rows:
        return
    cols = list(rows[0].keys())
    q = 'INSERT INTO "%s" (%s) VALUES (%s)' % (
        table, ', '.join('"%s"' % c for c in cols), ', '.join(':%s' % c for c in cols))
    for i in range(0, len(rows), 4000):
        conn.execute(text(q), rows[i:i + 4000])


def fix_sequences(conn, tables):
    from sqlalchemy import text
    if conn.dialect.name != 'postgresql':
        return
    for t in tables:
        conn.execute(text(
            "SELECT setval(pg_get_serial_sequence('\"%s\"','id'), COALESCE((SELECT MAX(id) FROM \"%s\"),1))" % (t, t)))


def make_avatar(path, gender, rnd):
    from PIL import Image, ImageDraw
    W, H = 300, 380
    img = Image.new('RGB', (W, H), rnd.choice(PASTELS))
    d = ImageDraw.Draw(img)
    skin, hair, shirt = rnd.choice(SKINS), rnd.choice(HAIRS), rnd.choice(SHIRTS)
    if gender == 'Female':
        d.ellipse((68, 50, 232, 300), fill=hair)
    d.ellipse((30, 260, 270, 540), fill=shirt)
    d.polygon([(110, 262), (150, 330), (190, 262)], fill=(60, 90, 160))
    d.rectangle((128, 205, 172, 275), fill=skin)
    d.ellipse((85, 75, 215, 235), fill=skin)
    if gender == 'Female':
        d.pieslice((80, 62, 220, 190), 180, 360, fill=hair)
    else:
        d.pieslice((82, 64, 218, 180), 175, 365, fill=hair)
    d.ellipse((120, 140, 134, 154), fill=(30, 30, 30))
    d.ellipse((166, 140, 180, 154), fill=(30, 30, 30))
    d.arc((125, 160, 175, 205), 20, 160, fill=(150, 60, 60), width=4)
    path.parent.mkdir(parents=True, exist_ok=True)
    img.save(str(path), 'JPEG', quality=82)


def make_logo(path):
    from PIL import Image, ImageDraw
    img = Image.new('RGBA', (300, 300), (255, 255, 255, 0))
    d = ImageDraw.Draw(img)
    d.ellipse((10, 10, 290, 290), fill=(30, 64, 175), outline=(250, 204, 21), width=10)
    d.rectangle((90, 120, 210, 190), fill=(255, 255, 255))
    d.polygon([(70, 125), (150, 70), (230, 125)], fill=(250, 204, 21))
    d.rectangle((140, 140, 160, 190), fill=(30, 64, 175))
    path.parent.mkdir(parents=True, exist_ok=True)
    img.save(str(path), 'PNG')


def grade_of(pct):
    if pct >= 90: return 'A+', 10.0
    if pct >= 80: return 'A', 9.0
    if pct >= 70: return 'B+', 8.0
    if pct >= 60: return 'B', 7.0
    if pct >= 50: return 'C', 6.0
    if pct >= 33: return 'D', 5.0
    return 'E', 0.0


def clip(x, lo, hi):
    return max(lo, min(hi, x))


# ----------------------------------------------------------------- MAIN
def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--reset', action='store_true', help='demo DB saaf karke fresh data')
    args = ap.parse_args()

    url = guard()

    from sqlalchemy import create_engine, text
    engine = create_engine(url)
    rnd = random.Random(20261104)
    random.seed(20261104)
    now = dt.datetime.now().replace(microsecond=0)

    with engine.begin() as conn:
        if conn.dialect.name == 'postgresql':
            cur = conn.execute(text('SELECT current_database()')).scalar()
            if 'demo' not in str(cur).lower() or str(cur).lower() == 'vidyalayapro':
                die('Connected database "%s" demo nahi hai.' % cur)
        have = conn.execute(text('SELECT COUNT(*) FROM student')).scalar()
        if have and not args.reset:
            die('Is DB me pehle se %d students hain. Fresh karna ho to --reset lagao.' % have)
        if args.reset:
            print('Demo DB saaf ho rahi hai...')
            tabs = ['attendance', 'book', 'book_issue', 'exam', 'exam_type', 'fee_structure', 'student_fee',
                    'receipt', 'receipt_line', 'homework', 'notice', 'payroll_record', 'result', 'school',
                    'school_settings', 'staff_attendance', 'student', 'student_transport', 'subject',
                    'teacher', 'timetable', 'transport', 'user']
            if conn.dialect.name == 'postgresql':
                conn.execute(text('TRUNCATE ' + ', '.join('"%s"' % t for t in tabs) + ' RESTART IDENTITY CASCADE'))
            else:
                for t in tabs:
                    conn.execute(text('DELETE FROM "%s"' % t))
            for sub in ('students', 'teachers', 'school'):
                dd = HERE / 'static' / 'uploads' / sub
                if dd.is_dir():
                    for p in dd.glob('demo_*'):
                        p.unlink()

        up = HERE / 'static' / 'uploads'

        # ---- school + settings
        insert_many(conn, 'school', [dict(id=1, tenant_id='demo', school_name=SCHOOL_NAME, is_active=True)])
        make_logo(up / 'school' / 'demo_logo.png')
        make_avatar(up / 'school' / 'demo_principal.jpg', 'Male', rnd)
        insert_many(conn, 'school_settings', [dict(
            id=1, school_id=1, school_name=SCHOOL_NAME,
            school_address='Demo Nagar, Main Road, Demo City', school_phone='9999000000',
            school_email='demo@vidyalayapro.in', affiliation='Demo Affiliation No. 0000000',
            academic_year=ACADEMIC_YEAR, school_logo='uploads/school/demo_logo.png',
            school_code='DEMO001', school_city='Lucknow', school_state='Uttar Pradesh',
            school_pincode='226001', established_year='2005', principal_name='Mr. Demo Principal',
            principal_photo='uploads/school/demo_principal.jpg',
            school_tagline='VidyalayaPro Demo School', school_start_time='08:00', school_end_time='14:00',
            year_start=iso(YEAR_START), year_end='2027-03-31', install_date=iso(TODAY),
            notify_sms=False, notify_whatsapp=False, receipt_watermark=True,
            receipt_watermark_text='DEMO', receipt_qr_enabled=False,
            show_collection_date_on_receipt=True)])

        # ---- users + teachers
        users = [dict(id=1, school_id=1, username=ADMIN_USER, password=hash_pw(ADMIN_PASS), role=ROLE_ADMIN,
                      name='Demo Admin', password_changed=True, email='admin@demo.example',
                      phone='9999000001', photo='', created_at=now, is_active=True)]
        teachers = []
        t_by_subject = {}
        for i, subj in enumerate(TEACHER_SUBJECTS):
            tid = i + 1
            uid = i + 2
            female = (i % 2 == 0)
            first = rnd.choice(TEACHER_FIRST_F if female else TEACHER_FIRST_M)
            name = '%s %s' % (first, rnd.choice(SURNAMES))
            desig = ['PRT', 'TGT', 'PGT'][i % 3]
            salary = {'PRT': 18000, 'TGT': 24000, 'PGT': 32000}[desig]
            photo = 'uploads/teachers/demo_t%03d.jpg' % tid
            make_avatar(up / 'teachers' / ('demo_t%03d.jpg' % tid), 'Female' if female else 'Male', rnd)
            uname = 'teacher%d' % tid
            users.append(dict(id=uid, school_id=1, username=uname, password=hash_pw(TEACHER_PASS),
                              role=ROLE_TEACHER, name=name, password_changed=True,
                              email='%s@demo.example' % uname, phone='99990010%02d' % tid, photo=photo,
                              created_at=now, is_active=True))
            teachers.append(dict(
                id=tid, user_id=uid, employee_id='DEMO-T%03d' % tid, name=name, subject=subj,
                subjects_taught=subj, class_assigned='', classes_taught='', designation=desig,
                department='Teaching', qualification=rnd.choice(['B.A., B.Ed', 'M.A., B.Ed', 'B.Sc., B.Ed', 'M.Sc., B.Ed']),
                experience_years=rnd.randint(1, 15), phone='99990010%02d' % tid,
                email='%s@demo.example' % uname,
                dob='%d-%02d-%02d' % (rnd.randint(1978, 1999), rnd.randint(1, 12), rnd.randint(1, 28)),
                gender='Female' if female else 'Male',
                address='%d, %s' % (rnd.randint(1, 120), rnd.choice(LOCALITIES)), city='Lucknow',
                state='Uttar Pradesh', salary=float(salary),
                join_date='%d-%02d-01' % (rnd.randint(2015, 2025), rnd.randint(1, 12)),
                photo=photo, is_active=True))
            t_by_subject.setdefault(subj, []).append(tid)
        for ci, cls in enumerate(CLASSES):
            teachers[ci]['class_assigned'] = cls
        insert_many(conn, 'user', users)
        insert_many(conn, 'teacher', teachers)
        class_teacher_uid = {cls: teachers[ci]['user_id'] for ci, cls in enumerate(CLASSES)}

        # ---- subjects + exam types
        subj_rows = []
        for cls in CLASSES:
            for so, s in enumerate(subjects_for(cls), 1):
                subj_rows.append(dict(class_name=cls, name=s, sort_order=so, is_active=True, created_at=now))
        insert_many(conn, 'subject', subj_rows)
        exam_types = ['Unit Test 1', 'Half Yearly', 'Unit Test 2', 'Annual']
        insert_many(conn, 'exam_type', [dict(name=n, sort_order=i + 1, is_active=True, created_at=now)
                                        for i, n in enumerate(exam_types)])

        # ---- transport
        routes = [
            ('Route 1 - Demo Nagar', 'Ramesh Demo', '9999002001', 'UP32 AB 1001', 'Bus', 40, 800.0, 'Demo Nagar, Sample Colony, Model Town'),
            ('Route 2 - Civil Lines', 'Suresh Demo', '9999002002', 'UP32 AB 1002', 'Bus', 40, 900.0, 'Civil Lines Demo, Station Road Demo'),
            ('Route 3 - Green Park', 'Mahesh Demo', '9999002003', 'UP32 CD 2001', 'Van', 14, 700.0, 'Green Park Demo, Test Vihar'),
            ('Route 4 - Sector 5', 'Dinesh Demo', '9999002004', 'UP32 CD 2002', 'Van', 14, 650.0, 'Sector 5 Demo Enclave'),
        ]
        insert_many(conn, 'transport', [dict(
            id=i + 1, route_name=r[0], driver_name=r[1], driver_phone=r[2], helper_name='Helper %d' % (i + 1),
            vehicle_no=r[3], vehicle_type=r[4], capacity=r[5], fee=r[6], stops=r[7],
            morning_time='07:00 AM', evening_time='02:30 PM') for i, r in enumerate(routes)])

        # ---- students
        students = []
        sid = 0
        for ci, cls in enumerate(CLASSES):
            for sec in SECTIONS:
                n = rnd.randint(16, 20)
                for roll in range(1, n + 1):
                    sid += 1
                    gender = rnd.choice(['Male', 'Female'])
                    first = rnd.choice(BOYS if gender == 'Male' else GIRLS)
                    sur = rnd.choice(SURNAMES)
                    fname = '%s %s' % (rnd.choice(FATHERS), sur)
                    mname = '%s %s' % (rnd.choice(MOTHERS), sur)
                    age = AGE[cls]
                    dob = dt.date(2026 - age, rnd.randint(1, 12), rnd.randint(1, 28))
                    photo_name = 'demo_s%04d.jpg' % sid
                    make_avatar(up / 'students' / photo_name, gender, rnd)
                    is_rte = (rnd.random() < 0.04) and cls not in ('P',)
                    annual = 0 if is_rte else ANNUAL[cls]
                    route = None
                    if rnd.random() < 0.18:
                        route = rnd.choice(routes)
                    students.append(dict(
                        id=sid, user_id=None, admission_no='DEMO%d%04d' % (2026, sid), name='%s %s' % (first, sur),
                        class_name=cls, section=sec, roll_no=roll, dob=iso(dob), gender=gender,
                        category=rnd.choice(['General', 'General', 'OBC', 'OBC', 'SC', 'ST']),
                        nationality='Indian', address='%d, %s' % (rnd.randint(1, 250), rnd.choice(LOCALITIES)),
                        city='Lucknow', state='Uttar Pradesh', pincode='226001',
                        father_name=fname, father_phone='9999%06d' % sid, mother_name=mname,
                        mother_phone='9998%06d' % sid, parent_name=fname, parent_phone='9999%06d' % sid,
                        emergency_contact='9999%06d' % sid, admission_date='2026-04-%02d' % rnd.randint(1, 15),
                        fee_status=FEE_PENDING, photo='uploads/students/' + photo_name,
                        transport_route=route[0] if route else None,
                        academic_year=ACADEMIC_YEAR, created_at=now, is_active=True, age=age,
                        annual_fee=annual, is_rte=is_rte, is_new=(rnd.random() < 0.25),
                        photo_pending='', photo_status='approved', _route=route))
        # attendance dates
        holidays = {dt.date(2026, 8, 15), dt.date(2026, 8, 28), dt.date(2026, 10, 2), dt.date(2026, 10, 20)}
        school_days = []
        d = YEAR_START
        last_day = min(TODAY - dt.timedelta(days=1), dt.date(2027, 3, 31))
        while d <= last_day:
            vacation = dt.date(2026, 5, 25) <= d <= dt.date(2026, 6, 30)
            if d.weekday() != 6 and d not in holidays and not vacation:
                school_days.append(d)
            d += dt.timedelta(days=1)

        # ---- transport assignment
        st_rows = []
        for s in students:
            route = s.pop('_route')
            if route:
                st_rows.append(dict(student_id=s['id'], transport_id=routes.index(route) + 1,
                                    pickup_point=route[7].split(',')[0], monthly_fee=route[6],
                                    from_date='2026-04-01', assigned_by='demo', created_at=now))

        # ---- fees
        due_idx = [i for i, dd in enumerate(INST_DUE) if dd <= iso(TODAY)]
        k_due = len(due_idx)
        fee_struct = []
        for cls in CLASSES:
            fee_struct.append(dict(class_name=cls, fee_type='Tuition', fee_head='Tuition Fee', amount=float(ANNUAL[cls]),
                                   frequency='Installment', late_fee=50.0, late_fee_type='Fixed',
                                   is_active=True, created_at=now))
        sfee_rows = []
        pay_events = []   # (date, student_id, [(inst_no, amount)])
        paid_total = {}
        unpaid_due = {}
        for s in students:
            annual = s['annual_fee']
            base = (annual // 7) // 10 * 10
            parts = [base] * 6
            parts.append(annual - sum(parts))
            for i in range(7):
                sfee_rows.append(dict(student_id=s['id'], academic_year=ACADEMIC_YEAR, class_name=s['class_name'],
                                      student_type='New' if s['is_new'] else 'Old', installment_no=i + 1,
                                      expected_amount=float(parts[i]), due_date=INST_DUE[i],
                                      description='Installment %d' % (i + 1), is_active=True, created_at=now))
            if s['is_rte'] or annual == 0:
                paid_total[s['id']] = 0
                unpaid_due[s['id']] = 0
                continue
            r = rnd.random()
            partial_amt = 0
            if r < 0.65:
                paid_full = k_due + (1 if rnd.random() < 0.10 else 0)
            elif r < 0.80:
                paid_full = k_due - 1
            elif r < 0.88:
                paid_full = k_due - 2
            elif r < 0.93:
                paid_full = k_due - 1
                partial_amt = int(parts[k_due - 1] * rnd.choice([0.4, 0.5, 0.6]) // 10 * 10) if k_due else 0
            elif r < 0.97:
                paid_full = 1
            else:
                paid_full = 0
            paid_full = clip(paid_full, 0, 7)
            events = []
            for i in range(paid_full):
                due = dt.date.fromisoformat(INST_DUE[i])
                pdate = min(due + dt.timedelta(days=rnd.randint(0, 12)), TODAY - dt.timedelta(days=1))
                events.append([pdate, [(i + 1, float(parts[i]))]])
            if partial_amt and k_due:
                due = dt.date.fromisoformat(INST_DUE[k_due - 1])
                pdate = min(due + dt.timedelta(days=rnd.randint(0, 10)), TODAY - dt.timedelta(days=1))
                events.append([pdate, [(k_due, float(partial_amt))]])
            if len(events) >= 3 and rnd.random() < 0.25 and not partial_amt:
                a, b = events[-2], events[-1]
                events = events[:-2] + [[max(a[0], b[0]), a[1] + b[1]]]
            for ev in events:
                pay_events.append((ev[0], s['id'], ev[1]))
            tot = sum(sum(a for _, a in ev[1]) for ev in events)
            paid_total[s['id']] = tot
            due_amt = sum(parts[i] for i in range(k_due))
            unpaid_due[s['id']] = max(0, due_amt - tot)
        for s in students:
            if unpaid_due[s['id']] <= 0:
                s['fee_status'] = FEE_PAID
            elif paid_total[s['id']] <= 0:
                s['fee_status'] = FEE_PENDING
            else:
                s['fee_status'] = FEE_PARTIAL

        insert_many(conn, 'student', students)
        insert_many(conn, 'student_transport', [dict(id=i + 1, **r) for i, r in enumerate(st_rows)])
        insert_many(conn, 'fee_structure', fee_struct)
        insert_many(conn, 'student_fee', sfee_rows)

        pay_events.sort(key=lambda e: (e[0], e[1]))
        receipts, lines = [], []
        for rid, (pdate, stu_id, items) in enumerate(pay_events, 1):
            mode = rnd.choice(['Cash', 'Cash', 'UPI', 'UPI', 'Cheque'])
            total = sum(a for _, a in items)
            receipts.append(dict(
                id=rid, student_id=stu_id, academic_year=ACADEMIC_YEAR, receipt_no='R-%05d' % rid,
                receipt_date=iso(pdate), total_amount=total, payment_mode=mode,
                transaction_id=('DEMO%010d' % rnd.randint(1, 9999999999)) if mode == 'UPI' else None,
                received_by='Demo Admin', remarks=None, status=RECEIPT_ACTIVE, cancelled_reason=None,
                cancelled_at=None, cancelled_by=None,
                created_at=dt.datetime.combine(pdate, dt.time(10, rnd.randint(0, 59)))))
            for inst_no, amt in items:
                lines.append(dict(receipt_id=rid, installment_no=inst_no, fee_head='Tuition Fee', amount=amt,
                                  discount=0.0, late_fee=0.0, notes=None, created_at=receipts[-1]['created_at']))
        insert_many(conn, 'receipt', receipts)
        insert_many(conn, 'receipt_line', lines)

        # ---- exams + results
        exam_rows, result_rows = [], []
        ability = {s['id']: clip(rnd.gauss(0.68, 0.14), 0.30, 0.96) for s in students}
        by_class = {}
        for s in students:
            by_class.setdefault(s['class_name'], []).append(s)
        exam_defs = [('Unit Test 1', dt.date(2026, 7, 20)), ('Half Yearly', dt.date(2026, 9, 21))]
        eid = 0
        for ci, cls in enumerate(CLASSES):
            pre = cls in ('P', 'LKG', 'UKG')
            for ename, start in exam_defs:
                mx = (20 if pre else 25) if ename == 'Unit Test 1' else (50 if pre else 100)
                for si, subj in enumerate(subjects_for(cls)):
                    eid += 1
                    edate = start + dt.timedelta(days=si)
                    if edate.weekday() == 6:
                        edate += dt.timedelta(days=1)
                    exam_rows.append(dict(id=eid, name=ename, class_name=cls, subject=subj, date=iso(edate),
                                          time='09:00 AM', room='Room %d' % (101 + ci), max_marks=mx,
                                          passing_marks=int(round(mx * 0.33)), created_by=1))
                    for s in by_class[cls]:
                        if rnd.random() < 0.02:
                            result_rows.append(dict(student_id=s['id'], exam_id=eid, marks=0.0, theory_marks=0.0,
                                                    practical_marks=None, internal_marks=None, grade='AB',
                                                    grade_point=0.0, rank=None, is_absent=True, remarks=None,
                                                    mark_status=MARK_STATUS))
                            continue
                        pct = clip(ability[s['id']] + rnd.gauss(0, 0.08), 0.18, 1.0)
                        marks = round(pct * mx * 2) / 2.0
                        g, gp = grade_of(marks * 100.0 / mx)
                        result_rows.append(dict(student_id=s['id'], exam_id=eid, marks=marks, theory_marks=marks,
                                                practical_marks=None, internal_marks=None, grade=g,
                                                grade_point=gp, rank=None, is_absent=False, remarks=None,
                                                mark_status=MARK_STATUS))
        insert_many(conn, 'exam', exam_rows)
        insert_many(conn, 'result', result_rows)

        # ---- attendance (students)
        att_rows = []
        for s in students:
            p = clip(rnd.gauss(0.91, 0.06), 0.70, 0.99)
            marker = class_teacher_uid[s['class_name']]
            for day in school_days:
                x = rnd.random()
                if x < p:
                    st = ST_PRESENT
                elif x < p + (1 - p) * 0.35:
                    st = ST_LEAVE
                else:
                    st = ST_ABSENT
                att_rows.append(dict(student_id=s['id'], date=iso(day), status=st, marked_by=marker, note=None))
        insert_many(conn, 'attendance', att_rows)

        # ---- staff attendance + payroll
        sa_rows = []
        for t in teachers:
            p = clip(rnd.gauss(0.95, 0.03), 0.85, 0.995)
            for day in school_days:
                x = rnd.random()
                st = ST_PRESENT if x < p else (ST_LEAVE if x < p + (1 - p) * 0.6 else ST_ABSENT)
                sa_rows.append(dict(teacher_id=t['id'], date=iso(day), status=st, remark=None,
                                    marked_by='Demo Admin', created_at=now))
        insert_many(conn, 'staff_attendance', sa_rows)

        pay_rows = []
        for mo in [dt.date(2026, 8, 1), dt.date(2026, 9, 1), dt.date(2026, 10, 1)]:
            for t in teachers:
                g = t['salary']
                basic = round(g * 0.55)
                hra = round(g * 0.15)
                da = round(g * 0.15)
                ta = round(g * 0.05)
                other = g - basic - hra - da - ta
                pf = round(basic * 0.12)
                pt = 200.0 if g > 15000 else 0.0
                ded = pf + pt
                paid = mo < dt.date(2026, 10, 1)
                pay_rows.append(dict(
                    teacher_id=t['id'], month_year=mo.strftime(PAYROLL_MONTH_FMT), working_days=26,
                    days_present=rnd.randint(23, 26), basic=float(basic), hra=float(hra), da=float(da),
                    ta=float(ta), other_allow=float(other), gross=float(g), pf=float(pf), gpf=0.0, esi=0.0,
                    pt=pt, advance=0.0, tds=0.0, total_ded=float(ded), net=float(g - ded), remarks=None,
                    is_paid=paid,
                    paid_date=iso((mo.replace(day=28) + dt.timedelta(days=4)).replace(day=1) + dt.timedelta(days=4)) if paid else None,
                    created_at=now, created_by='demo'))
        insert_many(conn, 'payroll_record', pay_rows)

        # ---- timetable
        days = ['Monday', 'Tuesday', 'Wednesday', 'Thursday', 'Friday', 'Saturday']
        slots = [('08:00', '08:40'), ('08:40', '09:20'), ('09:20', '10:00'), ('10:30', '11:10'),
                 ('11:10', '11:50'), ('11:50', '12:30')]
        tt = []
        for cls in CLASSES:
            subs = subjects_for(cls)
            for sec_i, sec in enumerate(SECTIONS):
                for di, day in enumerate(days):
                    for pi, (a, b) in enumerate(slots):
                        subj = subs[(pi + di) % len(subs)]
                        pool = t_by_subject.get(subj) or [1]
                        tt.append(dict(class_name=cls, section=sec, day=day, period=pi + 1, subject=subj,
                                       teacher_id=pool[(sec_i + CLASSES.index(cls)) % len(pool)],
                                       start_time=a, end_time=b))
        insert_many(conn, 'timetable', tt)

        # ---- homework + notices
        hw = []
        for i in range(24):
            cls = rnd.choice(CLASSES)
            subj = rnd.choice(subjects_for(cls))
            pool = t_by_subject.get(subj) or [1]
            hw.append(dict(teacher_id=pool[0], class_name=cls, subject=subj,
                           title='%s - Practice Sheet %d' % (subj, i + 1),
                           description='Demo homework: complete the practice sheet in your notebook.',
                           due_date=iso(TODAY + dt.timedelta(days=rnd.randint(-2, 6))),
                           created_at=now - dt.timedelta(days=rnd.randint(0, 5))))
        insert_many(conn, 'homework', hw)
        notices = [
            ('Diwali Holidays', 'School will remain closed for Diwali holidays as per the demo calendar.', 'All', 'High'),
            ('Parent Teacher Meeting', 'PTM is scheduled for the coming Saturday at 10:00 AM.', 'Parents', 'Normal'),
            ('Annual Sports Day', 'Annual sports day practice starts from next week.', 'All', 'Normal'),
            ('Fee Reminder', 'Parents are requested to clear pending installment dues before the due date.', 'Parents', 'High'),
            ('Staff Meeting', 'All teachers to attend a staff meeting after school hours on Friday.', 'Teachers', 'Normal'),
            ('Winter Uniform', 'Winter uniform will be compulsory from 15 November.', 'All', 'Normal'),
        ]
        insert_many(conn, 'notice', [dict(title=t, content=c, target=tg, priority=pr, created_by=1,
                                          created_at=now - dt.timedelta(days=i * 2), is_active=True)
                                     for i, (t, c, tg, pr) in enumerate(notices)])

        # ---- library
        titles = [('Panchatantra Stories', 'Vishnu Sharma', 'Stories'), ('Akbar Birbal Tales', 'Folk Tales', 'Stories'),
                  ('Wings of Fire', 'A.P.J. Abdul Kalam', 'Biography'), ('Gitanjali', 'Rabindranath Tagore', 'Poetry'),
                  ('Malgudi Days', 'R.K. Narayan', 'Fiction'), ('Ramayana for Children', 'Retold', 'Epic'),
                  ('Mahabharata for Children', 'Retold', 'Epic'), ("Gulliver's Travels", 'Jonathan Swift', 'Fiction'),
                  ('Alice in Wonderland', 'Lewis Carroll', 'Fiction'), ('Atlas of the World', 'Demo Press', 'Reference'),
                  ('Science Encyclopedia', 'Demo Press', 'Reference'), ('Hindi Vyakaran', 'Demo Press', 'Textbook'),
                  ('Maths Magic', 'Demo Press', 'Textbook'), ('English Grammar', 'Demo Press', 'Textbook'),
                  ('General Knowledge 2026', 'Demo Press', 'Reference'), ('Moral Stories', 'Folk Tales', 'Stories'),
                  ('Jungle Book', 'Rudyard Kipling', 'Fiction'), ('Treasure Island', 'R.L. Stevenson', 'Fiction'),
                  ('Our Environment', 'Demo Press', 'Science'), ('Indian History Simplified', 'Demo Press', 'History')]
        books = []
        for i, (t, a, c) in enumerate(titles, 1):
            tc = rnd.randint(3, 10)
            books.append(dict(id=i, title=t, author=a, isbn='978-0-00-%06d-0' % i, category=c, publisher='Demo Press',
                              edition='1st', year=str(rnd.randint(2015, 2025)), total_copies=tc, available=tc))
        issues = []
        for _ in range(40):
            b = rnd.choice(books)
            stu = rnd.choice(students)
            idate = TODAY - dt.timedelta(days=rnd.randint(1, 50))
            due = idate + dt.timedelta(days=14)
            if rnd.random() < 0.6:
                ret = idate + dt.timedelta(days=rnd.randint(3, 20))
                fine = float(max(0, (ret - due).days) * 2)
                issues.append(dict(book_id=b['id'], student_id=stu['id'], issue_date=iso(idate), due_date=iso(due),
                                   return_date=iso(ret), fine=fine, status='Returned'))
            else:
                issues.append(dict(book_id=b['id'], student_id=stu['id'], issue_date=iso(idate), due_date=iso(due),
                                   return_date=None, fine=0.0, status='Issued'))
                b['available'] = max(0, b['available'] - 1)
        insert_many(conn, 'book', books)
        insert_many(conn, 'book_issue', issues)

        fix_sequences(conn, ['school', 'school_settings', 'user', 'teacher', 'subject', 'exam_type', 'transport',
                             'student', 'student_transport', 'fee_structure', 'student_fee', 'receipt',
                             'receipt_line', 'exam', 'result', 'attendance', 'staff_attendance', 'payroll_record',
                             'timetable', 'homework', 'notice', 'book', 'book_issue'])

        n_paid = sum(1 for s in students if s['fee_status'] == FEE_PAID)
        n_part = sum(1 for s in students if s['fee_status'] == FEE_PARTIAL)
        n_pend = sum(1 for s in students if s['fee_status'] == FEE_PENDING)

    print('')
    print('DEMO DATA READY  (%s)' % SCHOOL_NAME)
    print('  students      : %d   (photos: static\\uploads\\students\\demo_*.jpg)' % len(students))
    print('  teachers      : %d' % len(teachers))
    print('  attendance    : %d rows (%d school days)' % (len(att_rows), len(school_days)))
    print('  receipts      : %d   fee status -> paid %d / partial %d / pending %d' % (len(receipts), n_paid, n_part, n_pend))
    print('  exams/results : %d / %d' % (len(exam_rows), len(result_rows)))
    print('  login         : %s / %s   (teachers: teacher1..teacher%d / %s)' % (
        ADMIN_USER, ADMIN_PASS, len(teachers), TEACHER_PASS))


if __name__ == '__main__':
    main()
