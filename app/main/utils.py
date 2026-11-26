from app.course.models import Enrollment, EnrollmentStatus
from app.extensions import db
from app.main.models import Notification


def notify_user(user_id, title, message, link=None):
    """Queue a notification for a single user (committed with the caller's transaction)."""
    if not user_id:
        return
    db.session.add(
        Notification(
            user_id=user_id,
            title=title[:120],
            message=message[:255],
            link=link,
            is_read=False,
        )
    )


def notify_course_students(course_id, title, message, link=None):
    """Queue a notification for every actively enrolled student in a course."""
    enrollments = Enrollment.query.filter_by(
        course_id=course_id,
        status=EnrollmentStatus.ENROLLED,
    ).all()

    for enr in enrollments:
        if enr.student and enr.student.user_id:
            notify_user(enr.student.user_id, title, message, link=link)
