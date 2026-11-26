from datetime import UTC, datetime

from flask import Blueprint, abort, flash, redirect, render_template, request, url_for
from flask_login import current_user, login_required
from sqlalchemy import func
from sqlalchemy.exc import IntegrityError

from app.admin.models import AuditLog, Department, FeeStructure
from app.auth.models import AccountStatus, User, UserRole
from app.course.models import Course
from app.extensions import db
from app.main.utils import notify_user
from app.student.models import LeaveRequest, LeaveStatus, Student, StudentFee
from app.teacher.models import Teacher

admin_bp = Blueprint("admin", __name__, url_prefix="/admin")


@admin_bp.before_request
@login_required
def restrict_to_admins():
    if not current_user.is_admin:
        abort(403)


def _log_action(action, target=None, details=None):
    db.session.add(
        AuditLog(
            actor_id=current_user.id,
            action=action,
            target=target,
            details=details,
        )
    )


# 1. Admin Dashboard & KPI Stats
@admin_bp.route("/dashboard", methods=["GET"])
@admin_bp.route("/dashboard/stats", methods=["GET"])
def dashboard_stats():
    total_students = Student.query.count()
    total_teachers = Teacher.query.count()
    total_courses = Course.query.count()
    pending_users = User.query.filter_by(account_status=AccountStatus.PENDING).count()
    pending_leaves = LeaveRequest.query.filter_by(status=LeaveStatus.PENDING).all()

    total_billed = db.session.query(
        func.coalesce(func.sum(StudentFee.amount_due), 0.0)
    ).scalar()
    total_collected = db.session.query(
        func.coalesce(func.sum(StudentFee.amount_paid), 0.0)
    ).scalar()
    pending_fees = round(total_billed - total_collected, 2)

    recent_logs = AuditLog.query.order_by(AuditLog.created_at.desc()).limit(8).all()

    return render_template(
        "admin/dashboard.html",
        stats={
            "students": total_students,
            "teachers": total_teachers,
            "courses": total_courses,
            "pending_users": pending_users,
            "pending_leaves_count": len(pending_leaves),
            "total_collected": total_collected,
            "pending_fees": pending_fees,
        },
        pending_leaves=pending_leaves,
        recent_logs=recent_logs,
        title="Admin Dashboard",
        badge="Administration",
        endpoint="/admin/dashboard/stats",
    )


# 2. Approve / Reject Student Leave Requests
@admin_bp.route("/leaves/<int:leave_id>/review", methods=["POST"])
def review_leave_request(leave_id):
    leave = db.session.get(LeaveRequest, leave_id)
    if not leave:
        abort(404)

    decision = request.form.get("decision")
    remarks = (request.form.get("admin_remarks") or "").strip() or None

    if decision not in ("APPROVED", "REJECTED"):
        flash("Invalid leave decision.", "danger")
        return redirect(url_for("admin.dashboard_stats"))

    leave.status = LeaveStatus[decision]
    leave.reviewed_by_id = current_user.id
    leave.admin_remarks = remarks

    _log_action(
        action=f"LEAVE_{decision}",
        target=f"Student {leave.student.roll_number}",
        details=f"{leave.leave_type.value} ({leave.start_date} to {leave.end_date})",
    )
    notify_user(
        user_id=leave.student.user_id,
        title=f"Leave Request {decision.title()}",
        message=f"Your {leave.leave_type.value.lower()} leave ({leave.start_date.strftime('%d %b')} – {leave.end_date.strftime('%d %b')}) was {decision.lower()}.",
        link=url_for("student.manage_my_leave_requests"),
    )
    db.session.commit()
    flash(f"Leave request {decision.lower()} for {leave.student.full_name}.", "success")
    return redirect(url_for("admin.dashboard_stats"))


# 3. Manage Users (Role Promotion, Status Activation/Suspension, & Teacher Profile Creation)
@admin_bp.route("/users", methods=["GET"])
def manage_users():
    role_filter = request.args.get("role", "").strip()
    query = User.query.order_by(User.created_at.desc())
    if role_filter in UserRole.__members__:
        query = query.filter_by(role=UserRole[role_filter])

    users = query.all()
    return render_template(
        "admin/users.html",
        users=users,
        roles=UserRole,
        statuses=AccountStatus,
        role_filter=role_filter,
        title="Manage Users",
        badge="User Directory",
        endpoint="/admin/users",
    )


