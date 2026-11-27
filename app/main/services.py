from sqlalchemy.exc import IntegrityError

from app.course.models import Course, Enrollment, EnrollmentStatus
from app.extensions import db
from app.main.models import Notice, NoticeCategory, Notification
from app.main.repositories import NoticeRepository, NotificationRepository
from app.student.models import Student
from app.teacher.models import Teacher


class MainError(Exception):
    def __init__(self, message: str, category: str = "danger"):
        super().__init__(message)
        self.category = category


class NoticeService:
    @staticmethod
    def list_notices(limit=None):
        return NoticeRepository.get_ordered_all(limit=limit)

    @staticmethod
    def create_notice(
        title: str,
        content: str,
        category_name: str,
        is_pinned: bool,
        posted_by_id: int,
    ) -> Notice:
        title = (title or "").strip()
        content = (content or "").strip()
        if not title or not content:
            raise MainError("Notice title and content are required.")

        category = (
            NoticeCategory[category_name]
            if category_name in NoticeCategory.__members__
            else NoticeCategory.GENERAL
        )

        notice = Notice(
            title=title,
            content=content,
            category=category,
            is_pinned=is_pinned,
            posted_by_id=posted_by_id,
        )
        NoticeRepository.add(notice)
        db.session.commit()
        return notice

    @staticmethod
    def delete_notice(notice_id: int) -> None:
        notice = NoticeRepository.get_by_id(notice_id)
        if not notice:
            raise LookupError("Notice not found.")
        NoticeRepository.delete(notice)
        db.session.commit()


class NotificationService:
    @staticmethod
    def notify_user(user_id: int, title: str, message: str, link: str | None) -> None:
        if not user_id:
            return
        NotificationRepository.add(
            Notification(
                user_id=user_id,
                title=title[:120],
                message=message[:255],
                link=link,
                is_read=False,
            )
        )

    @staticmethod
    def notify_course_students(
        course_id: int, title: str, message: str, link: str | None
    ) -> None:
        enrollments = Enrollment.query.filter_by(
            course_id=course_id, status=EnrollmentStatus.ENROLLED
        ).all()
        for enr in enrollments:
            if enr.student and enr.student.user_id:
                NotificationService.notify_user(
                    enr.student.user_id, title, message, link=link
                )

    @staticmethod
    def get_user_feed(user_id: int):
        items = NotificationRepository.get_for_user(user_id)
        unread_count = sum(1 for n in items if not n.is_read)
        return items, unread_count

    @staticmethod
    def mark_all_as_read(user_id: int) -> None:
        NotificationRepository.mark_all_read(user_id)
        db.session.commit()

    @staticmethod
    def open_notification(notif_id: int, user_id: int) -> str:
        notif = NotificationRepository.get_by_id(notif_id)
        if not notif or notif.user_id != user_id:
            raise LookupError("Notification not found.")
        if not notif.is_read:
            notif.is_read = True
            db.session.commit()
        return notif.link or ""


class PortalService:
    @staticmethod
    def _get_enrolled_course_ids(student_profile) -> set[int]:
        if not student_profile:
            return set()
        return {
            e.course_id
            for e in Enrollment.query.filter_by(
                student_id=student_profile.id,
                status=EnrollmentStatus.ENROLLED,
            ).all()
        }

    @staticmethod
    def get_home_data(student_profile=None):
        latest_notices = NoticeRepository.get_ordered_all(limit=4)
        enrolled_ids = PortalService._get_enrolled_course_ids(student_profile)
        stats = {
            "courses": Course.query.filter_by(is_active=True).count(),
            "students": Student.query.count(),
            "teachers": Teacher.query.count(),
            "my_courses": len(enrolled_ids),
        }
        return latest_notices, stats

    @staticmethod
    def get_catalog_data(search_query: str = "", student_profile=None):
        query = Course.query.filter_by(is_active=True)
        if search_query:
            like_term = f"%{search_query}%"
            query = query.filter(
                db.or_(Course.code.ilike(like_term), Course.name.ilike(like_term))
            )

        courses = query.order_by(Course.code.asc()).all()
        teachers = Teacher.query.order_by(Teacher.first_name.asc()).all()
        enrolled_ids = PortalService._get_enrolled_course_ids(student_profile)
        return courses, teachers, enrolled_ids

    @staticmethod
    def create_course(
        code: str,
        name: str,
        credits: int = 3,
        grade_level: str | None = None,
        teacher_id: int | None = None,
        description: str | None = None,
    ) -> Course:
        code = (code or "").strip().upper()
        name = (name or "").strip()
        if not code or not name:
            raise MainError("Course code and name are required.")

        course = Course(
            code=code,
            name=name,
            description=(description or "").strip() or None,
            credits=credits or 3,
            grade_level=(grade_level or "").strip() or None,
            teacher_id=teacher_id or None,
            is_active=True,
        )
        try:
            db.session.add(course)
            db.session.commit()
            return course
        except IntegrityError:
            db.session.rollback()
            raise MainError("A course with that code already exists.")
