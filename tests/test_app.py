from datetime import date, datetime, timedelta, timezone

from app.course.models import Course
from app.extensions import db
from app.main.models import Notification
from app.student.models import (
    Assignment,
    FeeStatus,
    LeaveRequest,
    LeaveStatus,
    Student,
    StudentFee,
)


def test_rbac_blocks_student_from_admin_and_teacher(client, auth):
    auth.login("student_test", "student123")

    assert client.get("/admin/dashboard/stats").status_code == 403
    assert client.get("/teachers/me").status_code == 403

    auth.logout()


def test_course_enrollment_assignment_and_notification_flow(client, auth, app):
    with app.app_context():
        student = Student.query.filter_by(roll_number="STU-T01").first()
        course = Course.query.filter_by(code="CS-101").first()
        sid, cid, s_uid = student.id, course.id, student.user_id

    # 1. Student enrolls in CS-101
    auth.login("student_test", "student123")
    res = client.post(
        f"/students/{sid}/courses",
        data={"course_id": cid},
        follow_redirects=True,
    )
    assert res.status_code == 200
    assert b"CS-101" in res.data
    auth.logout()

    # 2. Teacher posts an assignment -> triggers notification for enrolled student
    auth.login("teacher_test", "teacher123")
    due = (datetime.now(timezone.utc) + timedelta(days=3)).strftime("%Y-%m-%dT%H:%M")
    res = client.post(
        f"/teachers/courses/{cid}/assignments",
        data={
            "title": "Lab 1",
            "description": "Build a stack",
            "due_date": due,
            "max_marks": 50,
        },
        follow_redirects=True,
    )
    assert res.status_code == 200
    assert b"Lab 1" in res.data

    with app.app_context():
        assert Assignment.query.filter_by(title="Lab 1").first() is not None
        notif = Notification.query.filter_by(user_id=s_uid).first()
        assert notif is not None
        assert "CS-101" in notif.title


def test_leave_approval_and_fee_payment_flow(client, auth, app):
    # 1. Student submits a leave request
    auth.login("student_test", "student123")
    start = (date.today() + timedelta(days=2)).isoformat()
    end = (date.today() + timedelta(days=3)).isoformat()

    res = client.post(
        "/students/me/leave-requests",
        data={
            "leave_type": "SICK",
            "start_date": start,
            "end_date": end,
            "reason": "Recovering from seasonal flu.",
        },
        follow_redirects=True,
    )
    assert res.status_code == 200
    assert b"Recovering from seasonal flu" in res.data
    auth.logout()

    with app.app_context():
        leave = LeaveRequest.query.first()
        assert leave is not None
        assert leave.status == LeaveStatus.PENDING
        leave_id = leave.id
        sid = leave.student_id
        student_uid = leave.student.user_id

    # 2. Admin approves leave & issues + settles a fee invoice
    auth.login("admin_test", "admin123")
    res = client.post(
        f"/admin/leaves/{leave_id}/review",
        data={"decision": "APPROVED", "admin_remarks": "Get well soon"},
        follow_redirects=True,
    )
    assert res.status_code == 200

    res = client.post(
        f"/students/{sid}/fees",
        data={
            "invoice_number": "INV-TEST-100",
            "title": "Term 1 Tuition Fee",
            "academic_term": "2026-27",
            "amount_due": 12000,
            "due_date": (date.today() + timedelta(days=10)).isoformat(),
        },
        follow_redirects=True,
    )
    assert res.status_code == 200

    with app.app_context():
        leave = db.session.get(LeaveRequest, leave_id)
        assert leave.status == LeaveStatus.APPROVED

        inv = StudentFee.query.filter_by(invoice_number="INV-TEST-100").first()
        assert inv.status == FeeStatus.PENDING
        fee_id = inv.id

        notifs = Notification.query.filter_by(user_id=student_uid).all()
        assert len(notifs) >= 2

    res = client.post(f"/students/{sid}/fees/{fee_id}/pay", follow_redirects=True)
    assert res.status_code == 200

    with app.app_context():
        inv = db.session.get(StudentFee, fee_id)
        assert inv.status == FeeStatus.PAID
        assert inv.balance_due == 0.0
