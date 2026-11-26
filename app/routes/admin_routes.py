from flask import (
    Blueprint,
    flash,
    jsonify,
    redirect,
    render_template,
    request,
    session,
    url_for,
)

from app.dummy_data import DUMMY_DB

admin_bp = Blueprint("admin", __name__)


@admin_bp.before_request
def restrict_to_admin():
    if "user_id" not in session:
        flash("Please sign in as an Administrator.")
        return redirect(url_for("auth.login"))
    if session.get("role") != "admin":
        flash("Access Denied: Administrator privileges required.")
        return redirect(url_for("common.home"))


@admin_bp.route("/dashboard/stats", methods=["GET"])
def admin_dashboard_stats():
    s = DUMMY_DB["stats"]
    return render_template(
        "dashboard.html",
        title="Admin Control Center",
        subtitle="Institution-wide metrics and administrative shortcuts",
        badge="Admin",
        endpoint="GET /admin/dashboard/stats",
        stat_cards=[
            {"label": "Total Students", "value": s["total_students"]},
            {"label": "Active Teachers", "value": s["active_teachers"]},
            {"label": "Active Courses", "value": s["total_courses"]},
            {
                "label": "Revenue Collected",
                "value": s["fees_collected"],
                "color": "text-emerald-600 dark:text-emerald-400",
            },
        ],
        actions=[
            {"label": "Manage Users", "url": "/admin/users"},
            {"label": "Departments", "url": "/admin/departments"},
            {"label": "Fee Structures", "url": "/admin/fees/structures"},
            {"label": "Audit Logs", "url": "/admin/audit-logs"},
        ],
    )


@admin_bp.route("/users", methods=["GET", "POST"])
def admin_users():
    if request.method == "POST":
        new_id = max(u["id"] for u in DUMMY_DB["users"]) + 1
        DUMMY_DB["users"].append(
            {
                "id": new_id,
                "name": request.form.get("name"),
                "email": request.form.get("email"),
                "role": request.form.get("role").lower(),
                "status": "Active",
            }
        )
        flash(f"User '{request.form.get('name')}' created successfully!")
        return redirect(url_for("admin.admin_users"))

    rows = [
        {"cells": [u["id"], u["name"], u["email"], u["role"].upper(), u["status"]]}
        for u in DUMMY_DB["users"]
    ]
    user_form = {
        "title": "Create Staff / Admin Account (POST /admin/users)",
        "action": "/admin/users",
        "submit_label": "Create User",
        "fields": [
            {
                "name": "name",
                "label": "Full Name",
                "placeholder": "e.g. Prof. Neha Gupta",
            },
            {
                "name": "email",
                "label": "Official Email",
                "type": "email",
                "placeholder": "neha@school.edu",
            },
            {
                "name": "role",
                "label": "Role",
                "type": "select",
                "options": ["Teacher", "Admin", "Student"],
            },
        ],
    }
    return render_template(
        "table_view.html",
        title="System Users",
        badge="Admin",
        endpoint="GET / POST /admin/users",
        headers=["ID", "Full Name", "Email", "Role", "Status"],
        rows=rows,
        form=user_form,
    )


@admin_bp.route("/departments", methods=["GET", "POST"])
def admin_departments():
    cards = [
        {
            "tag": "CSE",
            "title": "Computer Science & Eng.",
            "description": "HOD: Dr. Rajesh Sharma • 480 Enrolled Students",
        },
        {
            "tag": "ECE",
            "title": "Electronics & Comm.",
            "description": "HOD: Prof. Meenakshi Das • 360 Enrolled Students",
        },
        {
            "tag": "ME",
            "title": "Mechanical Engineering",
            "description": "HOD: Dr. Anil Kapoor • 400 Enrolled Students",
        },
    ]
    return render_template(
        "cards_view.html",
        title="Academic Departments",
        badge="Admin",
        endpoint="GET / POST /admin/departments",
        cards=cards,
    )


@admin_bp.route("/classes", methods=["GET", "POST"])
def admin_classes():
    rows = [
        {"cells": ["CSE-4A", "B.Tech CSE Sem 4", "60 Students"]},
        {"cells": ["ECE-2B", "B.Tech ECE Sem 2", "58 Students"]},
    ]
    return render_template(
        "table_view.html",
        title="Classes & Sections",
        badge="Admin",
        endpoint="GET / POST /admin/classes",
        headers=["Code", "Batch", "Strength"],
        rows=rows,
    )


