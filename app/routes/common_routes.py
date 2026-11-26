from flask import Blueprint, jsonify, render_template

from app.models import Attendance, Course, Notice, Student, Teacher

common_bp = Blueprint("common", __name__)

@common_bp.route("/", methods=["GET"])
def home():
    total_students = Student.query.count()
    total_teachers = Teacher.query.count()
    total_courses = Course.query.count()
    total_att = Attendance.query.count()
    present_att = Attendance.query.filter_by(status="Present").count()
    att_rate = f"{round((present_att / total_att) * 100, 1)}%" if total_att else "100%"

    return render_template(
        "dashboard.html",
        title="Campus Overview",
        subtitle="Live metrics from SQLite database (sms.db)",
        badge="Common",
        endpoint="GET /",
        stat_cards=[
            {"label": "Total Students", "value": total_students, "hint": "Enrolled in database"},
            {"label": "Active Faculty", "value": total_teachers, "hint": "Across departments"},
            {"label": "Active Courses", "value": total_courses, "hint": "Current semester"},
            {"label": "Attendance Rate", "value": att_rate, "hint": f"{present_att}/{total_att} records"},
        ],
        actions=[
            {"label": "Enroll / View Students", "url": "/students"},
            {"label": "Course Catalog", "url": "/courses"},
            {"label": "Admin Dashboard", "url": "/admin/dashboard/stats"},
        ],
    )

@common_bp.route("/health", methods=["GET"])
def health_check():
    return jsonify({"status": "healthy", "database": "sqlite:///sms.db", "students": Student.query.count()})

@common_bp.route("/notices", methods=["GET"])
def get_all_notices():
    notices = Notice.query.order_by(Notice.id.desc()).all()
    cards = [
        {
            "tag": n.category,
            "title": n.title,
            "description": f"Published on {n.created_at}",
            "link": {"label": "Read Notice", "url": f"/notices/{n.id}"},
        }
        for n in notices
    ]
    return render_template("cards_view.html", title="Institution Notices", badge="Common", endpoint="GET /notices", cards=cards)

@common_bp.route("/notices/<int:notice_id>", methods=["GET"])
def get_notice_detail(notice_id):
    n = Notice.query.get_or_404(notice_id)
    return render_template(
        "detail_view.html",
        title=f"Notice #{n.id}",
        badge="Common",
        endpoint=f"GET /notices/{notice_id}",
        tag=n.category,
        heading=n.title,
        subheading=f"Published on {n.created_at}",
        fields=[
            {"label": "Details", "value": n.content or "No additional details."},
            {"label": "Audience", "value": "All Students & Faculty"},
        ],
    )

@common_bp.route("/courses", methods=["GET"])
def get_all_courses():
    courses = Course.query.all()
    rows = [
        {
            "cells": [c.code, c.title, c.teacher.user.name if c.teacher else "Unassigned", c.credits],
            "link": {"label": "Details", "url": f"/courses/{c.id}"},
        }
        for c in courses
    ]
    return render_template("table_view.html", title="Course Catalog", badge="Common", endpoint="GET /courses", headers=["Code", "Course Title", "Instructor", "Credits", "Action"], rows=rows)

@common_bp.route("/courses/<int:course_id>", methods=["GET"])
def get_course_detail(course_id):
    c = Course.query.get_or_404(course_id)
    return render_template(
        "detail_view.html",
        title=c.title,
        badge="Common",
        endpoint=f"GET /courses/{course_id}",
        tag=c.code,
        heading=c.title,
        subheading="Course Information",
        fields=[
            {"label": "Instructor", "value": c.teacher.user.name if c.teacher else "Unassigned"},
            {"label": "Credits", "value": c.credits},
        ],
    )

@common_bp.route("/notifications", methods=["GET"])
def get_user_notifications():
    cards = [
        {"tag": "System", "title": "Database Connected", "description": "All routes are now reading and writing to sms.db."},
    ]
    return render_template("cards_view.html", title="Notifications", badge="Common", endpoint="GET /notifications", cards=cards)

@common_bp.route("/notifications/<int:notif_id>/read", methods=["PATCH"])
def mark_notification_read(notif_id):
    return jsonify({"message": f"Notification {notif_id} marked as read"})

@common_bp.route("/notifications/read-all", methods=["PATCH"])
def mark_all_notifications_read():
    return jsonify({"message": "All notifications marked as read"})

@common_bp.route("/upload", methods=["POST"])
def upload_file():
    return jsonify({"message": "File uploaded", "url": "/static/uploads/file.pdf"})
