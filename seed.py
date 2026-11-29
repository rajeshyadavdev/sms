from datetime import UTC, date, datetime, time, timedelta

from app import create_app
from app.admin.models import AuditLog, Department, FeeStructure
from app.auth.models import Role, Status, User
from app.course.models import Course, Enrollment, EnrollmentStatus
from app.extensions import db
from app.main.models import Notice, NoticeCategory, Notification
from app.student.models import (
    AssessmentType,
    Assignment,
    AttendanceRecord,
    AttendanceStatus,
    DayOfWeek,
    FeeStatus,
    Gender,
    GradeRecord,
    LeaveRequest,
    LeaveStatus,
    LeaveType,
    Section,
    Student,
    StudentFee,
    TimetableSlot,
)
from app.teacher.models import Teacher

app = create_app()

def get_or_create_user(username, email, password, role, status=Status.ACTIVE):
    user = User.query.filter_by(email=email).first()
    if not user:
        user = User(username=username, email=email, role=role, status=status)
        user.set_password(password)
        db.session.add(user)
        db.session.flush()
    return user

def seed_all():
    with app.app_context():
        print("Seeding EduFlow database...")

        # ---------------------------------------------------------
        # 1. ADMIN USER
        # ---------------------------------------------------------
        admin_email = app.config.get("ADMIN_EMAIL") or "rajeshyadav0565@gmail.com"
        admin = get_or_create_user("admin", admin_email, "admin@123", Role.ADMIN)
        print(f"[✓] Admin ready: {admin.email} / admin@123")

        # ---------------------------------------------------------
        # 2. DEPARTMENTS
        # ---------------------------------------------------------
        departments_data = [
            ("SST", "Social Science", "Professor Mohit Singh", "History, Geography, Political science."),
            ("MATH", "Mathematics", "Er. Rajesh Yadav", "Pure and applied mathematics."),
            ("SCI", "Applied Sciences", "Dr. Asang", "Physics, Chemistry, and Laboratory Sciences."),
            ("ENG", "English & Humanities", "Kashis Rawat", "Literature, communication, and social studies."),
            ("CS", "Computer Science", "Er. Rajesh Yadav", "Programming, Computer Fundamentals."),
        ]
        for code, name, hod, desc in departments_data:
            if not Department.query.filter_by(code=code).first():
                db.session.add(Department(code=code, name=name, head_of_dept=hod, description=desc))
        db.session.flush()
        print("[✓] Departments seeded")

        # ---------------------------------------------------------
        # 3. TEACHERS
        # ---------------------------------------------------------
        teachers_data = [
            {"username": "rajesh", "email": "rajeshyadav055@gmail.com", "employee_id": "EMP-2026-001", "first_name": "Rajesh", "last_name": "Yadav", "department": "Mathematics", "designation": "Head of Department", "qualification": "B.Tech in Computer Science", "phone": "8287170931"},
            {"username": "roshan", "email": "roshan@gmail.com", "employee_id": "EMP-2026-002", "first_name": "Roshan", "last_name": "Roy", "department": "Mathematics", "designation": "Senior Professor", "qualification": "M.Sc Mathematics", "phone": "9811001102"},
            {"username": "asang", "email": "asang@gmail.com", "employee_id": "EMP-2026-003", "first_name": "Asang", "last_name": "Sangtham", "department": "Applied Sciences", "designation": "Associate Professor", "qualification": "M.B.B.S", "phone": "9811001103"},
            {"username": "mohit", "email": "mohit@gmail.com", "employee_id": "EMP-2026-004", "first_name": "Mohit", "last_name": "Singh", "department": "Social Science", "designation": "Professor", "qualification": "M.A History", "phone": "9811001104"},
            {"username": "kashis", "email": "kashis@gmail.com", "employee_id": "EMP-2026-005", "first_name": "Kashis", "last_name": "Rawat", "department": "English & Humanities", "designation": "Assistant Professor", "qualification": "M.A English", "phone": "9811001105"},
        ]
        teachers = {}
        for t in teachers_data:
            u = get_or_create_user(t["username"], t["email"], "Teacher@123", Role.TEACHER)
            teacher = Teacher.query.filter_by(user_id=u.id).first()
            if not teacher:
                teacher = Teacher(user_id=u.id, employee_id=t["employee_id"], first_name=t["first_name"], last_name=t["last_name"], department=t["department"], designation=t["designation"], qualification=t["qualification"], phone=t["phone"], joining_date=date(2024, 7, 1))
                db.session.add(teacher)
                db.session.flush()
            teachers[t["employee_id"]] = teacher
        print("[✓] Teachers seeded (Password: Teacher@123)")

        # ---------------------------------------------------------
        # 4. COURSES - CLASS 8, 9, 10 (5 subjects each = 15 courses)
        # ---------------------------------------------------------
        # Format: (code, name, desc, credits, grade_level, teacher)
        courses_data = [
            # ---- CLASS 8 ----
            ("MATH-8", "Mathematics - Class 8", "Rational Numbers, Linear Equations, Squares & Cubes, Mensuration.", 4, "Grade 8", teachers["EMP-2026-001"]),
            ("SCI-8", "Science - Class 8", "Crop Production, Microorganisms, Force, Friction, Sound, Light.", 4, "Grade 8", teachers["EMP-2026-003"]),
            ("ENG-8", "English - Class 8", "Grammar, Comprehension, Writing Skills, Literature.", 3, "Grade 8", teachers["EMP-2026-005"]),
            ("SST-8", "Social Science - Class 8", "History, Geography, Civics - Class 8 NCERT.", 3, "Grade 8", teachers["EMP-2026-004"]),
            ("CS-8", "Computer Science - Class 8", "MS Office, Internet, HTML Basics, Computer Fundamentals.", 2, "Grade 8", teachers["EMP-2026-001"]),

            # ---- CLASS 9 ----
            ("MATH-9", "Mathematics - Class 9", "Number Systems, Polynomials, Coordinate Geometry, Triangles.", 4, "Grade 9", teachers["EMP-2026-002"]),
            ("SCI-9", "Science - Class 9", "Matter, Atoms, Tissues, Motion, Gravitation, Sound.", 4, "Grade 9", teachers["EMP-2026-003"]),
            ("ENG-9", "English - Class 9", "Beehive & Moments, Grammar, Writing - Class 9.", 3, "Grade 9", teachers["EMP-2026-005"]),
            ("SST-9", "Social Science - Class 9", "French Revolution, Climate, Democracy, Economics - Class 9.", 3, "Grade 9", teachers["EMP-2026-004"]),
            ("CS-9", "Computer Science - Class 9", "Python Basics, Cyber Safety, E-commerce.", 2, "Grade 9", teachers["EMP-2026-001"]),

            # ---- CLASS 10 ----
            ("MATH-10", "Mathematics - Class 10", "Real Numbers, Quadratic Equations, Trigonometry, Circles, Statistics.", 4, "Grade 10", teachers["EMP-2026-002"]),
            ("SCI-10", "Science - Class 10", "Chemical Reactions, Light, Electricity, Life Processes, Heredity.", 4, "Grade 10", teachers["EMP-2026-003"]),
            ("ENG-10", "English - Class 10", "First Flight & Footprints, Grammar, Writing - Class 10.", 3, "Grade 10", teachers["EMP-2026-005"]),
            ("SST-10", "Social Science - Class 10", "Nationalism, Resources, Power Sharing, Development - Class 10.", 3, "Grade 10", teachers["EMP-2026-004"]),
            ("CS-10", "Computer Science - Class 10", "Python, HTML, Cyber Ethics, Data Management.", 2, "Grade 10", teachers["EMP-2026-001"]),
        ]

        courses = {}
        for code, name, desc, credits, grade, teacher in courses_data:
            course = Course.query.filter_by(code=code).first()
            if not course:
                course = Course(code=code, name=name, description=desc, credits=credits, grade_level=grade, teacher_id=teacher.id if teacher else None, is_active=True)
                db.session.add(course)
                db.session.flush()
            courses[code] = course
        print("[✓] Courses seeded - 15 Courses (Class 8,9,10)")

        # ---------------------------------------------------------
        # 5. STUDENTS - 2 per class = 6 students
        # ---------------------------------------------------------
        students_data = [
            # Class 8
            {"username": "aarav_8", "email": "aarav8@eduflow.com", "roll_number": "STU2026801", "admission_number": "ADM-2026-801", "grade_level": "8", "section": Section.SECTION_A, "first_name": "Aarav", "last_name": "Kumar", "dob": date(2012, 5, 10), "gender": Gender.MALE, "phone": "9876543210", "address": "Sector 4, R.K. Puram, New Delhi", "guardian_name": "Vikash Kumar", "guardian_relation": "Father", "guardian_phone": "9876543211", "guardian_email": "vikash@example.com"},
            {"username": "priya_8", "email": "priya8@eduflow.com", "roll_number": "STU2026802", "admission_number": "ADM-2026-802", "grade_level": "8", "section": Section.SECTION_B, "first_name": "Priya", "last_name": "Singh", "dob": date(2012, 9, 12), "gender": Gender.FEMALE, "phone": "9876543220", "address": "Vasant Vihar, New Delhi", "guardian_name": "Ramesh Singh", "guardian_relation": "Father", "guardian_phone": "9876543221", "guardian_email": "ramesh@example.com"},
            # Class 9
            {"username": "rahul_9", "email": "rahul9@eduflow.com", "roll_number": "STU2026901", "admission_number": "ADM-2026-901", "grade_level": "9", "section": Section.SECTION_C, "first_name": "Rahul", "last_name": "Sharma", "dob": date(2011, 8, 15), "gender": Gender.MALE, "phone": "9876543230", "address": "Sector 4, R.K. Puram, New Delhi", "guardian_name": "Suresh Sharma", "guardian_relation": "Father", "guardian_phone": "9876543231", "guardian_email": "suresh@example.com"},
            {"username": "ananya_9", "email": "ananya9@eduflow.com", "roll_number": "STU2026902", "admission_number": "ADM-2026-902", "grade_level": "9", "section": Section.SECTION_D, "first_name": "Ananya", "last_name": "Verma", "dob": date(2011, 11, 22), "gender": Gender.FEMALE, "phone": "9876543240", "address": "Vasant Vihar, New Delhi", "guardian_name": "Meena Verma", "guardian_relation": "Mother", "guardian_phone": "9876543241", "guardian_email": "meena@example.com"},
            # Class 10
            {"username": "rahul_sharma", "email": "rahul@eduflow.com", "roll_number": "STU2026001", "admission_number": "ADM-2026-001", "grade_level": "10", "section": Section.SECTION_C, "first_name": "Rahul", "last_name": "Sharma", "dob": date(2010, 8, 15), "gender": Gender.MALE, "phone": "9876543250", "address": "Sector 4, R.K. Puram, New Delhi", "guardian_name": "Suresh Sharma", "guardian_relation": "Father", "guardian_phone": "9876543251", "guardian_email": "suresh@example.com"},
            {"username": "ananya_verma", "email": "ananya@eduflow.com", "roll_number": "STU2026002", "admission_number": "ADM-2026-002", "grade_level": "10", "section": Section.SECTION_D, "first_name": "Ananya", "last_name": "Verma", "dob": date(2010, 11, 22), "gender": Gender.FEMALE, "phone": "9876543260", "address": "Vasant Vihar, New Delhi", "guardian_name": "Meena Verma", "guardian_relation": "Mother", "guardian_phone": "9876543261", "guardian_email": "meena@example.com"},
        ]

        students = []
        for s in students_data:
            u = get_or_create_user(s["username"], s["email"], "password123", Role.STUDENT)
            student = Student.query.filter_by(user_id=u.id).first()
            if not student:
                student = Student(user_id=u.id, roll_number=s["roll_number"], admission_number=s["admission_number"], admission_date=date(2026, 4, 1), grade_level=s["grade_level"], section=s["section"], first_name=s["first_name"], last_name=s["last_name"], date_of_birth=s["dob"], gender=s["gender"], phone=s["phone"], address=s["address"], guardian_name=s["guardian_name"], guardian_relation=s["guardian_relation"], guardian_phone=s["guardian_phone"], guardian_email=s["guardian_email"])
                db.session.add(student)
                db.session.flush()
            students.append(student)
        print("[✓] Students seeded - 6 Students (Class 8,9,10)")

        # ---------------------------------------------------------
        # 6. ENROLLMENTS - Student ko sirf apni class ke subjects me enroll karo
        # ---------------------------------------------------------
        for student in students:
            for course in courses.values():
                if course.grade_level == student.grade_level:
                    if not Enrollment.query.filter_by(student_id=student.id, course_id=course.id).first():
                        db.session.add(Enrollment(student_id=student.id, course_id=course.id, status=EnrollmentStatus.ENROLLED))
        db.session.flush()
        print("[✓] Course enrollments seeded")

        # ---------------------------------------------------------
        # 7. TIMETABLE - Har class ke liye alag
        # ---------------------------------------------------------
        if TimetableSlot.query.count() == 0:
            slots = [
                # Class 8 - Monday
                TimetableSlot(course_id=courses["MATH-8"].id, day_of_week=DayOfWeek.MONDAY, start_time=time(9, 0), end_time=time(10, 0), room_number="Room 101", teacher_name="Rajesh Yadav"),
                TimetableSlot(course_id=courses["SCI-8"].id, day_of_week=DayOfWeek.MONDAY, start_time=time(10, 15), end_time=time(11, 15), room_number="Room 101", teacher_name="Dr. Asang"),
                TimetableSlot(course_id=courses["ENG-8"].id, day_of_week=DayOfWeek.TUESDAY, start_time=time(9, 0), end_time=time(10, 0), room_number="Room 101", teacher_name="Kashis Rawat"),
                TimetableSlot(course_id=courses["SST-8"].id, day_of_week=DayOfWeek.TUESDAY, start_time=time(10, 15), end_time=time(11, 15), room_number="Room 101", teacher_name="Mohit Singh"),
                TimetableSlot(course_id=courses["CS-8"].id, day_of_week=DayOfWeek.WEDNESDAY, start_time=time(11, 30), end_time=time(12, 30), room_number="Lab 1", teacher_name="Rajesh Yadav"),
                # Class 9 - Monday/Tuesday
                TimetableSlot(course_id=courses["MATH-9"].id, day_of_week=DayOfWeek.MONDAY, start_time=time(9, 0), end_time=time(10, 0), room_number="Room 201", teacher_name="Roshan Roy"),
                TimetableSlot(course_id=courses["SCI-9"].id, day_of_week=DayOfWeek.MONDAY, start_time=time(10, 15), end_time=time(11, 15), room_number="Room 201", teacher_name="Dr. Asang"),
                TimetableSlot(course_id=courses["ENG-9"].id, day_of_week=DayOfWeek.TUESDAY, start_time=time(9, 0), end_time=time(10, 0), room_number="Room 201", teacher_name="Kashis Rawat"),
                TimetableSlot(course_id=courses["SST-9"].id, day_of_week=DayOfWeek.TUESDAY, start_time=time(10, 15), end_time=time(11, 15), room_number="Room 201", teacher_name="Mohit Singh"),
                TimetableSlot(course_id=courses["CS-9"].id, day_of_week=DayOfWeek.WEDNESDAY, start_time=time(11, 30), end_time=time(12, 30), room_number="Lab 1", teacher_name="Rajesh Yadav"),
                # Class 10 - Monday to Saturday
                TimetableSlot(course_id=courses["MATH-10"].id, day_of_week=DayOfWeek.MONDAY, start_time=time(9, 0), end_time=time(10, 0), room_number="Room 301", teacher_name="Roshan Roy"),
                TimetableSlot(course_id=courses["SCI-10"].id, day_of_week=DayOfWeek.MONDAY, start_time=time(10, 15), end_time=time(11, 15), room_number="Room 301", teacher_name="Dr. Asang"),
                TimetableSlot(course_id=courses["ENG-10"].id, day_of_week=DayOfWeek.TUESDAY, start_time=time(9, 0), end_time=time(10, 0), room_number="Room 301", teacher_name="Kashis Rawat"),
                TimetableSlot(course_id=courses["SST-10"].id, day_of_week=DayOfWeek.WEDNESDAY, start_time=time(9, 0), end_time=time(10, 0), room_number="Room 301", teacher_name="Mohit Singh"),
                TimetableSlot(course_id=courses["CS-10"].id, day_of_week=DayOfWeek.THURSDAY, start_time=time(9, 0), end_time=time(10, 0), room_number="Lab 2", teacher_name="Rajesh Yadav"),
            ]
            db.session.add_all(slots)
            print("[✓] Timetable slots seeded")

        # ---------------------------------------------------------
        # 8. ATTENDANCE, GRADES & FEES (Rahul Class 10 ke liye example)
        # ---------------------------------------------------------
        rahul = [s for s in students if s.roll_number == "STU2026001"][0]
        today = date.today()
        if AttendanceRecord.query.filter_by(student_id=rahul.id).count() == 0:
            db.session.add_all([
                AttendanceRecord(student_id=rahul.id, course_id=courses["MATH-10"].id, date=today - timedelta(days=3), status=AttendanceStatus.PRESENT, marked_by_id=admin.id),
                AttendanceRecord(student_id=rahul.id, course_id=courses["SCI-10"].id, date=today - timedelta(days=2), status=AttendanceStatus.PRESENT, marked_by_id=admin.id),
                AttendanceRecord(student_id=rahul.id, course_id=courses["ENG-10"].id, date=today - timedelta(days=1), status=AttendanceStatus.LATE, remarks="Bus delayed", marked_by_id=admin.id),
                AttendanceRecord(student_id=rahul.id, course_id=courses["MATH-10"].id, date=today, status=AttendanceStatus.PRESENT, marked_by_id=admin.id),
            ])

        if GradeRecord.query.filter_by(student_id=rahul.id).count() == 0:
            db.session.add_all([
                GradeRecord(student_id=rahul.id, course_id=courses["MATH-10"].id, term="Term 1 2026", assessment_type=AssessmentType.MIDTERM, marks_obtained=92, max_marks=100, graded_by_id=admin.id),
                GradeRecord(student_id=rahul.id, course_id=courses["SCI-10"].id, term="Term 1 2026", assessment_type=AssessmentType.MIDTERM, marks_obtained=85, max_marks=100, graded_by_id=admin.id),
                GradeRecord(student_id=rahul.id, course_id=courses["SST-10"].id, term="Term 1 2026", assessment_type=AssessmentType.MIDTERM, marks_obtained=78, max_marks=100, graded_by_id=admin.id),
            ])

        if FeeStructure.query.count() == 0:
            db.session.add_all([
                FeeStructure(name="Class 8 - Term 1 Fee", grade_level="Grade 8", academic_session="2026-27", amount=14500.0, frequency="Term-wise"),
                FeeStructure(name="Class 9 - Term 1 Fee", grade_level="Grade 9", academic_session="2026-27", amount=16500.0, frequency="Term-wise"),
                FeeStructure(name="Class 10 - Term 1 Fee", grade_level="Grade 10", academic_session="2026-27", amount=18500.0, frequency="Term-wise"),
                FeeStructure(name="Annual Library & Sports Fee", grade_level="Grade 10", academic_session="2026-27", amount=4500.0, frequency="Annual"),
            ])

        if not StudentFee.query.filter_by(invoice_number="INV-2026-001").first():
            inv1 = StudentFee(student_id=rahul.id, invoice_number="INV-2026-001", title="Class 10 - Term 1 Fee", academic_term="2026-27", amount_due=18500.0, amount_paid=18500.0, due_date=today - timedelta(days=15), paid_date=today - timedelta(days=17), payment_method="UPI", status=FeeStatus.PAID)
            inv2 = StudentFee(student_id=rahul.id, invoice_number="INV-2026-002", title="Annual Library & Sports Fee", academic_term="2026-27", amount_due=4500.0, amount_paid=0.0, due_date=today + timedelta(days=10), status=FeeStatus.PENDING)
            db.session.add_all([inv1, inv2])
        print("[✓] Attendance, Grades & Fee Invoices seeded")

        # ---------------------------------------------------------
        # 9. ASSIGNMENTS, LEAVE, NOTICES
        # ---------------------------------------------------------
        if Assignment.query.count() == 0:
            now_naive = datetime.now(UTC).replace(tzinfo=None)
            db.session.add_all([
                Assignment(course_id=courses["MATH-8"].id, title="Class 8 - Linear Equations Worksheet", description="Solve exercises 1 to 10 from Chapter 2.", due_date=now_naive + timedelta(days=5), max_marks=25.0),
                Assignment(course_id=courses["SCI-9"].id, title="Class 9 - Atoms & Molecules Project", description="Make a chart of atomic structure.", due_date=now_naive + timedelta(days=4), max_marks=25.0),
                Assignment(course_id=courses["CS-10"].id, title="Class 10 - Python Programs", description="Write 5 Python programs - if-else, loops.", due_date=now_naive + timedelta(days=5), max_marks=50.0),
                Assignment(course_id=courses["MATH-10"].id, title="Class 10 - Trigonometry Worksheet", description="Solve exercises 1 to 10 from Chapter 8.", due_date=now_naive + timedelta(days=3), max_marks=25.0),
            ])

        if LeaveRequest.query.filter_by(student_id=rahul.id).count() == 0:
            db.session.add(LeaveRequest(student_id=rahul.id, leave_type=LeaveType.FAMILY, start_date=today + timedelta(days=4), end_date=today + timedelta(days=5), reason="Attending a family wedding out of station.", status=LeaveStatus.PENDING))

        if Notice.query.count() == 0:
            db.session.add_all([
                Notice(title="Class 8,9,10 - Term 1 Examination Timetable Published", content="All Grade 8,9,10 students are advised to check their weekly timetable and ensure 75% minimum attendance before hall tickets are issued.", category=NoticeCategory.EXAM, is_pinned=True, posted_by_id=admin.id),
                Notice(title="Annual Tech & Science Fair Registrations Open", content="Submit your project proposals to the Computer Science or Applied Sciences department by Friday.", category=NoticeCategory.EVENT, is_pinned=False, posted_by_id=admin.id),
            ])

        if Notification.query.filter_by(user_id=rahul.user_id).count() == 0:
            db.session.add_all([
                Notification(user_id=rahul.user_id, title="New Assignment Posted in CS-10", message="Dr. Rajesh Yadav posted 'Python Programs'.", link="/students/me/assignments"),
                Notification(user_id=rahul.user_id, title="Fee Invoice INV-2026-002 Issued", message="Annual Library & Sports Fee of ₹4,500.00 is due soon.", link=f"/students/{rahul.id}/fees"),
            ])

        if AuditLog.query.count() == 0:
            db.session.add(AuditLog(actor_id=admin.id, action="SYSTEM_SEEDED", target="EduFlow Database", details="Populated Class 8,9,10 departments, faculty, courses, and students."))

        db.session.commit()
        print("\n✅ All EduFlow data seeded successfully!")
        print("-----------------------------------------")
        print(f"Admin Login   : {admin.email} / admin@123")
        print("Teacher Login : rajeshyadav055@gmail.com / Teacher@123")
        print("Student Class 8  : aarav8@eduflow.com / password123")
        print("Student Class 9  : rahul9@eduflow.com / password123")
        print("Student Class 10 : rahul@eduflow.com / password123")
        print("-----------------------------------------")

if __name__ == "__main__":
    seed_all()