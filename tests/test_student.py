import io
from datetime import UTC, date, datetime, timedelta

from sqlalchemy import select

from app.auth.models import Role, Status, User
from app.course.models import Course
from app.extensions import db
from app.student.models import Assignment, LeaveRequest, Student, StudentFee
from app.student.services import StudentService


# ---------------------------------------------------------------------------
# 1. MY STUDENT PROFILE TESTS (/students/me)
# ---------------------------------------------------------------------------
def test_get_my_profile_requires_login(client):
    res = client.get("/students/me", follow_redirects=False)
    assert res.status_code == 302
    assert "/auth/login" in res.headers["Location"]


def test_get_my_profile_student_html_and_json(client, auth):
    auth.login("student_test", "student123")

    res_html = client.get("/students/me")
    assert res_html.status_code == 200
    assert b"STU-T01" in res_html.data

    res_json = client.get("/students/me", headers={"Accept": "application/json"})
    assert res_json.status_code == 200
    data = res_json.get_json()
    assert data["roll_number"] == "STU-T01"
    assert data["email"] == "student@test.com"


def test_get_my_profile_redirects_if_no_student_profile(client, auth):
    auth.login("admin_test", "admin123")
    res = client.get("/students/me", follow_redirects=True)
    assert res.status_code == 200
    assert b"No student profile is linked to your account yet." in res.data


# ---------------------------------------------------------------------------
# 2. STUDENT RECORD BY ID TESTS (/students/<int:student_id>)
# ---------------------------------------------------------------------------
def test_get_student_access_control_and_formats(client, auth, app):
    with app.app_context():
        student = db.session.scalar(
            select(Student).where(Student.roll_number == "STU-T01")
        )
        student_id = student.id

        other_user = User(
            username="other_student",
            email="other@test.com",
            role=Role.STUDENT,
            status=Status.ACTIVE,
        )
        other_user.set_password("other123")
        db.session.add(other_user)
        db.session.commit()

    auth.login("student_test", "student123")
    assert client.get(f"/students/{student_id}").status_code == 200

    res_json = client.get(
        f"/students/{student_id}", headers={"Accept": "application/json"}
    )
    assert res_json.status_code == 200
    assert res_json.get_json()["roll_number"] == "STU-T01"
    auth.logout()

    auth.login("other_student", "other123")
    assert client.get(f"/students/{student_id}").status_code == 403
    auth.logout()

    auth.login("teacher_test", "teacher123")
    assert client.get(f"/students/{student_id}").status_code == 200
    auth.logout()

    auth.login("admin_test", "admin123")
    assert client.get(f"/students/{student_id}").status_code == 200
    assert client.get("/students/99999").status_code == 404


# ---------------------------------------------------------------------------
# 3. STUDENTS DIRECTORY & ENROLLMENT TESTS (/students/)
# ---------------------------------------------------------------------------
def test_students_collection_permissions_and_search(client, auth):
    auth.login("student_test", "student123")
    assert client.get("/students/").status_code == 403
    auth.logout()

    auth.login("teacher_test", "teacher123")
    res_dir = client.get("/students/?q=STU-T01")
    assert res_dir.status_code == 200
    assert b"STU-T01" in res_dir.data
    assert client.post("/students/", data={}).status_code == 403


def test_admin_enrolls_new_student(client, auth, app):
    auth.login("admin_test", "admin123")

    res = client.post(
        "/students/",
        data={
            "username": "enrolled_stu",
            "email": "enrolled@test.com",
            "password": "Password123",
            "roll_number": "STU-NEW01",
            "admission_number": "ADM-NEW01",
            "admission_date": "2026-11-29",
            "grade_level": "CLASS_10",
            "section": "SECTION_B",
            "first_name": "Aarav",
            "last_name": "Sharma",
            "date_of_birth": "2011-04-15",
            "gender": "MALE",
            "phone": "9876543211",
            "address": "New Delhi",
            "guardian_name": "Rajesh Sharma",
            "guardian_relation": "FATHER",
            "guardian_phone": "9876543212",
            "guardian_email": "parent@test.com",
        },
        follow_redirects=True,
    )
    assert res.status_code == 200
    assert b"Student Aarav Sharma enrolled successfully!" in res.data


