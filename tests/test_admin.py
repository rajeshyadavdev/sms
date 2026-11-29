from datetime import date, timedelta
from unittest.mock import patch

from sqlalchemy import select

from app.admin.models import Department, FeeStructure
from app.admin.services import AdminService
from app.auth.models import Role, Status, User
from app.course.models import Course
from app.extensions import db
from app.student.models import LeaveRequest, LeaveStatus, Student


# ---------------------------------------------------------------------------
# 1. ACCESS CONTROL & DASHBOARD TESTS (/admin/dashboard, /admin/dashboard/stats)
# ---------------------------------------------------------------------------
def test_admin_routes_restrict_non_admins(client, auth):
    # Anonymous user redirected to login
    res_anon = client.get("/admin/dashboard", follow_redirects=False)
    assert res_anon.status_code == 302
    assert "/auth/login" in res_anon.headers["Location"]

    # Student gets 403 Forbidden
    auth.login("student_test", "student123")
    assert client.get("/admin/dashboard").status_code == 403
    assert client.get("/admin/users").status_code == 403
    auth.logout()

    # Teacher gets 403 Forbidden
    auth.login("teacher_test", "teacher123")
    assert client.get("/admin/dashboard/stats").status_code == 403


def test_admin_dashboard_stats_loads(client, auth):
    auth.login("admin_test", "admin123")

    res1 = client.get("/admin/dashboard")
    assert res1.status_code == 200
    assert b"Admin Dashboard" in res1.data

    res2 = client.get("/admin/dashboard/stats")
    assert res2.status_code == 200
    assert b"Admin Dashboard" in res2.data


# ---------------------------------------------------------------------------
# 2. LEAVE REQUEST REVIEW TESTS (/admin/leaves/<id>/review)
# ---------------------------------------------------------------------------
def test_review_leave_request_approve_and_404(client, auth, app):
    with app.app_context():
        student = db.session.scalar(select(Student))
        leave = LeaveRequest(
            student_id=student.id,
            start_date=date.today() + timedelta(days=1),
            end_date=date.today() + timedelta(days=2),
            reason="Family function",
            status=LeaveStatus.PENDING,
        )
        db.session.add(leave)
        db.session.commit()
        leave_id = leave.id

    auth.login("admin_test", "admin123")

    # Approve leave request
    res = client.post(
        f"/admin/leaves/{leave_id}/review",
        data={"decision": "APPROVED", "admin_remarks": "Granted"},
        follow_redirects=True,
    )
    assert res.status_code == 200
    assert b"Leave request approved for" in res.data

    # Non-existent leave ID returns 404
    assert client.post("/admin/leaves/99999/review", data={"decision": "APPROVED"}).status_code == 404


# ---------------------------------------------------------------------------
# 3. USER MANAGEMENT TESTS (/admin/users, /admin/users/<id>/update)
# ---------------------------------------------------------------------------
def test_manage_and_update_users(client, auth, app):
    with app.app_context():
        target = db.session.scalar(select(User).where(User.username == "student_test"))
        target_id = target.id

    auth.login("admin_test", "admin123")

    # List & filter users
    res_all = client.get("/admin/users")
    assert res_all.status_code == 200
    assert b"student_test" in res_all.data

    res_filtered = client.get("/admin/users?role=STUDENT")
    assert res_filtered.status_code == 200
    assert b"student_test" in res_filtered.data

    # Update user role/status
    res_upd = client.post(
        f"/admin/users/{target_id}/update",
        data={"role": "STUDENT", "status": "SUSPENDED"},
        follow_redirects=True,
    )
    assert res_upd.status_code == 200
    assert b"Updated student_test" in res_upd.data

    # Non-existent user returns 404
    assert client.post("/admin/users/99999/update", data={"role": "STUDENT"}).status_code == 404


# ---------------------------------------------------------------------------
# 4. DEPARTMENTS CRUD TESTS (/admin/departments, /delete)
# ---------------------------------------------------------------------------
def test_departments_create_list_and_delete(client, auth, app):
    auth.login("admin_test", "admin123")

    # Create department
    res_create = client.post(
        "/admin/departments",
        data={
            "code": "ECE",
            "name": "Electronics",
            "head_of_dept": "Dr. Sharma",
            "description": "Electronics department",
        },
        follow_redirects=True,
    )
    assert res_create.status_code == 200
    assert b"Department &#39;Electronics&#39; added!" in res_create.data or b"Electronics" in res_create.data

    with app.app_context():
        dept = db.session.scalar(select(Department).where(Department.code == "ECE"))
        assert dept is not None
        dept_id = dept.id

    # Delete department
    res_del = client.post(f"/admin/departments/{dept_id}/delete", follow_redirects=True)
    assert res_del.status_code == 200
    assert b"deleted." in res_del.data

    # Delete non-existent department returns 404
    assert client.post("/admin/departments/99999/delete").status_code == 404


