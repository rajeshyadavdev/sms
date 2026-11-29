from datetime import UTC, date, datetime, timedelta

from sqlalchemy import select

from app.auth.models import Role, Status, User
from app.course.models import Course
from app.extensions import db
from app.student.models import AssignmentSubmission, Student
from app.student.services import Assignment, StudentService
from app.teacher.models import Teacher


# ---------------------------------------------------------------------------
# 1. FACULTY PROFILE & COURSES TESTS (/teachers/me, /teachers/me/courses)
# ---------------------------------------------------------------------------
def test_teacher_profile_and_courses_access(client, auth):
    # Anonymous user redirects to login
    res_anon = client.get("/teachers/me", follow_redirects=False)
    assert res_anon.status_code == 302
    assert "/auth/login" in res_anon.headers["Location"]

    # Student gets 403 Forbidden
    auth.login("student_test", "student123")
    assert client.get("/teachers/me").status_code == 403
    assert client.get("/teachers/me/courses").status_code == 403
    auth.logout()

    # Admin without teacher_profile gets redirected with warning on /me
    auth.login("admin_test", "admin123")
    res_admin = client.get("/teachers/me", follow_redirects=True)
    assert b"No faculty profile is linked to your account yet." in res_admin.data
    auth.logout()

    # Teacher views profile and assigned CS-101 course
    auth.login("teacher_test", "teacher123")
    res_prof = client.get("/teachers/me")
    assert res_prof.status_code == 200
    assert b"EMP-T01" in res_prof.data

    res_courses = client.get("/teachers/me/courses")
    assert res_courses.status_code == 200
    assert b"CS-101" in res_courses.data


# ---------------------------------------------------------------------------
# 2. COURSE ROSTER TESTS (/teachers/courses/<int:course_id>/students)
# ---------------------------------------------------------------------------
def test_course_roster_permissions_and_data(client, auth, app):
    with app.app_context():
        student = db.session.scalar(
            select(Student).where(Student.roll_number == "STU-T01")
        )
        course = db.session.scalar(select(Course).where(Course.code == "CS-101"))
        StudentService.enroll_student_in_course(student, course.id)
        course_id = course.id

        # Create a second teacher who is NOT assigned to CS-101
        other_t_user = User(
            username="other_teacher",
            email="other_t@example.com",
            role=Role.TEACHER,
            status=Status.ACTIVE,
        )
        other_t_user.set_password("teacher123")
        db.session.add(other_t_user)
        db.session.flush()
        db.session.add(
            Teacher(
                user_id=other_t_user.id,
                employee_id="EMP-T02",
                first_name="Other",
                last_name="Teacher",
                department="ECE",
            )
        )
        db.session.commit()

    # Student gets 403
    auth.login("student_test", "student123")
    assert client.get(f"/teachers/courses/{course_id}/students").status_code == 403
    auth.logout()

    # Unassigned teacher gets 403
    auth.login("other_teacher", "teacher123")
    assert client.get(f"/teachers/courses/{course_id}/students").status_code == 403
    auth.logout()

    # Assigned teacher sees enrolled student STU-T01
    auth.login("teacher_test", "teacher123")
    res = client.get(f"/teachers/courses/{course_id}/students")
    assert res.status_code == 200
    assert b"STU-T01" in res.data

    # Missing course returns 404
    assert client.get("/teachers/courses/99999/students").status_code == 404


# ---------------------------------------------------------------------------
# 3. BULK COURSE ATTENDANCE TESTS (/teachers/courses/<int:course_id>/attendance)
# ---------------------------------------------------------------------------
def test_bulk_course_attendance_sheet_and_save(client, auth, app):
    with app.app_context():
        student = db.session.scalar(
            select(Student).where(Student.roll_number == "STU-T01")
        )
        course = db.session.scalar(select(Course).where(Course.code == "CS-101"))
        StudentService.enroll_student_in_course(student, course.id)
        student_id = student.id
        course_id = course.id

    # Student gets 403
    auth.login("student_test", "student123")
    assert client.get(f"/teachers/courses/{course_id}/attendance").status_code == 403
    auth.logout()

    auth.login("teacher_test", "teacher123")
    today_str = date.today().isoformat()

    # GET attendance sheet
    res_get = client.get(f"/teachers/courses/{course_id}/attendance?date={today_str}")
    assert res_get.status_code == 200
    assert b"STU-T01" in res_get.data

    # POST bulk attendance
    res_post = client.post(
        f"/teachers/courses/{course_id}/attendance",
        data={
            "attendance_date": today_str,
            f"status_{student_id}": "PRESENT",
            f"remarks_{student_id}": "Present in class",
        },
        follow_redirects=True,
    )
    assert res_post.status_code == 200
    assert b"Saved attendance for CS-101" in res_post.data

    # Missing course returns 404
    assert client.get("/teachers/courses/99999/attendance").status_code == 404