# ---------------------------------------------------------------------------
# 4. UPDATE STUDENT TESTS (/students/<id>/edit & PUT/PATCH /students/<id>)
# ---------------------------------------------------------------------------
def test_update_student_permissions_and_404(client, auth, app):
    with app.app_context():
        student = db.session.scalar(
            select(Student).where(Student.roll_number == "STU-T01")
        )
        student_id = student.id

    auth.login("student_test", "student123")
    assert client.get(f"/students/{student_id}/edit").status_code == 403
    assert (
        client.patch(
            f"/students/{student_id}", json={"section": "SECTION_B"}
        ).status_code
        == 403
    )
    auth.logout()

    auth.login("teacher_test", "teacher123")
    assert client.get(f"/students/{student_id}/edit").status_code == 403
    auth.logout()

    auth.login("admin_test", "admin123")
    assert client.get("/students/99999/edit").status_code == 404
    assert (
        client.put("/students/99999", json={"section": "SECTION_B"}).status_code == 404
    )


def test_admin_updates_student_via_form_and_api(client, auth, app):
    with app.app_context():
        student = db.session.scalar(
            select(Student).where(Student.roll_number == "STU-T01")
        )
        student_id = student.id

    auth.login("admin_test", "admin123")

    res_get = client.get(f"/students/{student_id}/edit")
    assert res_get.status_code == 200
    assert b"STU-T01" in res_get.data

    res_post = client.post(
        f"/students/{student_id}/edit",
        data={
            "username": "student_test",
            "email": "student@test.com",
            "roll_number": "STU-T01",
            "admission_number": "ADM-T01",
            "admission_date": "2026-11-29",
            "grade_level": "CLASS_10",
            "section": "SECTION_B",
            "first_name": "Updated",
            "last_name": "Student",
            "date_of_birth": "2010-05-01",
            "gender": "MALE",
            "phone": "9876543210",
            "address": "RK Puram, New Delhi",
            "guardian_name": "Parent Test",
            "guardian_relation": "FATHER",
            "guardian_phone": "9876543210",
            "guardian_email": "parent@test.com",
        },
        follow_redirects=True,
    )
    assert res_post.status_code == 200
    assert b"Updated record for Updated Student." in res_post.data

    res_patch = client.patch(f"/students/{student_id}", json={"section": "SECTION_C"})
    assert res_patch.status_code == 200
    assert res_patch.get_json()["id"] == student_id


# ---------------------------------------------------------------------------
# 5. DELETE STUDENT TESTS (/students/<id>/delete & DELETE /students/<id>)
# ---------------------------------------------------------------------------
def test_delete_student_permissions_and_flows(client, auth, app):
    with app.app_context():
        student = db.session.scalar(
            select(Student).where(Student.roll_number == "STU-T01")
        )
        student_id = student.id

    auth.login("teacher_test", "teacher123")
    assert client.post(f"/students/{student_id}/delete").status_code == 403
    assert client.delete(f"/students/{student_id}").status_code == 403
    auth.logout()

    auth.login("admin_test", "admin123")
    assert client.post("/students/99999/delete").status_code == 404
    assert client.delete("/students/99999").status_code == 404

    res_del_api = client.delete(f"/students/{student_id}")
    assert res_del_api.status_code == 200
    assert "deleted" in res_del_api.get_json()["message"]

    with app.app_context():
        assert db.session.get(Student, student_id) is None


# ---------------------------------------------------------------------------
# 6. GUARDIAN DETAILS TESTS (/students/<id>/guardians)
# ---------------------------------------------------------------------------
def test_student_guardians_access_and_update(client, auth, app):
    with app.app_context():
        student = db.session.scalar(
            select(Student).where(Student.roll_number == "STU-T01")
        )
        student_id = student.id

    auth.login("teacher_test", "teacher123")
    assert client.get(f"/students/{student_id}/guardians").status_code == 200
    assert client.post(f"/students/{student_id}/guardians", data={}).status_code == 403
    auth.logout()

    auth.login("student_test", "student123")
    res_get = client.get(f"/students/{student_id}/guardians")
    assert res_get.status_code == 200

    res_post = client.post(
        f"/students/{student_id}/guardians",
        data={
            "guardian_name": "Updated Guardian",
            "guardian_relation": "Mother",
            "guardian_phone": "9988776655",
            "guardian_email": "mother@example.com",
        },
        follow_redirects=True,
    )
    assert res_post.status_code == 200
    assert b"Guardian information updated successfully!" in res_post.data
    assert client.get("/students/99999/guardians").status_code == 404


# ---------------------------------------------------------------------------
# 7. BULK CSV EXPORT & IMPORT TESTS (/students/bulk/sample-csv, /students/bulk)
# ---------------------------------------------------------------------------
def test_bulk_csv_permissions_and_download(client, auth):
    auth.login("student_test", "student123")
    assert client.get("/students/bulk/sample-csv").status_code == 403
    assert client.get("/students/bulk").status_code == 403
    auth.logout()

    auth.login("admin_test", "admin123")
    res_csv = client.get("/students/bulk/sample-csv")
    assert res_csv.status_code == 200
    assert "text/csv" in res_csv.content_type
    assert b"STU-T01" in res_csv.data


