from datetime import date, datetime, time, timedelta, timezone

from app import create_app
from app.admin.models import AuditLog, Department, FeeStructure
from app.auth.models import AccountStatus, User, UserRole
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
    Student,
    StudentFee,
    TimetableSlot,
)
from app.teacher.models import Teacher

app = create_app()


def get_or_create_user(username, email, password, role, status=AccountStatus.ACTIVE):
    user = User.query.filter_by(email=email).first()
    if not user:
        user = User(username=username, email=email, role=role, account_status=status)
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
        admin_email = app.config.get("ADMIN_EMAIL") or "admin@eduflow.com"
        admin = get_or_create_user("admin", admin_email, "admin123", UserRole.ADMIN)
        print(f"[✓] Admin ready: {admin.email} / admin123")

        # ---------------------------------------------------------
        # 2. DEPARTMENTS
        # ---------------------------------------------------------
        departments_data = [
            (
                "CSE",
                "Computer Science & IT",
                "Dr. Rajeshwari Iyer",
                "Software engineering, AI, and computing fundamentals.",
            ),
            (
                "MATH",
                "Mathematics",
                "Dr. Arvind Kulkarni",
                "Pure and applied mathematics.",
            ),
            (
                "SCI",
                "Applied Sciences",
                "Prof. Meenakshi Nair",
                "Physics, Chemistry, and Laboratory Sciences.",
            ),
            (
                "ENG",
                "English & Humanities",
                "Mrs. Kavita Deshmukh",
                "Literature, communication, and social studies.",
            ),
        ]
        for code, name, hod, desc in departments_data:
            if not Department.query.filter_by(code=code).first():
                db.session.add(
                    Department(code=code, name=name, head_of_dept=hod, description=desc)
                )
        db.session.flush()
        print("[✓] Departments seeded")

        # ---------------------------------------------------------
        # 3. TEACHERS / FACULTY
        # ---------------------------------------------------------
        teachers_data = [
            {
                "username": "dr_iyer",
                "email": "iyer@eduflow.com",
                "employee_id": "EMP-2026-001",
                "first_name": "Rajeshwari",
                "last_name": "Iyer",
                "department": "Computer Science & IT",
                "designation": "Head of Department",
                "qualification": "Ph.D. in Computer Science",
                "phone": "9811001101",
            },
            {
                "username": "dr_kulkarni",
                "email": "kulkarni@eduflow.com",
                "employee_id": "EMP-2026-002",
                "first_name": "Arvind",
                "last_name": "Kulkarni",
                "department": "Mathematics",
                "designation": "Senior Professor",
                "qualification": "M.Sc., Ph.D. Mathematics",
                "phone": "9811001102",
            },
            {
                "username": "prof_nair",
                "email": "nair@eduflow.com",
                "employee_id": "EMP-2026-003",
                "first_name": "Meenakshi",
                "last_name": "Nair",
                "department": "Applied Sciences",
                "designation": "Associate Professor",
                "qualification": "M.Sc. Physics",
                "phone": "9811001103",
            },
        ]

        teachers = {}
        for t in teachers_data:
            u = get_or_create_user(
                t["username"], t["email"], "Teacher@123", UserRole.TEACHER
            )
            teacher = Teacher.query.filter_by(user_id=u.id).first()
            if not teacher:
                teacher = Teacher(
                    user_id=u.id,
                    employee_id=t["employee_id"],
                    first_name=t["first_name"],
                    last_name=t["last_name"],
                    department=t["department"],
                    designation=t["designation"],
                    qualification=t["qualification"],
                    phone=t["phone"],
                    joining_date=date(2024, 7, 1),
                )
                db.session.add(teacher)
                db.session.flush()
            teachers[t["employee_id"]] = teacher
        print("[✓] Teachers seeded (Password: Teacher@123)")

        # ---------------------------------------------------------
        # 4. COURSES
        # ---------------------------------------------------------
        courses_data = [
            (
                "CS-101",
                "Python & Data Structures",
                "Core programming concepts, algorithms, and data structures.",
                4,
                "Grade 10",
                teachers["EMP-2026-001"],
            ),
            (
                "MATH-101",
                "Calculus & Linear Algebra",
                "Differential calculus, matrices, and analytical geometry.",
                4,
                "Grade 10",
                teachers["EMP-2026-002"],
            ),
            (
                "PHYS-101",
                "Mechanics & Electromagnetism",
                "Classical mechanics, waves, and circuit fundamentals.",
                3,
                "Grade 10",
                teachers["EMP-2026-003"],
            ),
            (
                "ENG-101",
                "Technical Communication",
                "Academic writing, presentations, and comprehension.",
                2,
                "Grade 10",
                None,
            ),
        ]

        courses = {}
        for code, name, desc, credits, grade, teacher in courses_data:
            course = Course.query.filter_by(code=code).first()
            if not course:
                course = Course(
                    code=code,
                    name=name,
                    description=desc,
                    credits=credits,
                    grade_level=grade,
                    teacher_id=teacher.id if teacher else None,
                    is_active=True,
                )
                db.session.add(course)
                db.session.flush()
            courses[code] = course
        print("[✓] Courses seeded")

        # ---------------------------------------------------------
        # 5. STUDENTS
        # ---------------------------------------------------------
        students_data = [
            {
                "username": "rahul_sharma",
                "email": "rahul@eduflow.com",
                "roll_number": "STU2026001",
                "admission_number": "ADM-2026-001",
                "grade_level": "Grade 10",
                "section": "A",
                "first_name": "Rahul",
                "last_name": "Sharma",
                "dob": date(2010, 8, 15),
                "gender": Gender.MALE,
                "phone": "9876543210",
                "address": "Sector 4, R.K. Puram, New Delhi",
                "guardian_name": "Suresh Sharma",
                "guardian_relation": "Father",
                "guardian_phone": "9876543211",
                "guardian_email": "suresh@example.com",
            },
            {
                "username": "ananya_verma",
                "email": "ananya@eduflow.com",
                "roll_number": "STU2026002",
                "admission_number": "ADM-2026-002",
                "grade_level": "Grade 10",
                "section": "A",
                "first_name": "Ananya",
                "last_name": "Verma",
                "dob": date(2010, 11, 22),
                "gender": Gender.FEMALE,
                "phone": "9876543220",
                "address": "Vasant Vihar, New Delhi",
                "guardian_name": "Meena Verma",
                "guardian_relation": "Mother",
                "guardian_phone": "9876543221",
                "guardian_email": "meena@example.com",
            },
        ]

        students = []
        for s in students_data:
            u = get_or_create_user(
                s["username"], s["email"], "password123", UserRole.STUDENT
            )
            student = Student.query.filter_by(user_id=u.id).first()
            if not student:
                student = Student(
                    user_id=u.id,
                    roll_number=s["roll_number"],
                    admission_number=s["admission_number"],
                    admission_date=date(2026, 4, 1),
                    grade_level=s["grade_level"],
                    section=s["section"],
                    first_name=s["first_name"],
                    last_name=s["last_name"],
                    date_of_birth=s["dob"],
                    gender=s["gender"],
                    phone=s["phone"],
                    address=s["address"],
                    guardian_name=s["guardian_name"],
                    guardian_relation=s["guardian_relation"],
                    guardian_phone=s["guardian_phone"],
                    guardian_email=s["guardian_email"],
                )
                db.session.add(student)
                db.session.flush()
            students.append(student)
        print("[✓] Students seeded (Password: password123)")

        # ---------------------------------------------------------
        # 6. ENROLLMENTS (Enroll all seeded students in all 4 courses)
        # ---------------------------------------------------------
        for student in students:
            for course in courses.values():
                if not Enrollment.query.filter_by(
                    student_id=student.id, course_id=course.id
                ).first():
                    db.session.add(
                        Enrollment(
                            student_id=student.id,
                            course_id=course.id,
                            status=EnrollmentStatus.ENROLLED,
                        )
                    )
        db.session.flush()
        print("[✓] Course enrollments seeded")

        # ---------------------------------------------------------
        # 7. WEEKLY TIMETABLE SLOTS
        # ---------------------------------------------------------
        if TimetableSlot.query.count() == 0:
            slots = [
                TimetableSlot(
                    course_id=courses["CS-101"].id,
                    day_of_week=DayOfWeek.MONDAY,
                    start_time=time(9, 0),
                    end_time=time(10, 0),
                    room_number="Lab 1",
                    teacher_name="Dr. Rajeshwari Iyer",
                ),
                TimetableSlot(
                    course_id=courses["MATH-101"].id,
                    day_of_week=DayOfWeek.MONDAY,
                    start_time=time(10, 15),
                    end_time=time(11, 15),
                    room_number="Room 201",
                    teacher_name="Dr. Arvind Kulkarni",
                ),
                TimetableSlot(
                    course_id=courses["PHYS-101"].id,
                    day_of_week=DayOfWeek.TUESDAY,
                    start_time=time(9, 0),
                    end_time=time(10, 0),
                    room_number="Physics Lab",
                    teacher_name="Prof. Meenakshi Nair",
                ),
                TimetableSlot(
                    course_id=courses["ENG-101"].id,
                    day_of_week=DayOfWeek.WEDNESDAY,
                    start_time=time(11, 30),
                    end_time=time(12, 30),
                    room_number="Room 105",
                    teacher_name="Mrs. Kavita Deshmukh",
                ),
                TimetableSlot(
                    course_id=courses["CS-101"].id,
                    day_of_week=DayOfWeek.THURSDAY,
                    start_time=time(9, 0),
                    end_time=time(10, 0),
                    room_number="Lab 1",
                    teacher_name="Dr. Rajeshwari Iyer",
                ),
                TimetableSlot(
                    course_id=courses["MATH-101"].id,
                    day_of_week=DayOfWeek.THURSDAY,
                    start_time=time(10, 15),
                    end_time=time(11, 15),
                    room_number="Room 201",
                    teacher_name="Dr. Arvind Kulkarni",
                ),
                TimetableSlot(
                    course_id=courses["PHYS-101"].id,
                    day_of_week=DayOfWeek.FRIDAY,
                    start_time=time(9, 0),
                    end_time=time(10, 0),
                    room_number="Room 202",
                    teacher_name="Prof. Meenakshi Nair",
                ),
                TimetableSlot(
                    course_id=courses["CS-101"].id,
                    day_of_week=DayOfWeek.SATURDAY,
                    start_time=time(10, 0),
                    end_time=time(11, 30),
                    room_number="Lab 2",
                    teacher_name="Dr. Rajeshwari Iyer",
                ),
            ]
            db.session.add_all(slots)
            print("[✓] Timetable slots seeded")

        # ---------------------------------------------------------
        # 8. ATTENDANCE, GRADES & FEE INVOICES (For Rahul)
        # ---------------------------------------------------------
        rahul = students[0]
        today = date.today()
        if AttendanceRecord.query.filter_by(student_id=rahul.id).count() == 0:
            db.session.add_all(
                [
                    AttendanceRecord(
                        student_id=rahul.id,
                        course_id=courses["CS-101"].id,
                        date=today - timedelta(days=3),
                        status=AttendanceStatus.PRESENT,
                        marked_by_id=admin.id,
                    ),
                    AttendanceRecord(
                        student_id=rahul.id,
                        course_id=courses["MATH-101"].id,
                        date=today - timedelta(days=2),
                        status=AttendanceStatus.PRESENT,
                        marked_by_id=admin.id,
                    ),
                    AttendanceRecord(
                        student_id=rahul.id,
                        course_id=courses["PHYS-101"].id,
                        date=today - timedelta(days=1),
                        status=AttendanceStatus.LATE,
                        remarks="Bus delayed",
                        marked_by_id=admin.id,
                    ),
                    AttendanceRecord(
                        student_id=rahul.id,
                        course_id=courses["CS-101"].id,
                        date=today,
                        status=AttendanceStatus.PRESENT,
                        marked_by_id=admin.id,
                    ),
                ]
            )

        if GradeRecord.query.filter_by(student_id=rahul.id).count() == 0:
            db.session.add_all(
                [
                    GradeRecord(
                        student_id=rahul.id,
                        course_id=courses["CS-101"].id,
                        term="Term 1 2026",
                        assessment_type=AssessmentType.MIDTERM,
                        marks_obtained=92,
                        max_marks=100,
                        graded_by_id=admin.id,
                    ),
                    GradeRecord(
                        student_id=rahul.id,
                        course_id=courses["MATH-101"].id,
                        term="Term 1 2026",
                        assessment_type=AssessmentType.MIDTERM,
                        marks_obtained=85,
                        max_marks=100,
                        graded_by_id=admin.id,
                    ),
                    GradeRecord(
                        student_id=rahul.id,
                        course_id=courses["PHYS-101"].id,
                        term="Term 1 2026",
                        assessment_type=AssessmentType.MIDTERM,
                        marks_obtained=78,
                        max_marks=100,
                        graded_by_id=admin.id,
                    ),
                ]
            )

        if FeeStructure.query.count() == 0:
            db.session.add_all(
                [
                    FeeStructure(
                        name="Term 1 Tuition & Lab Fee",
                        grade_level="Grade 10",
                        academic_session="2026-27",
                        amount=18500.0,
                        frequency="Term-wise",
                    ),
                    FeeStructure(
                        name="Annual Library & Sports Fee",
                        grade_level="Grade 10",
                        academic_session="2026-27",
                        amount=4500.0,
                        frequency="Annual",
                    ),
                ]
            )

        if not StudentFee.query.filter_by(invoice_number="INV-2026-001").first():
            inv1 = StudentFee(
                student_id=rahul.id,
                invoice_number="INV-2026-001",
                title="Term 1 Tuition & Lab Fee",
                academic_term="2026-27",
                amount_due=18500.0,
                amount_paid=18500.0,
                due_date=today - timedelta(days=15),
                paid_date=today - timedelta(days=17),
                payment_method="UPI",
                status=FeeStatus.PAID,
            )
            inv2 = StudentFee(
                student_id=rahul.id,
                invoice_number="INV-2026-002",
                title="Annual Library & Sports Fee",
                academic_term="2026-27",
                amount_due=4500.0,
                amount_paid=0.0,
                due_date=today + timedelta(days=10),
                status=FeeStatus.PENDING,
            )
            db.session.add_all([inv1, inv2])
        print("[✓] Attendance, Grades & Fee Invoices seeded")

        # ---------------------------------------------------------
        # 9. ASSIGNMENTS, LEAVE REQUESTS, NOTICES & NOTIFICATIONS
        # ---------------------------------------------------------
        if Assignment.query.count() == 0:
            now_naive = datetime.now(timezone.utc).replace(tzinfo=None)
            db.session.add_all(
                [
                    Assignment(
                        course_id=courses["CS-101"].id,
                        title="Binary Search Trees Implementation",
                        description="Implement insert, search, and in-order traversal in Python and upload your .py or .pdf report.",
                        due_date=now_naive + timedelta(days=5),
                        max_marks=50.0,
                    ),
                    Assignment(
                        course_id=courses["MATH-101"].id,
                        title="Matrix Determinants Worksheet",
                        description="Solve exercises 1 to 10 from Chapter 3 and attach scanned solutions.",
                        due_date=now_naive + timedelta(days=3),
                        max_marks=25.0,
                    ),
                ]
            )

        if LeaveRequest.query.filter_by(student_id=rahul.id).count() == 0:
            db.session.add(
                LeaveRequest(
                    student_id=rahul.id,
                    leave_type=LeaveType.FAMILY,
                    start_date=today + timedelta(days=4),
                    end_date=today + timedelta(days=5),
                    reason="Attending a family wedding out of station.",
                    status=LeaveStatus.PENDING,
                )
            )

        if Notice.query.count() == 0:
            db.session.add_all(
                [
                    Notice(
                        title="Term 1 Examination Timetable Published",
                        content="All Grade 10 students are advised to check their weekly timetable and ensure 75% minimum attendance before hall tickets are issued.",
                        category=NoticeCategory.EXAM,
                        is_pinned=True,
                        posted_by_id=admin.id,
                    ),
                    Notice(
                        title="Annual Tech & Science Fair Registrations Open",
                        content="Submit your project proposals to the Computer Science or Applied Sciences department by Friday.",
                        category=NoticeCategory.EVENT,
                        is_pinned=False,
                        posted_by_id=admin.id,
                    ),
                ]
            )

        if Notification.query.filter_by(user_id=rahul.user_id).count() == 0:
            db.session.add_all(
                [
                    Notification(
                        user_id=rahul.user_id,
                        title="New Assignment Posted in CS-101",
                        message="Dr. Rajeshwari Iyer posted 'Binary Search Trees Implementation'.",
                        link="/students/me/assignments",
                    ),
                    Notification(
                        user_id=rahul.user_id,
                        title="Fee Invoice INV-2026-002 Issued",
                        message="Annual Library & Sports Fee of ₹4,500.00 is due soon.",
                        link=f"/students/{rahul.id}/fees",
                    ),
                ]
            )

        if AuditLog.query.count() == 0:
            db.session.add(
                AuditLog(
                    actor_id=admin.id,
                    action="SYSTEM_SEEDED",
                    target="EduFlow Database",
                    details="Populated initial departments, faculty, courses, and students.",
                )
            )

        # FINAL COMMIT - sab kuch ek saath save hoga
        db.session.commit()

        print("\n✅ All EduFlow data seeded successfully!")
        print("-----------------------------------------")
        print(f"Admin Login   : {admin.email} / admin123")
        print("Teacher Login : iyer@eduflow.com / Teacher@123")
        print("Student Login : rahul@eduflow.com / password123")
        print("-----------------------------------------")


if __name__ == "__main__":
    seed_all()