# ---------------------------------------------------------------------------
# 5. FEE STRUCTURES CRUD TESTS (/admin/fees/structures, /edit, /delete)
# ---------------------------------------------------------------------------
def test_fee_structures_create_edit_and_delete(client, auth, app):
    auth.login("admin_test", "admin123")

    # 1. Create fee structure
    res_create = client.post(
        "/admin/fees/structures",
        data={
            "name": "Tuition Fee",
            "grade_level": "CLASS_10",
            "amount": "15000",
            "academic_session": "2026-27",
            "frequency": "Term-wise",
        },
        follow_redirects=True,
    )
    assert res_create.status_code == 200
    assert b"Tuition Fee" in res_create.data

    with app.app_context():
        fs = db.session.scalar(select(FeeStructure).where(FeeStructure.name == "Tuition Fee"))
        assert fs is not None
        fs_id = fs.id

    # 2. GET edit page
    res_edit_get = client.get(f"/admin/fees/structures/{fs_id}/edit")
    assert res_edit_get.status_code == 200
    assert b"Edit Fee Structure" in res_edit_get.data

    # 3. POST update fee structure
    res_edit_post = client.post(
        f"/admin/fees/structures/{fs_id}/edit",
        data={
            "name": "Annual Tuition Fee",
            "grade_level": "CLASS_10",
            "amount": "18000",
            "academic_session": "2026-27",
            "frequency": "Annual",
        },
        follow_redirects=True,
    )
    assert res_edit_post.status_code == 200
    assert b"Annual Tuition Fee" in res_edit_post.data

    # 4. Delete fee structure
    res_del = client.post(f"/admin/fees/structures/{fs_id}/delete", follow_redirects=True)
    assert res_del.status_code == 200
    assert b"deleted." in res_del.data

    # 5. 404 on missing fee structure
    assert client.get("/admin/fees/structures/99999/edit").status_code == 404
    assert client.post("/admin/fees/structures/99999/delete").status_code == 404


# ---------------------------------------------------------------------------
# 6. COURSE EDIT TESTS (/admin/courses/<id>/edit)
# ---------------------------------------------------------------------------
def test_admin_edit_course(client, auth, app):
    with app.app_context():
        course = db.session.scalar(select(Course).where(Course.code == "CS-101"))
        course_id = course.id
        teacher_id = course.teacher_id

    auth.login("admin_test", "admin123")

    # GET edit course page
    res_get = client.get(f"/admin/courses/{course_id}/edit")
    assert res_get.status_code == 200
    assert b"Edit Course" in res_get.data

    # POST update course
    res_post = client.post(
        f"/admin/courses/{course_id}/edit",
        data={
            "code": "CS-101",
            "name": "Advanced Computer Science",
            "credits": 5,
            "grade_level": "CLASS_10",
            "teacher_id": teacher_id,
            "description": "Updated syllabus",
            "is_active": "y",
        },
        follow_redirects=True,
    )
    assert res_post.status_code == 200
    assert b"Course CS-101 updated!" in res_post.data

    # 404 on non-existent course
    assert client.get("/admin/courses/99999/edit").status_code == 404

# ---------------------------------------------------------------------------
# 7. COURSE DELETE TESTS (/admin/courses/<id>/delete)
# ---------------------------------------------------------------------------
def test_admin_delete_course(client, auth, app):
    with app.app_context():
        course = db.session.scalar(select(Course).where(Course.code == "CS-101"))
        course_id = course.id

    auth.login("admin_test", "admin123")

    # Delete existing course
    res = client.post(f"/admin/courses/{course_id}/delete", follow_redirects=True)
    assert res.status_code == 200
    assert b"has been deleted." in res.data

    with app.app_context():
        deleted_course = db.session.get(Course, course_id)
        assert deleted_course is None

    # Deleting non-existent course returns 404
    assert client.post("/admin/courses/99999/delete").status_code == 404


# ---------------------------------------------------------------------------
# 8. SYSTEM AUDIT LOGS TESTS (/admin/audit-logs)
# ---------------------------------------------------------------------------
def test_admin_audit_logs_page_and_recording(client, auth):
    auth.login("admin_test", "admin123")

    # Perform an audited admin action (creating a department)
    client.post(
        "/admin/departments",
        data={
            "code": "MECH",
            "name": "Mechanical Engineering",
            "head_of_dept": "Dr. Verma",
            "description": "Core mechanical department",
        },
        follow_redirects=True,
    )

    # View page 1 of audit logs and verify the recorded action appears
    res = client.get("/admin/audit-logs?page=1")
    assert res.status_code == 200
    assert b"System Audit Logs" in res.data
    assert b"MECH" in res.data or b"Mechanical Engineering" in res.data