def test_bulk_create_students_csv_upload(client, auth):
    auth.login("admin_test", "admin123")
    assert client.get("/students/bulk").status_code == 200

    csv_content = (
        "username,email,password,roll_number,admission_number,admission_date,"
        "grade_level,section,first_name,last_name,date_of_birth,gender,"
        "guardian_name,guardian_relation,guardian_phone\n"
        "bulk_stu1,bulk1@test.com,Pass1234,STU-B01,ADM-B01,2026-11-29,"
        "CLASS_10,SECTION_A,Rohan,Verma,2010-08-10,MALE,Suresh Verma,FATHER,9123456780\n"
    )
    data = {"csv_file": (io.BytesIO(csv_content.encode("utf-8")), "students.csv")}
    res = client.post(
        "/students/bulk",
        data=data,
        content_type="multipart/form-data",
        follow_redirects=True,
    )
    assert res.status_code == 200
    assert b"Successfully imported 1 student(s)!" in res.data


# ---------------------------------------------------------------------------
# 8. STUDENT LEAVE REQUESTS TESTS (/students/me/leave-requests, /<id>/cancel)
# ---------------------------------------------------------------------------
def test_student_leave_request_submit_and_cancel(client, auth, app):
    auth.login("admin_test", "admin123")
    res_admin = client.get("/students/me/leave-requests", follow_redirects=True)
    assert b"No student profile is linked to your account." in res_admin.data
    assert client.post("/students/me/leave-requests/1/cancel").status_code == 403
    auth.logout()

    auth.login("student_test", "student123")
    start = (date.today() + timedelta(days=2)).isoformat()
    end = (date.today() + timedelta(days=4)).isoformat()

    res_create = client.post(
        "/students/me/leave-requests",
        data={
            "leave_type": "SICK",
            "start_date": start,
            "end_date": end,
            "reason": "Medical rest",
        },
        follow_redirects=True,
    )
    assert res_create.status_code == 200
    assert b"Leave request submitted! It is now awaiting approval." in res_create.data

    with app.app_context():
        leave = db.session.scalar(
            select(LeaveRequest).where(LeaveRequest.reason == "Medical rest")
        )
        assert leave is not None
        leave_id = leave.id

    assert client.post("/students/me/leave-requests/99999/cancel").status_code == 404
    res_cancel = client.post(
        f"/students/me/leave-requests/{leave_id}/cancel", follow_redirects=True
    )
    assert res_cancel.status_code == 200
    assert b"Pending leave request cancelled." in res_cancel.data


# ---------------------------------------------------------------------------
# 9. STUDENT COURSE ENROLLMENT TESTS (/students/<id>/courses)
# ---------------------------------------------------------------------------
def test_student_course_enrollment_and_permissions(client, auth, app):
    with app.app_context():
        student = db.session.scalar(
            select(Student).where(Student.roll_number == "STU-T01")
        )
        course = db.session.scalar(select(Course).where(Course.code == "CS-101"))
        student_id = student.id
        course_id = course.id

    auth.login("teacher_test", "teacher123")
    assert client.get(f"/students/{student_id}/courses").status_code == 200
    assert (
        client.post(
            f"/students/{student_id}/courses", data={"course_id": course_id}
        ).status_code
        == 403
    )
    auth.logout()

    auth.login("student_test", "student123")
    res_get = client.get(f"/students/{student_id}/courses")
    assert res_get.status_code == 200
    assert b"CS-101" in res_get.data

    res_enroll = client.post(
        f"/students/{student_id}/courses",
        data={"course_id": course_id},
        follow_redirects=True,
    )
    assert res_enroll.status_code == 200
    assert b"CS-101" in res_enroll.data
    assert client.get("/students/99999/courses").status_code == 404


# ---------------------------------------------------------------------------
# 10. DROP STUDENT COURSE TESTS (/students/<id>/courses/<cid>/drop & DELETE)
# ---------------------------------------------------------------------------
def test_drop_student_course_html_and_api(client, auth, app):
    with app.app_context():
        student = db.session.scalar(
            select(Student).where(Student.roll_number == "STU-T01")
        )
        course = db.session.scalar(select(Course).where(Course.code == "CS-101"))
        student_id = student.id
        course_id = course.id
        StudentService.enroll_student_in_course(student, course_id)

    auth.login("teacher_test", "teacher123")
    assert (
        client.post(f"/students/{student_id}/courses/{course_id}/drop").status_code
        == 403
    )
    assert (
        client.delete(f"/students/{student_id}/courses/{course_id}").status_code == 403
    )
    auth.logout()

    auth.login("student_test", "student123")
    res_drop = client.post(
        f"/students/{student_id}/courses/{course_id}/drop",
        follow_redirects=True,
    )
    assert res_drop.status_code == 200
    assert b"Dropped CS-101" in res_drop.data

    res_not_found = client.delete(f"/students/{student_id}/courses/{course_id}")
    assert res_not_found.status_code == 404