@admin_bp.route("/users/<int:user_id>/update", methods=["POST"])
def update_user_access(user_id):
    user = db.session.get(User, user_id)
    if not user:
        abort(404)

    new_role = request.form.get("role")
    new_status = request.form.get("status")

    if user.id == current_user.id and new_role != UserRole.ADMIN.name:
        flash("You cannot remove your own Admin role.", "warning")
        return redirect(url_for("admin.manage_users"))

    changes = []
    if new_role in UserRole.__members__ and user.role.name != new_role:
        user.role = UserRole[new_role]
        changes.append(f"role -> {new_role}")

        # Auto-create a basic Teacher profile if promoted to TEACHER and none exists yet
        if new_role == UserRole.TEACHER.name and not user.teacher_profile:
            db.session.add(
                Teacher(
                    user_id=user.id,
                    employee_id=f"EMP-{datetime.now(UTC).year}-{user.id:03d}",
                    first_name=user.username.capitalize(),
                    last_name="Faculty",
                    department="General",
                )
            )
            changes.append("created Teacher profile")

    if new_status in AccountStatus.__members__ and user.status.name != new_status:
        user.account_status = AccountStatus[new_status]
        changes.append(f"status -> {new_status}")

    if changes:
        _log_action(
            "USER_UPDATED",
            target=f"{user.username} ({user.email})",
            details=", ".join(changes),
        )
        db.session.commit()
        flash(f"Updated {user.username}: {', '.join(changes)}.", "success")

    return redirect(url_for("admin.manage_users"))


# 4. Departments Management
@admin_bp.route("/departments", methods=["GET", "POST"])
def manage_departments():
    if request.method == "POST":
        code = (request.form.get("code") or "").strip().upper()
        name = (request.form.get("name") or "").strip()
        head = (request.form.get("head_of_dept") or "").strip() or None
        desc = (request.form.get("description") or "").strip() or None

        if not code or not name:
            flash("Department code and name are required.", "danger")
        else:
            try:
                dept = Department(
                    code=code, name=name, head_of_dept=head, description=desc
                )
                db.session.add(dept)
                _log_action("DEPARTMENT_CREATED", target=f"{code} - {name}")
                db.session.commit()
                flash(f"Department '{name}' added!", "success")
                return redirect(url_for("admin.manage_departments"))
            except IntegrityError:
                db.session.rollback()
                flash("Department code or name already exists.", "danger")

    departments = Department.query.order_by(Department.code.asc()).all()
    return render_template(
        "admin/departments.html",
        departments=departments,
        title="Departments",
        badge="Academic Structure",
        endpoint="/admin/departments",
    )


# 5. Fee Structures Management
@admin_bp.route("/fees/structures", methods=["GET", "POST"])
def manage_fee_structures():
    if request.method == "POST":
        name = (request.form.get("name") or "").strip()
        grade_level = (request.form.get("grade_level") or "").strip()
        session = (request.form.get("academic_session") or "2026-27").strip()
        frequency = (request.form.get("frequency") or "Term-wise").strip()
        try:
            amount = float(request.form.get("amount", 0))
        except ValueError:
            amount = 0

        if not name or not grade_level or amount <= 0:
            flash("Please provide a valid fee name, grade level, and amount.", "danger")
        else:
            fs = FeeStructure(
                name=name,
                grade_level=grade_level,
                academic_session=session,
                amount=amount,
                frequency=frequency,
            )
            db.session.add(fs)
            _log_action(
                "FEE_STRUCTURE_CREATED",
                target=f"{name} ({grade_level})",
                details=f"₹{amount:,.2f}",
            )
            db.session.commit()
            flash(f"Fee structure '{name}' created!", "success")
            return redirect(url_for("admin.manage_fee_structures"))

    structures = FeeStructure.query.order_by(FeeStructure.grade_level.asc()).all()
    return render_template(
        "admin/fee_structures.html",
        structures=structures,
        title="Fee Structures",
        badge="Finance Setup",
        endpoint="/admin/fees/structures",
    )


# 6. Audit Logs
@admin_bp.route("/audit-logs", methods=["GET"])
def audit_logs():
    page = request.args.get("page", 1, type=int)
    pagination = AuditLog.query.order_by(AuditLog.created_at.desc()).paginate(
        page=page, per_page=20, error_out=False
    )

    return render_template(
        "admin/audit_logs.html",
        logs=pagination.items,
        pagination=pagination,
        title="System Audit Logs",
        badge="Security & Logs",
        endpoint="/admin/audit-logs",
    )


