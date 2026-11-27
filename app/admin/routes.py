from flask import Blueprint, abort, flash, redirect, render_template, request, url_for
from flask_login import current_user, login_required

from app.admin.repositories import FeeStructureRepository
from app.admin.services import AdminError, AdminService
from app.auth.models import Role, Status

admin_bp = Blueprint("admin", __name__, url_prefix="/admin")


@admin_bp.before_request
@login_required
def restrict_to_admins():
    if not current_user.is_admin:
        abort(403)


# 1. Admin Dashboard & KPI Stats
@admin_bp.route("/dashboard", methods=["GET"])
@admin_bp.route("/dashboard/stats", methods=["GET"])
def dashboard_stats():
    data = AdminService.get_dashboard_overview()
    return render_template(
        "admin/dashboard.html",
        **data,
        title="Admin Dashboard",
        badge="Administration",
        endpoint="/admin/dashboard/stats",
    )


# 2. Approve / Reject Student Leave Requests
@admin_bp.route("/leaves/<int:leave_id>/review", methods=["POST"])
def review_leave_request(leave_id):
    try:
        leave = AdminService.review_leave_request(
            actor_id=current_user.id,
            leave_id=leave_id,
            decision=request.form.get("decision"),
            remarks=request.form.get("admin_remarks"),
            review_link=url_for("student.manage_my_leave_requests"),
        )
        flash(
            f"Leave request {leave.status.value.lower()} for {leave.student.full_name}.",
            "success",
        )
    except LookupError:
        abort(404)
    except AdminError as exc:
        flash(str(exc), exc.category)
    return redirect(url_for("admin.dashboard_stats"))


# 3. Manage Users
@admin_bp.route("/users", methods=["GET"])
def manage_users():
    role_filter = request.args.get("role", "").strip()
    users = AdminService.list_users(role_filter)
    return render_template(
        "admin/users.html",
        users=users,
        roles=Role,
        statuses=Status,
        role_filter=role_filter,
        title="Manage Users",
        badge="User Directory",
        endpoint="/admin/users",
    )


@admin_bp.route("/users/<int:user_id>/update", methods=["POST"])
def update_user_access(user_id):
    try:
        user, changes = AdminService.update_user_access(
            actor_id=current_user.id,
            user_id=user_id,
            new_role=request.form.get("role"),
            new_status=request.form.get("status"),
        )
        if changes:
            flash(f"Updated {user.username}: {', '.join(changes)}.", "success")
    except LookupError:
        abort(404)
    except AdminError as exc:
        flash(str(exc), exc.category)
    return redirect(url_for("admin.manage_users"))


# 4. Departments Management
@admin_bp.route("/departments", methods=["GET", "POST"])
def manage_departments():
    if request.method == "POST":
        try:
            dept = AdminService.create_department(
                actor_id=current_user.id,
                code=request.form.get("code"),
                name=request.form.get("name"),
                head_of_dept=request.form.get("head_of_dept"),
                description=request.form.get("description"),
            )
            flash(f"Department '{dept.name}' added!", "success")
            return redirect(url_for("admin.manage_departments"))
        except AdminError as exc:
            flash(str(exc), exc.category)

    departments = AdminService.list_departments()
    return render_template(
        "admin/departments.html",
        departments=departments,
        title="Departments",
        badge="Academic Structure",
        endpoint="/admin/departments",
    )


@admin_bp.route("/departments/<int:dept_id>/delete", methods=["POST"])
def delete_department(dept_id):
    try:
        label = AdminService.delete_department(current_user.id, dept_id)
        flash(f"Department '{label}' deleted.", "info")
    except LookupError:
        abort(404)
    return redirect(url_for("admin.manage_departments"))