def test_admin_drops_student_course_via_delete_api(client, auth, app):
    with app.app_context():
        student = db.session.scalar(
            select(Student).where(Student.roll_number == "STU-T01")
        )
        course = db.session.scalar(select(Course).where(Course.code == "CS-101"))
        student_id = student.id
        course_id = course.id
        StudentService.enroll_student_in_course(student, course_id)

    auth.login("admin_test", "admin123")
    res = client.delete(f"/students/{student_id}/courses/{course_id}")
    assert res.status_code == 200
    assert "Dropped CS-101" in res.get_json()["message"]


# ---------------------------------------------------------------------------
# 11. WEEKLY TIMETABLE TESTS (/students/me/timetable)
# ---------------------------------------------------------------------------
def test_get_my_timetable(client, auth):
    auth.login("admin_test", "admin123")
    res_admin = client.get("/students/me/timetable", follow_redirects=True)
    assert b"No student profile is linked to your account." in res_admin.data
    auth.logout()

    auth.login("student_test", "student123")
    res_stu = client.get("/students/me/timetable")
    assert res_stu.status_code == 200
    assert b"My Weekly Timetable" in res_stu.data


# ---------------------------------------------------------------------------
# 12. STUDENT ATTENDANCE TESTS (/students/<id>/attendance)
# ---------------------------------------------------------------------------
def test_student_attendance_permissions_and_upsert(client, auth, app):
    with app.app_context():
        student = db.session.scalar(
            select(Student).where(Student.roll_number == "STU-T01")
        )
        course = db.session.scalar(select(Course).where(Course.code == "CS-101"))
        student_id = student.id
        course_id = course.id
        StudentService.enroll_student_in_course(student, course_id)

    auth.login("student_test", "student123")
    assert client.get(f"/students/{student_id}/attendance").status_code == 200
    assert client.post(f"/students/{student_id}/attendance", data={}).status_code == 403
    auth.logout()

    auth.login("teacher_test", "teacher123")
    today_str = date.today().isoformat()
    payload = {
        "course_id": course_id,
        "date": today_str,
        "status": "PRESENT",
        "remarks": "On time",
    }

    res_create = client.post(
        f"/students/{student_id}/attendance",
        data=payload,
        follow_redirects=True,
    )
    assert res_create.status_code == 200
    assert b"Attendance recorded successfully!" in res_create.data

    payload["status"] = "LATE"
    res_update = client.post(
        f"/students/{student_id}/attendance",
        data=payload,
        follow_redirects=True,
    )
    assert res_update.status_code == 200
    assert b"Existing attendance record updated." in res_update.data
    assert client.get("/students/99999/attendance").status_code == 404


# ---------------------------------------------------------------------------
# 13. STUDENT GRADES / MARKS & TRANSCRIPT TESTS (/grades, /marks, /transcript)
# ---------------------------------------------------------------------------
def test_student_grades_marks_and_transcript(client, auth, app):
    with app.app_context():
        student = db.session.scalar(
            select(Student).where(Student.roll_number == "STU-T01")
        )
        course = db.session.scalar(select(Course).where(Course.code == "CS-101"))
        student_id = student.id
        course_id = course.id
        StudentService.enroll_student_in_course(student, course_id)

    auth.login("student_test", "student123")
    assert client.post(f"/students/{student_id}/grades", data={}).status_code == 403
    auth.logout()

    auth.login("teacher_test", "teacher123")
    grade_payload = {
        "course_id": course_id,
        "term": "Midterm 2026",
        "assessment_type": "MIDTERM",
        "marks_obtained": 85,
        "max_marks": 100,
        "remarks": "Strong performance",
    }

    res_grade = client.post(
        f"/students/{student_id}/grades",
        data=grade_payload,
        follow_redirects=True,
    )
    assert res_grade.status_code == 200
    assert b"Grade recorded successfully!" in res_grade.data

    grade_payload["marks_obtained"] = 92
    res_marks = client.post(
        f"/students/{student_id}/marks",
        data=grade_payload,
        follow_redirects=True,
    )
    assert res_marks.status_code == 200
    assert b"Existing grade record updated." in res_marks.data
    auth.logout()

    auth.login("student_test", "student123")
    res_trans = client.get(f"/students/{student_id}/transcript")
    assert res_trans.status_code == 200
    assert b"Academic Transcript" in res_trans.data
    assert b"CS-101" in res_trans.data