# ---------------------------------------------------------
# COURSE EDIT & DELETE (Admin Only)
# ---------------------------------------------------------
@admin_bp.route("/courses/<int:course_id>/edit", methods=["GET", "POST"])
def edit_course(course_id):
    course = db.session.get(Course, course_id)
    if not course:
        abort(404)

    if request.method == "POST":
        code = (request.form.get("code") or "").strip().upper()
        name = (request.form.get("name") or "").strip()
        description = (request.form.get("description") or "").strip() or None
        grade_level = (request.form.get("grade_level") or "").strip() or None
        teacher_id = request.form.get("teacher_id", type=int) or None
        credits = request.form.get("credits", default=3, type=int)
        is_active = bool(request.form.get("is_active"))

        if not code or not name:
            flash("Course code and name are required.", "danger")
        else:
            try:
                course.code = code
                course.name = name
                course.description = description
                course.grade_level = grade_level
                course.teacher_id = teacher_id
                course.credits = credits
                course.is_active = is_active

                _log_action("COURSE_UPDATED", target=f"{course.code} - {course.name}")
                db.session.commit()
                flash(f"Course {course.code} updated!", "success")
                return redirect(url_for("main.course_catalog"))
            except IntegrityError:
                db.session.rollback()
                flash("Another course already uses that course code.", "danger")

    teachers = Teacher.query.order_by(Teacher.first_name.asc()).all()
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
    course = db.session.get(Course, course_id)
    if not course:
        abort(404)

    label = f"{course.code} - {course.name}"
    db.session.delete(course)
    _log_action("COURSE_DELETED", target=label)
    db.session.commit()

    flash(f"Course {label} has been deleted.", "info")
    return redirect(url_for("main.course_catalog"))


# ---------------------------------------------------------
# FEE STRUCTURE EDIT & DELETE (Admin Only)
# ---------------------------------------------------------
@admin_bp.route("/fees/structures/<int:structure_id>/edit", methods=["GET", "POST"])
def edit_fee_structure(structure_id):
    structure = db.session.get(FeeStructure, structure_id)
    if not structure:
        abort(404)

    if request.method == "POST":
        name = (request.form.get("name") or "").strip()
        grade_level = (request.form.get("grade_level") or "").strip()
        academic_session = (request.form.get("academic_session") or "2026-27").strip()
        frequency = (request.form.get("frequency") or "Term-wise").strip()
        try:
            amount = float(request.form.get("amount", 0))
        except ValueError:
            amount = 0

        if not name or not grade_level or amount <= 0:
            flash(
                "Please provide a valid title, grade level, and positive amount.",
                "danger",
            )
        else:
            structure.name = name
            structure.grade_level = grade_level
            structure.academic_session = academic_session
            structure.frequency = frequency
            structure.amount = amount

            _log_action(
                "FEE_STRUCTURE_UPDATED",
                target=f"{name} ({grade_level})",
                details=f"₹{amount:,.2f}",
            )
            db.session.commit()
            flash(f"Fee structure '{name}' updated!", "success")
            return redirect(url_for("admin.manage_fee_structures"))

    return render_template(
        "admin/edit_fee_structure.html",
        structure=structure,
        title="Edit Fee Structure",
        badge="Finance Setup",
        endpoint=f"/admin/fees/structures/{structure.id}/edit",
    )


@admin_bp.route("/fees/structures/<int:structure_id>/delete", methods=["POST"])
def delete_fee_structure(structure_id):
    structure = db.session.get(FeeStructure, structure_id)
    if not structure:
        abort(404)

    label = f"{structure.name} ({structure.grade_level})"
    db.session.delete(structure)
    _log_action("FEE_STRUCTURE_DELETED", target=label)
    db.session.commit()

    flash(f"Fee structure '{label}' deleted.", "info")
    return redirect(url_for("admin.manage_fee_structures"))


@admin_bp.route("/departments/<int:dept_id>/delete", methods=["POST"])
def delete_department(dept_id):
    dept = db.session.get(Department, dept_id)
    if not dept:
        abort(404)

    label = f"{dept.code} - {dept.name}"
    db.session.delete(dept)
    _log_action("DEPARTMENT_DELETED", target=label)
    db.session.commit()

    flash(f"Department '{label}' deleted.", "info")
    return redirect(url_for("admin.manage_departments"))