# 5. Fee Structures Management
@admin_bp.route("/fees/structures", methods=["GET", "POST"])
def manage_fee_structures():
    if request.method == "POST":
        try:
            amount = float(request.form.get("amount", 0))
        except ValueError:
            amount = 0

        try:
            fs = AdminService.create_fee_structure(
                actor_id=current_user.id,
                name=request.form.get("name"),
                grade_level=request.form.get("grade_level"),
                amount=amount,
                academic_session=request.form.get("academic_session", "2026-27"),
                frequency=request.form.get("frequency", "Term-wise"),
            )
            flash(f"Fee structure '{fs.name}' created!", "success")
            return redirect(url_for("admin.manage_fee_structures"))
        except AdminError as exc:
            flash(str(exc), exc.category)

    structures = AdminService.list_fee_structures()
    return render_template(
        "admin/fee_structures.html",
        structures=structures,
        title="Fee Structures",
        badge="Finance Setup",
        endpoint="/admin/fees/structures",
    )


@admin_bp.route("/fees/structures/<int:structure_id>/edit", methods=["GET", "POST"])
def edit_fee_structure(structure_id):
    structure = FeeStructureRepository.get_by_id(structure_id)
    if not structure:
        abort(404)

    if request.method == "POST":
        try:
            amount = float(request.form.get("amount", 0))
        except ValueError:
            amount = 0

        try:
            updated = AdminService.update_fee_structure(
                actor_id=current_user.id,
                structure_id=structure_id,
                name=request.form.get("name"),
                grade_level=request.form.get("grade_level"),
                amount=amount,
                academic_session=request.form.get("academic_session", "2026-27"),
                frequency=request.form.get("frequency", "Term-wise"),
            )
            flash(f"Fee structure '{updated.name}' updated!", "success")
            return redirect(url_for("admin.manage_fee_structures"))
        except AdminError as exc:
            flash(str(exc), exc.category)

    return render_template(
        "admin/edit_fee_structure.html",
        structure=structure,
        title="Edit Fee Structure",
        badge="Finance Setup",
        endpoint=f"/admin/fees/structures/{structure.id}/edit",
    )


@admin_bp.route("/fees/structures/<int:structure_id>/delete", methods=["POST"])
def delete_fee_structure(structure_id):
    try:
        label = AdminService.delete_fee_structure(current_user.id, structure_id)
        flash(f"Fee structure '{label}' deleted.", "info")
    except LookupError:
        abort(404)
    return redirect(url_for("admin.manage_fee_structures"))


# 6. Course Edit & Delete
@admin_bp.route("/courses/<int:course_id>/edit", methods=["GET", "POST"])
def edit_course(course_id):
    try:
        course, teachers = AdminService.get_course_edit_context(course_id)
    except LookupError:
        abort(404)

    if request.method == "POST":
        try:
            updated = AdminService.update_course(
                actor_id=current_user.id,
                course_id=course_id,
                code=request.form.get("code"),
                name=request.form.get("name"),
                credits=request.form.get("credits", default=3, type=int),
                grade_level=request.form.get("grade_level"),
                teacher_id=request.form.get("teacher_id", type=int),
                description=request.form.get("description"),
                is_active=bool(request.form.get("is_active")),
            )
            flash(f"Course {updated.code} updated!", "success")
            return redirect(url_for("main.course_catalog"))
        except AdminError as exc:
            flash(str(exc), exc.category)

    return render_template(
        "admin/edit_course.html",
        course=course,
        teachers=teachers,
        title=f"Edit Course — {course.code}",
        badge="Course Management",
        endpoint=f"/admin/courses/{course.id}/edit",
    )


@admin_bp.route("/courses/<int:course_id>/delete", methods=["POST"])
def delete_course(course_id):
    try:
        label = AdminService.delete_course(current_user.id, course_id)
        flash(f"Course {label} has been deleted.", "info")
    except LookupError:
        abort(404)
    return redirect(url_for("main.course_catalog"))


# 7. Audit Logs
@admin_bp.route("/audit-logs", methods=["GET"])
def audit_logs():
    page = request.args.get("page", 1, type=int)
    pagination = AdminService.get_paginated_audit_logs(page=page, per_page=20)

    return render_template(
        "admin/audit_logs.html",
        logs=pagination.items,
        pagination=pagination,
        title="System Audit Logs",
        badge="Security & Logs",
        endpoint="/admin/audit-logs",
    )