# ---------------------------------------------------------------------------
# 14. STUDENT FEES & PAYMENT RECORDING TESTS (/students/<id>/fees, /pay)
# ---------------------------------------------------------------------------
def test_student_fees_permissions_invoice_and_payment(client, auth, app):
    with app.app_context():
        student = db.session.scalar(
            select(Student).where(Student.roll_number == "STU-T01")
        )
        student_id = student.id

    auth.login("teacher_test", "teacher123")
    assert client.get(f"/students/{student_id}/fees").status_code == 403
    assert client.post(f"/students/{student_id}/fees/1/pay").status_code == 403
    auth.logout()

    auth.login("student_test", "student123")
    assert client.get(f"/students/{student_id}/fees").status_code == 200
    assert client.post(f"/students/{student_id}/fees", data={}).status_code == 403
    assert client.post(f"/students/{student_id}/fees/1/pay").status_code == 403
    auth.logout()

    auth.login("admin_test", "admin123")
    due = (date.today() + timedelta(days=15)).isoformat()
    res_inv = client.post(
        f"/students/{student_id}/fees",
        data={
            "invoice_number": "INV-2026-001",
            "title": "Term 1 Tuition Fee",
            "academic_term": "Term 1 2026-27",
            "amount_due": 12500.0,
            "due_date": due,
        },
        follow_redirects=True,
    )
    assert res_inv.status_code == 200
    assert b"Invoice INV-2026-001 created!" in res_inv.data

    with app.app_context():
        invoice = db.session.scalar(
            select(StudentFee).where(StudentFee.invoice_number == "INV-2026-001")
        )
        assert invoice is not None
        fee_id = invoice.id

    res_pay = client.post(
        f"/students/{student_id}/fees/{fee_id}/pay",
        data={"payment_method": "UPI"},
        follow_redirects=True,
    )
    assert res_pay.status_code == 200
    assert b"Payment recorded for invoice INV-2026-001!" in res_pay.data

    assert client.get("/students/99999/fees").status_code == 404
    assert client.post(f"/students/{student_id}/fees/99999/pay").status_code == 404


# ---------------------------------------------------------------------------
# 15. STUDENT ASSIGNMENTS & SUBMISSION TESTS (/me/assignments, /submit)
# ---------------------------------------------------------------------------
def test_student_assignments_and_submission_flows(client, auth, app):
    with app.app_context():
        student = db.session.scalar(
            select(Student).where(Student.roll_number == "STU-T01")
        )
        course = db.session.scalar(select(Course).where(Course.code == "CS-101"))
        StudentService.enroll_student_in_course(student, course.id)

        assignment = Assignment(
            course_id=course.id,
            title="Python Data Structures Lab",
            description="Implement linked list and stack.",
            due_date=datetime.now(UTC).replace(tzinfo=None) + timedelta(days=5),
            max_marks=50,
        )
        db.session.add(assignment)
        db.session.commit()
        assignment_id = assignment.id

    auth.login("admin_test", "admin123")
    res_admin = client.get("/students/me/assignments", follow_redirects=True)
    assert b"No student profile is linked to your account." in res_admin.data

    res_admin_json = client.post(
        f"/students/assignments/{assignment_id}/submit",
        headers={"Accept": "application/json"},
    )
    assert res_admin_json.status_code == 403
    auth.logout()

    auth.login("student_test", "student123")
    res_list = client.get("/students/me/assignments")
    assert res_list.status_code == 200
    assert b"Python Data Structures Lab" in res_list.data

    res_get = client.get(f"/students/assignments/{assignment_id}/submit")
    assert res_get.status_code == 200
    assert b"Python Data Structures Lab" in res_get.data

    res_submit = client.post(
        f"/students/assignments/{assignment_id}/submit",
        data={"submission_text": "Here is my completed Python lab solution."},
        follow_redirects=True,
    )
    assert res_submit.status_code == 200
    assert b"Assignment submitted" in res_submit.data

    res_submit_json = client.post(
        f"/students/assignments/{assignment_id}/submit",
        data={"submission_text": "Updated solution via API."},
        headers={"Accept": "application/json"},
    )
    assert res_submit_json.status_code == 200
    assert (
        f"Assignment {assignment_id} submitted" in res_submit_json.get_json()["message"]
    )

    assert client.get("/students/assignments/99999/submit").status_code == 404
