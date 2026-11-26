import io
from datetime import date, datetime, timedelta, timezone

import pytest

from app.course.models import Course
from app.main.models import Notification
from app.student.models import Assignment, AttendanceRecord, Student


@pytest.mark.parametrize(
    "url",
    [
        "/",
        "/courses",
        "/notices",
        "/notifications",
        "/me",
        "/admin/dashboard",
        "/admin/dashboard/stats",
        "/admin/users",
        "/admin/departments",
        "/admin/fees/structures",
        "/admin/audit-logs",
        "/teachers/me/courses",
        "/teachers/courses/1/students",
        "/teachers/courses/1/attendance",
        "/teachers/courses/1/assignments",
        "/students/",
        "/students/bulk",
        "/students/bulk/sample-csv",
        "/students/1",
        "/students/1/edit",
        "/students/1/guardians",
        "/students/1/courses",
        "/students/1/attendance",
        "/students/1/grades",
        "/students/1/marks",
        "/students/1/transcript",
        "/students/1/fees",
    ],
)
def test_admin_can_load_all_get_pages_without_500(client, auth, url):
    auth.login("admin_test", "admin123")
    res = client.get(url)
    assert res.status_code == 200, f"Route {url} failed with status {res.status_code}"


@pytest.mark.parametrize(
    "url",
    [
        "/students/me",
        "/students/me/timetable",
        "/students/me/assignments",
        "/students/me/leave-requests",
    ],
)
def test_student_can_load_all_self_service_pages(client, auth, url):
    auth.login("student_test", "student123")
    res = client.get(url)
    assert res.status_code == 200, f"Student route {url} failed with status {res.status_code}"


def test_bulk_csv_import_and_teacher_attendance_grading(client, auth, app):
    # 1. Admin uploads a 1-row CSV
    auth.login("admin_test", "admin123")
    csv_content = (
        "username,email,password,roll_number,admission_number,admission_date,grade_level,section,"
        "first_name,last_name,date_of_birth,gender,phone,address,guardian_name,guardian_relation,guardian_phone,guardian_email\n"
        "csv_user,csv@test.com,Pass@123,STU-CSV-01,ADM-CSV-01,2026-04-01,Grade 10,A,"
        "Kabir,Das,2010-03-10,MALE,9811100001,Delhi,Raj Das,Father,9811100002,raj@test.com\n"
    )
    res = client.post(
        "/students/bulk",
        data={"csv_file": (io.BytesIO(csv_content.encode("utf-8")), "students.csv")},
        content_type="multipart/form-data",
        follow_redirects=True,
    )
    assert res.status_code == 200
    assert b"Successfully enrolled 1 student" in res.data
    auth.logout()

    with app.app_context():
        student = Student.query.filter_by(roll_number="STU-T01").first()
        course = Course.query.filter_by(code="CS-101").first()
        sid, cid = student.id, course.id

    # 2. Student enrolls & submits an assignment
    auth.login("student_test", "student123")
    client.post(f"/students/{sid}/courses", data={"course_id": cid})
    auth.logout()

    auth.login("teacher_test", "teacher123")
    due = (datetime.now(timezone.utc) + timedelta(days=2)).strftime("%Y-%m-%dT%H:%M")
    client.post(
        f"/teachers/courses/{cid}/assignments",
        data={"title": "Quiz 1", "due_date": due, "max_marks": 20},
    )

    with app.app_context():
        assign_id = Assignment.query.filter_by(title="Quiz 1").first().id
    auth.logout()

    auth.login("student_test", "student123")
    res = client.post(
        f"/students/assignments/{assign_id}/submit",
        data={"submission_text": "My completed solution"},
        follow_redirects=True,
    )
    assert res.status_code == 200
    auth.logout()

    # 3. Teacher marks bulk attendance and grades the submission
    auth.login("teacher_test", "teacher123")
    res = client.post(
        f"/teachers/courses/{cid}/attendance",
        data={"attendance_date": date.today().isoformat(), f"status_{sid}": "PRESENT"},
        follow_redirects=True,
    )
    assert res.status_code == 200

    with app.app_context():
        assert AttendanceRecord.query.filter_by(student_id=sid, course_id=cid).count() == 1
