from sqlalchemy import select

from app.auth.models import User
from app.course.models import Course
from app.extensions import db
from app.main.models import Notice, Notification
from app.teacher.models import Teacher


# ---------------------------------------------------------------------------
# 1. HOME ROUTE TESTS (/)
# ---------------------------------------------------------------------------
def test_home_anonymous_and_authenticated(client, auth):
    # Anonymous user can view home
    res_anon = client.get("/")
    assert res_anon.status_code == 200
    assert b"Campus Overview" in res_anon.data

    # Authenticated student can view home with student_profile loaded
    auth.login("student_test", "student123")
    res_student = client.get("/")
    assert res_student.status_code == 200
    assert b"Campus Overview" in res_student.data


# ---------------------------------------------------------------------------
# 2. COURSE CATALOG TESTS (/courses)
# ---------------------------------------------------------------------------
def test_course_catalog_get_and_search(client):
    # Public access shows seeded CS-101 course
    res = client.get("/courses")
    assert res.status_code == 200
    assert b"CS-101" in res.data

    # Search query filters courses
    res_match = client.get("/courses?q=CS-101")
    assert res_match.status_code == 200
    assert b"CS-101" in res_match.data

    res_empty = client.get("/courses?q=NONEXISTENT-999")
    assert res_empty.status_code == 200
    assert b"CS-101" not in res_empty.data


def test_course_catalog_post_permissions(client, auth):
    payload = {
        "code": "MATH-201",
        "name": "Discrete Mathematics",
        "credits": 4,
        "grade_level": "CLASS_10",
    }

    # Anonymous user gets 403
    res_anon = client.post("/courses", data=payload)
    assert res_anon.status_code == 403

    # Student gets 403
    auth.login("student_test", "student123")
    res_student = client.post("/courses", data=payload)
    assert res_student.status_code == 403
    auth.logout()

    # Teacher gets 403 (admin only)
    auth.login("teacher_test", "teacher123")
    res_teacher = client.post("/courses", data=payload)
    assert res_teacher.status_code == 403


def test_course_catalog_admin_creates_course(client, auth, app):
    with app.app_context():
        teacher = db.session.scalar(select(Teacher))
        teacher_id = teacher.id

    auth.login("admin_test", "admin123")
    res = client.post(
        "/courses",
        data={
            "code": "PHY-101",
            "name": "Applied Physics",
            "credits": 4,
            "grade_level": "CLASS_10",
            "teacher_id": teacher_id,
            "description": "Core physics course",
        },
        follow_redirects=True,
    )
    assert res.status_code == 200
    assert b"Course PHY-101" in res.data

    with app.app_context():
        created = db.session.scalar(select(Course).where(Course.code == "PHY-101"))
        assert created is not None
        assert created.name == "Applied Physics"


# ---------------------------------------------------------------------------
# 3. NOTICES TESTS (/notices, /notices/<id>/delete)
# ---------------------------------------------------------------------------
def test_notices_get_and_post_permissions(client, auth):
    # Anyone can view notices
    res_get = client.get("/notices")
    assert res_get.status_code == 200
    assert b"Campus Notices" in res_get.data

    payload = {
        "title": "Exam Alert",
        "content": "Finals start Monday",
        "category": "GENERAL",
    }

    # Anonymous user gets 403 on POST
    assert client.post("/notices", data=payload).status_code == 403

    # Student gets 403 on POST
    auth.login("student_test", "student123")
    assert client.post("/notices", data=payload).status_code == 403


def test_teacher_creates_and_deletes_notice(client, auth, app):
    auth.login("teacher_test", "teacher123")

    # 1. Create notice
    res_create = client.post(
        "/notices",
        data={
            "title": "Lab Schedule Update",
            "content": "CS lab moved to Friday.",
            "category": "GENERAL",
            "is_pinned": "y",
        },
        follow_redirects=True,
    )
    assert res_create.status_code == 200
    assert b"Notice published to campus board!" in res_create.data
    assert b"Lab Schedule Update" in res_create.data

    with app.app_context():
        notice = db.session.scalar(
            select(Notice).where(Notice.title == "Lab Schedule Update")
        )
        assert notice is not None
        notice_id = notice.id

    # 2. Student cannot delete notice (403)
    auth.logout()
    auth.login("student_test", "student123")
    assert client.post(f"/notices/{notice_id}/delete").status_code == 403
    auth.logout()

    # 3. Admin can delete notice
    auth.login("admin_test", "admin123")
    res_del = client.post(f"/notices/{notice_id}/delete", follow_redirects=True)
    assert res_del.status_code == 200
    assert b"Notice removed." in res_del.data

    # 4. Deleting non-existent notice returns 404
    assert client.post("/notices/99999/delete").status_code == 404


# ---------------------------------------------------------------------------
# 4. NOTIFICATIONS TESTS (/notifications, /mark-read, /<id>/open)
# ---------------------------------------------------------------------------
def test_notifications_require_login(client):
    assert client.get("/notifications", follow_redirects=False).status_code == 302
    assert (
        client.post("/notifications/mark-read", follow_redirects=False).status_code
        == 302
    )
    assert (
        client.get("/notifications/1/open", follow_redirects=False).status_code == 302
    )


def test_notifications_feed_open_and_mark_read(client, auth, app):
    # Seed two notifications for student_test
    with app.app_context():
        student_user = db.session.scalar(
            select(User).where(User.username == "student_test")
        )
        n1 = Notification(
            user_id=student_user.id,
            title="New Course Posted",
            message="Check out CS-101",
            link="/courses",
            is_read=False,
        )
        n2 = Notification(
            user_id=student_user.id,
            title="Welcome",
            message="Welcome to EduFlow",
            link=None,
            is_read=False,
        )
        db.session.add_all([n1, n2])
        db.session.commit()
        n1_id = n1.id

    auth.login("student_test", "student123")

    # 1. View notifications feed
    res_feed = client.get("/notifications")
    assert res_feed.status_code == 200
    assert b"New Course Posted" in res_feed.data

    # 2. Open notification redirects to its target link (/courses) and marks it read
    res_open = client.get(f"/notifications/{n1_id}/open", follow_redirects=False)
    assert res_open.status_code == 302
    assert "/courses" in res_open.headers["Location"]

    with app.app_context():
        updated_n1 = db.session.get(Notification, n1_id)
        assert updated_n1.is_read is True

    # 3. Opening non-existent notification returns 404
    assert client.get("/notifications/99999/open").status_code == 404

    # 4. Mark all remaining notifications as read
    res_mark = client.post("/notifications/mark-read", follow_redirects=True)
    assert res_mark.status_code == 200
    assert b"All notifications marked as read." in res_mark.data