@admin_bp.route("/courses", methods=["GET", "POST"])
def admin_courses():
    rows = [
        {"cells": [c["code"], c["title"], c["teacher"], c["credits"]]}
        for c in DUMMY_DB["courses"]
    ]
    return render_template(
        "table_view.html",
        title="Manage Courses",
        badge="Admin",
        endpoint="GET / POST /admin/courses",
        headers=["Code", "Title", "Faculty", "Credits"],
        rows=rows,
    )


@admin_bp.route("/academic-years", methods=["GET", "POST"])
def admin_academic_years():
    return render_template(
        "detail_view.html",
        title="Academic Sessions",
        badge="Admin",
        endpoint="GET / POST /admin/academic-years",
        tag="ACTIVE",
        heading="2026–2027 Academic Year",
        fields=[
            {"label": "Current Term", "value": "Odd Semester"},
            {"label": "Exam Window", "value": "Dec 2026"},
        ],
    )


@admin_bp.route("/fees/structures", methods=["GET", "POST"])
def admin_fee_structures():
    rows = [
        {"cells": ["B.Tech Tuition Fee", "Per Semester", "₹65,000"]},
        {"cells": ["Lab & Digital Library", "Annual", "₹8,500"]},
        {"cells": ["End-Sem Examination", "Per Semester", "₹2,500"]},
    ]
    return render_template(
        "table_view.html",
        title="Fee Structures",
        badge="Admin",
        endpoint="GET / POST /admin/fees/structures",
        headers=["Fee Head", "Frequency", "Amount"],
        rows=rows,
    )


@admin_bp.route("/reports/attendance", methods=["GET"])
def admin_attendance_reports():
    return render_template(
        "detail_view.html",
        title="Attendance Report",
        badge="Admin",
        endpoint="GET /admin/reports/attendance",
        heading="Institution Attendance Summary",
        fields=[
            {"label": "Average Attendance", "value": "94.2%"},
            {"label": "Low Attendance Alerts", "value": "14 Students"},
        ],
    )


@admin_bp.route("/reports/grades", methods=["GET"])
def admin_grade_reports():
    return render_template(
        "detail_view.html",
        title="Grade Analytics",
        badge="Admin",
        endpoint="GET /admin/reports/grades",
        heading="Exam Performance Summary",
        fields=[
            {"label": "Pass Percentage", "value": "97.8%"},
            {"label": "Institution Average CGPA", "value": "8.4 / 10"},
        ],
    )


@admin_bp.route("/audit-logs", methods=["GET"])
def admin_audit_logs():
    rows = [
        {"cells": ["2026-11-24 10:15", "Dr. Rajesh Sharma", "Created Student #103"]},
        {"cells": ["2026-11-24 11:02", "Priya Nair", "Uploaded Midterm Marks (CS201)"]},
    ]
    return render_template(
        "table_view.html",
        title="System Audit Logs",
        badge="Admin",
        endpoint="GET /admin/audit-logs",
        headers=["Timestamp", "Actor", "Action"],
        rows=rows,
    )


@admin_bp.route("/users/<int:user_id>/role", methods=["PATCH"])
def admin_update_user_role(user_id):
    return jsonify({"message": f"Role updated for user {user_id}"})


@admin_bp.route("/users/<int:user_id>/status", methods=["PATCH"])
def admin_update_user_status(user_id):
    return jsonify({"message": f"Status updated for user {user_id}"})


@admin_bp.route("/users/<int:user_id>/reset-password", methods=["POST"])
def admin_reset_user_password(user_id):
    return jsonify({"message": f"Password reset for user {user_id}"})


@admin_bp.route("/students/promote", methods=["POST"])
def admin_promote_students():
    return jsonify({"message": "Students promoted"})


@admin_bp.route("/students/<int:student_id>/transfer", methods=["PATCH"])
def admin_transfer_student(student_id):
    return jsonify({"message": f"Student {student_id} transferred"})


@admin_bp.route("/courses/<int:course_id>/assign-teacher", methods=["POST"])
def admin_assign_teacher(course_id):
    return jsonify({"message": f"Teacher assigned to course {course_id}"})


@admin_bp.route("/notices", methods=["POST"])
def admin_create_notice():
    return jsonify({"message": "Notice created"})


@admin_bp.route("/fees/record-payment", methods=["POST"])
def admin_record_fee_payment():
    return jsonify({"message": "Payment recorded"})