# ---------------------------------------------------------------------------
# 4. COURSE ASSIGNMENTS TESTS (/teachers/courses/<int:course_id>/assignments)
# ---------------------------------------------------------------------------
def test_course_assignments_list_and_create(client, auth, app):
    with app.app_context():
        student = db.session.scalar(
            select(Student).where(Student.roll_number == "STU-T01")
        )
        course = db.session.scalar(select(Course).where(Course.code == "CS-101"))
        StudentService.enroll_student_in_course(student, course.id)
        course_id = course.id

    # Student gets 403
    auth.login("student_test", "student123")
    assert client.get(f"/teachers/courses/{course_id}/assignments").status_code == 403
    auth.logout()

    auth.login("teacher_test", "teacher123")

    # GET assignments page
    res_get = client.get(f"/teachers/courses/{course_id}/assignments")
    assert res_get.status_code == 200
    assert b"CS-101" in res_get.data

    # POST create new assignment
    due_dt = (datetime.now(UTC).replace(tzinfo=None) + timedelta(days=7)).strftime(
        "%Y-%m-%dT%H:%M"
    )
    res_post = client.post(
        f"/teachers/courses/{course_id}/assignments",
        data={
            "title": "Binary Trees Project",
            "description": "Implement BST traversals.",
            "due_date": due_dt,
            "max_marks": 100,
        },
        follow_redirects=True,
    )
    assert res_post.status_code == 200
    assert (
        b"Assignment &#39;Binary Trees Project&#39; posted!" in res_post.data
        or b"Binary Trees Project" in res_post.data
    )

    # Missing course returns 404
    assert client.get("/teachers/courses/99999/assignments").status_code == 404


# ---------------------------------------------------------------------------
# 5. VIEW & GRADE SUBMISSIONS TESTS (/assignments/<id>/submissions, /grade)
# ---------------------------------------------------------------------------
def test_view_and_grade_student_submissions(client, auth, app):
    with app.app_context():
        student = db.session.scalar(
            select(Student).where(Student.roll_number == "STU-T01")
        )
        course = db.session.scalar(select(Course).where(Course.code == "CS-101"))
        StudentService.enroll_student_in_course(student, course.id)

        assignment = Assignment(
            course_id=course.id,
            title="Sorting Algorithms Lab",
            description="Compare QuickSort and MergeSort.",
            due_date=datetime.now(UTC).replace(tzinfo=None) + timedelta(days=3),
            max_marks=50,
        )
        db.session.add(assignment)
        db.session.flush()

        submission = AssignmentSubmission(
            assignment_id=assignment.id,
            student_id=student.id,
            submission_text="Completed sorting analysis.",
        )
        db.session.add(submission)
        db.session.commit()

        assignment_id = assignment.id
        submission_id = submission.id

    # Student gets 403
    auth.login("student_test", "student123")
    assert (
        client.get(f"/teachers/assignments/{assignment_id}/submissions").status_code
        == 403
    )
    assert (
        client.post(
            f"/teachers/submissions/{submission_id}/grade", data={"marks_awarded": 45}
        ).status_code
        == 403
    )
    auth.logout()

    auth.login("teacher_test", "teacher123")

    # 1. View submissions list
    res_list = client.get(f"/teachers/assignments/{assignment_id}/submissions")
    assert res_list.status_code == 200
    assert b"STU-T01" in res_list.data

    # 2. Grade submission
    res_grade = client.post(
        f"/teachers/submissions/{submission_id}/grade",
        data={
            "marks_awarded": 46,
            "teacher_feedback": "Well-structured benchmark analysis!",
        },
        follow_redirects=True,
    )
    assert res_grade.status_code == 200
    assert b"(46.0/50.0)" in res_grade.data or b"(46/50)" in res_grade.data

    with app.app_context():
        graded = db.session.get(AssignmentSubmission, submission_id)
        assert graded.marks_awarded == 46.0
        assert graded.teacher_feedback == "Well-structured benchmark analysis!"

    # 3. 404 on missing assignment or submission
    assert client.get("/teachers/assignments/99999/submissions").status_code == 404
    assert (
        client.post(
            "/teachers/submissions/99999/grade", data={"marks_awarded": 10}
        ).status_code
        == 404
    )
