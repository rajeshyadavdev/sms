from flask import Blueprint, abort, flash, redirect, render_template, request, url_for
from flask_login import current_user, login_required

from app.main.models import NoticeCategory
from app.main.services import (
    MainError,
    NoticeService,
    NotificationService,
    PortalService,
)

main_bp = Blueprint("main", __name__)


@main_bp.route("/", methods=["GET"])
def home():
    student_profile = (
        current_user.student_profile if current_user.is_authenticated else None
    )
    latest_notices, stats = PortalService.get_home_data(student_profile)

    return render_template(
        "index.html",
        notices=latest_notices,
        stats=stats,
        title="Campus Overview",
        badge="EduFlow Portal",
        endpoint="/",
    )


@main_bp.route("/courses", methods=["GET", "POST"])
def course_catalog():
    if request.method == "POST":
        if not (current_user.is_authenticated and current_user.is_admin):
            abort(403)
        try:
            course = PortalService.create_course(
                code=request.form.get("code"),
                name=request.form.get("name"),
                credits=request.form.get("credits", default=3, type=int),
                grade_level=request.form.get("grade_level"),
                teacher_id=request.form.get("teacher_id", type=int),
                description=request.form.get("description"),
            )
            flash(f"Course {course.code} — {course.name} added to catalog!", "success")
            return redirect(url_for("main.course_catalog"))
        except MainError as exc:
            flash(str(exc), exc.category)

    q = request.args.get("q", "").strip()
    student_profile = (
        current_user.student_profile if current_user.is_authenticated else None
    )
    courses, teachers, enrolled_ids = PortalService.get_catalog_data(q, student_profile)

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
        try:
            NoticeService.create_notice(
                title=request.form.get("title"),
                content=request.form.get("content"),
                category_name=request.form.get("category", "GENERAL"),
                is_pinned=bool(request.form.get("is_pinned")),
                posted_by_id=current_user.id,
            )
            flash("Notice published to campus board!", "success")
            return redirect(url_for("main.notices"))
        except MainError as exc:
            flash(str(exc), exc.category)

    all_notices = NoticeService.list_notices()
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
    try:
        NoticeService.delete_notice(notice_id)
        flash("Notice removed.", "info")
    except LookupError:
        abort(404)
    return redirect(url_for("main.notices"))


@main_bp.route("/notifications", methods=["GET"])
@login_required
def notifications():
    items, unread_count = NotificationService.get_user_feed(current_user.id)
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
    NotificationService.mark_all_as_read(current_user.id)
    flash("All notifications marked as read.", "success")
    return redirect(url_for("main.notifications"))


@main_bp.route("/notifications/<int:notif_id>/open", methods=["GET"])
@login_required
def open_notification(notif_id):
    try:
        target_link = NotificationService.open_notification(notif_id, current_user.id)
    except LookupError:
        abort(404)
    return redirect(target_link or url_for("main.notifications"))
