from flask import Blueprint, abort, flash, redirect, render_template, request, url_for
from flask_login import current_user, login_required
from sqlalchemy.exc import IntegrityError

from app.course.models import Course, Enrollment, EnrollmentStatus
from app.extensions import db
from app.main.models import Notice, NoticeCategory, Notification
from app.student.models import Student
from app.teacher.models import Teacher

main_bp = Blueprint("main", __name__)


@main_bp.route("/", methods=["GET"])
def home():
    latest_notices = (
        Notice.query.order_by(Notice.is_pinned.desc(), Notice.created_at.desc())
        .limit(4)
        .all()
    )
    active_courses_count = Course.query.filter_by(is_active=True).count()
    students_count = Student.query.count()
    teachers_count = Teacher.query.count()

    enrolled_ids = set()
    if current_user.is_authenticated and current_user.student_profile:
        enrolled_ids = {
            e.course_id
            for e in Enrollment.query.filter_by(
                student_id=current_user.student_profile.id,
                status=EnrollmentStatus.ENROLLED,
            ).all()
        }

    return render_template(
        "index.html",
        notices=latest_notices,
        stats={
            "courses": active_courses_count,
            "students": students_count,
            "teachers": teachers_count,
            "my_courses": len(enrolled_ids),
        },
        title="Campus Overview",
        badge="EduFlow Portal",
        endpoint="/",
    )


@main_bp.route("/courses", methods=["GET", "POST"])
def course_catalog():
    # Admin: Create new course & assign instructor
    if request.method == "POST":
        if not (current_user.is_authenticated and current_user.is_admin):
            abort(403)

        code = (request.form.get("code") or "").strip().upper()
        name = (request.form.get("name") or "").strip()
        description = (request.form.get("description") or "").strip() or None
        grade_level = (request.form.get("grade_level") or "").strip() or None
        teacher_id = request.form.get("teacher_id", type=int) or None
        credits = request.form.get("credits", default=3, type=int)

        if not code or not name:
            flash("Course code and name are required.", "danger")
        else:
            try:
                course = Course(
                    code=code,
                    name=name,
                    description=description,
                    credits=credits,
                    grade_level=grade_level,
                    teacher_id=teacher_id,
                    is_active=True,
                )
                db.session.add(course)
                db.session.commit()
                flash(f"Course {code} — {name} added to catalog!", "success")
                return redirect(url_for("main.course_catalog"))
            except IntegrityError:
                db.session.rollback()
                flash("A course with that code already exists.", "danger")

    q = request.args.get("q", "").strip()
    query = Course.query.filter_by(is_active=True)
    if q:
        like_term = f"%{q}%"
        query = query.filter(
            db.or_(Course.code.ilike(like_term), Course.name.ilike(like_term))
        )

    courses = query.order_by(Course.code.asc()).all()
    teachers = Teacher.query.order_by(Teacher.first_name.asc()).all()

    enrolled_ids = set()
    if current_user.is_authenticated and current_user.student_profile:
        enrolled_ids = {
            e.course_id
            for e in Enrollment.query.filter_by(
                student_id=current_user.student_profile.id,
                status=EnrollmentStatus.ENROLLED,
            ).all()
        }

    return render_template(
        "main/courses.html",
        courses=courses,
        teachers=teachers,
        enrolled_ids=enrolled_ids,
        search_query=q,
        title="Course Catalog",
        badge="Academics",
        endpoint="/courses",
    )


@main_bp.route("/notices", methods=["GET", "POST"])
def notices():
    if request.method == "POST":
        if not (
            current_user.is_authenticated
            and (current_user.is_admin or current_user.is_teacher)
        ):
            abort(403)

        title = (request.form.get("title") or "").strip()
        content = (request.form.get("content") or "").strip()
        category = request.form.get("category", "GENERAL")
        is_pinned = bool(request.form.get("is_pinned"))

        if not title or not content:
            flash("Notice title and content are required.", "danger")
        else:
            notice = Notice(
                title=title,
                content=content,
                category=NoticeCategory[category]
                if category in NoticeCategory.__members__
                else NoticeCategory.GENERAL,
                is_pinned=is_pinned,
                posted_by_id=current_user.id,
            )
            db.session.add(notice)
            db.session.commit()
            flash("Notice published to campus board!", "success")
            return redirect(url_for("main.notices"))

    all_notices = Notice.query.order_by(
        Notice.is_pinned.desc(), Notice.created_at.desc()
    ).all()
    return render_template(
        "main/notices.html",
        notices=all_notices,
        categories=NoticeCategory,
        title="Campus Notices",
        badge="Noticeboard",
        endpoint="/notices",
    )


@main_bp.route("/notices/<int:notice_id>/delete", methods=["POST"])
@login_required
def delete_notice(notice_id):
    if not (current_user.is_admin or current_user.is_teacher):
        abort(403)

    notice = db.session.get(Notice, notice_id)
    if not notice:
        abort(404)

    db.session.delete(notice)
    db.session.commit()
    flash("Notice removed.", "info")
    return redirect(url_for("main.notices"))


@main_bp.route("/notifications", methods=["GET"])
@login_required
def notifications():
    items = (
        Notification.query.filter_by(user_id=current_user.id)
        .order_by(Notification.created_at.desc())
        .all()
    )
    unread_count = sum(1 for n in items if not n.is_read)

    return render_template(
        "main/notifications.html",
        notifications=items,
        unread_count=unread_count,
        title="Notifications",
        badge="Alerts",
        endpoint="/notifications",
    )


@main_bp.route("/notifications/mark-read", methods=["POST"])
@login_required
def mark_notifications_read():
    Notification.query.filter_by(user_id=current_user.id, is_read=False).update(
        {"is_read": True}
    )
    db.session.commit()
    flash("All notifications marked as read.", "success")
    return redirect(url_for("main.notifications"))


@main_bp.route("/notifications/<int:notif_id>/open", methods=["GET"])
@login_required
def open_notification(notif_id):
    notif = db.session.get(Notification, notif_id)
    if not notif or notif.user_id != current_user.id:
        abort(404)

    if not notif.is_read:
        notif.is_read = True
        db.session.commit()

    return redirect(notif.link or url_for("main.notifications"))
