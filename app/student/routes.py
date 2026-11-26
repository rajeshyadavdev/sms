import csv
import io
import os
import secrets
from datetime import UTC, date, datetime

from flask import (
    Blueprint,
    Response,
    abort,
    current_app,
    flash,
    jsonify,
    redirect,
    render_template,
    request,
    url_for,
)
from flask_login import current_user, login_required
from sqlalchemy import or_
from sqlalchemy.exc import IntegrityError
from werkzeug.utils import secure_filename

from app.auth.models import AccountStatus, User, UserRole
from app.course.forms import EnrollCourseForm
from app.course.models import Course, Enrollment, EnrollmentStatus
from app.extensions import db
from app.main.utils import notify_user
from app.student.forms import (
    AssignmentSubmissionForm,
    BulkUploadForm,
    EditStudentForm,
    FeeInvoiceForm,
    GradeEntryForm,
    GuardianForm,
    LeaveRequestForm,
    MarkAttendanceForm,
    StudentForm,
)
from app.student.models import (
    AssessmentType,
    Assignment,
    AssignmentSubmission,
    AttendanceRecord,
    AttendanceStatus,
    DayOfWeek,
    Gender,
    GradeRecord,
    LeaveRequest,
    LeaveStatus,
    LeaveType,
    Student,
    StudentFee,
    SubmissionStatus,
    TimetableSlot,
)

student_bp = Blueprint("student", __name__, url_prefix="/students")


@student_bp.route("/me", methods=["GET"])
@login_required
def get_my_profile():
    # Ensure the logged-in user actually has a Student profile
    student = current_user.student_profile
    if not student:
        flash("No student profile is linked to your account yet.", "warning")
        return redirect(url_for("main.home"))

    if request.accept_mimetypes.best == "application/json":
        return jsonify(
            {
                "id": student.id,
                "roll_number": student.roll_number,
                "full_name": student.full_name,
                "email": current_user.email,
                "grade_level": student.grade_level,
                "section": student.section,
            }
        )

    return render_template(
        "students/profile.html",
        student=student,
        title="My Student Profile",
        badge="Student Portal",
        endpoint="/students/me",
    )


@student_bp.route("/<int:student_id>", methods=["GET"])
@login_required
def get_student(student_id):
    student = db.session.get(Student, student_id)
    if not student:
        abort(404)

    # Authorization: Admin & Teachers can view any student; Students can only view themselves
    is_owner = (
        current_user.student_profile and current_user.student_profile.id == student.id
    )
    if not (current_user.is_admin or current_user.is_teacher or is_owner):
        abort(403)

    if request.accept_mimetypes.best == "application/json":
        return jsonify(
            {
                "id": student.id,
                "roll_number": student.roll_number,
                "full_name": student.full_name,
                "email": student.user.email,
                "grade_level": student.grade_level,
                "section": student.section,
            }
        )

    return render_template(
        "students/profile.html",
        student=student,
        title=student.full_name,
        badge="Student Record",
        endpoint=f"/students/{student.id}",
    )


@student_bp.route("/", methods=["GET", "POST"])
@login_required
def students_collection():
    # Only Admins and Teachers can view the full student directory
    if not (current_user.is_admin or current_user.is_teacher):
        abort(403)

    form = StudentForm()

    # Handle POST: Only Admins can enroll new students
    if request.method == "POST":
        if not current_user.is_admin:
            abort(403)

        if form.validate_on_submit():
            try:
                user = User(
                    username=form.username.data.strip(),
                    email=form.email.data.strip().lower(),
                    role=UserRole.STUDENT,
                    account_status=AccountStatus.ACTIVE,  # Admin-created accounts are active immediately
                )
                user.set_password(form.password.data)
                db.session.add(user)
                db.session.flush()

                student = Student(
                    user_id=user.id,
                    roll_number=form.roll_number.data.strip(),
                    admission_number=form.admission_number.data.strip(),
                    admission_date=form.admission_date.data,
                    grade_level=form.grade_level.data.strip(),
                    section=form.section.data.strip() if form.section.data else None,
                    first_name=form.first_name.data.strip(),
                    last_name=form.last_name.data.strip(),
                    date_of_birth=form.date_of_birth.data,
                    gender=Gender[form.gender.data],
                    phone=form.phone.data.strip() if form.phone.data else None,
                    address=form.address.data.strip() if form.address.data else None,
                    guardian_name=form.guardian_name.data.strip(),
                    guardian_relation=form.guardian_relation.data.strip(),
                    guardian_phone=form.guardian_phone.data.strip(),
                    guardian_email=form.guardian_email.data.strip().lower()
                    if form.guardian_email.data
                    else None,
                )
                db.session.add(student)
                db.session.commit()

                flash(f"Student {student.full_name} enrolled successfully!", "success")
                return redirect(url_for("student.students_collection"))
            except IntegrityError:
                db.session.rollback()
                flash(
                    "Database error: Duplicate username, email, roll number, or admission number.",
                    "danger",
                )
        else:
            flash("Please fix the errors in the enrollment form below.", "danger")

    # Handle GET: Search & Paginate
    page = request.args.get("page", 1, type=int)
    search_query = request.args.get("q", "", type=str).strip()

    query = Student.query.join(User)
    if search_query:
        like_term = f"%{search_query}%"
        query = query.filter(
            or_(
                Student.first_name.ilike(like_term),
                Student.last_name.ilike(like_term),
                Student.roll_number.ilike(like_term),
                Student.grade_level.ilike(like_term),
                User.email.ilike(like_term),
            )
        )

    pagination = query.order_by(Student.roll_number.asc()).paginate(
        page=page, per_page=10, error_out=False
    )

    return render_template(
        "students/index.html",
        students=pagination.items,
        pagination=pagination,
        search_query=search_query,
        form=form,
        show_form=(request.method == "POST"),  # Auto-open form if validation failed
        title="Students Directory",
        badge="Student Management",
        endpoint="/students/",
    )


@student_bp.route(
    "/<int:student_id>", methods=["PUT", "PATCH"], endpoint="update_student_api"
)
@student_bp.route("/<int:student_id>/edit", methods=["GET", "POST"])
@login_required
def update_student(student_id):
    if not current_user.is_admin:
        abort(403)

    student = db.session.get(Student, student_id)
    if not student:
        abort(404)

    # 1. Handle JSON API PUT / PATCH requests
    if request.method in ["PUT", "PATCH"]:
        data = request.get_json(silent=True) or {}
        for field in [
            "first_name",
            "last_name",
            "grade_level",
            "section",
            "phone",
            "address",
            "guardian_name",
            "guardian_phone",
        ]:
            if field in data:
                setattr(student, field, data[field])
        if "gender" in data and data["gender"] in Gender.__members__:
            student.gender = Gender[data["gender"]]
        try:
            db.session.commit()
            return jsonify(
                {"message": f"Student {student.full_name} updated", "id": student.id}
            )
        except IntegrityError:
            db.session.rollback()
            return jsonify({"error": "Duplicate unique field"}), 400

    # 2. Handle HTML Form GET / POST
    form = EditStudentForm(student=student)
    if form.validate_on_submit():
        student.user.username = form.username.data.strip()
        student.user.email = form.email.data.strip().lower()
        student.roll_number = form.roll_number.data.strip()
        student.admission_number = form.admission_number.data.strip()
        student.admission_date = form.admission_date.data
        student.grade_level = form.grade_level.data.strip()
        student.section = form.section.data.strip() if form.section.data else None
        student.first_name = form.first_name.data.strip()
        student.last_name = form.last_name.data.strip()
        student.date_of_birth = form.date_of_birth.data
        student.gender = Gender[form.gender.data]
        student.phone = form.phone.data.strip() if form.phone.data else None
        student.address = form.address.data.strip() if form.address.data else None
        student.guardian_name = form.guardian_name.data.strip()
        student.guardian_relation = form.guardian_relation.data.strip()
        student.guardian_phone = form.guardian_phone.data.strip()
        student.guardian_email = (
            form.guardian_email.data.strip().lower()
            if form.guardian_email.data
            else None
        )

        try:
            db.session.commit()
            flash(f"Updated record for {student.full_name}.", "success")
            return redirect(url_for("student.get_student", student_id=student.id))
        except IntegrityError:
            db.session.rollback()
            flash("Update failed due to a duplicate value.", "danger")

    elif request.method == "GET":
        form.username.data = student.user.username
        form.email.data = student.user.email
        form.roll_number.data = student.roll_number
        form.admission_number.data = student.admission_number
        form.admission_date.data = student.admission_date
        form.grade_level.data = student.grade_level
        form.section.data = student.section
        form.first_name.data = student.first_name
        form.last_name.data = student.last_name
        form.date_of_birth.data = student.date_of_birth
        form.gender.data = student.gender.name
        form.phone.data = student.phone
        form.address.data = student.address
        form.guardian_name.data = student.guardian_name
        form.guardian_relation.data = student.guardian_relation
        form.guardian_phone.data = student.guardian_phone
        form.guardian_email.data = student.guardian_email

    return render_template(
        "students/edit.html",
        form=form,
        student=student,
        title=f"Edit {student.full_name}",
        badge="Edit Student",
        endpoint=f"/students/{student.id}/edit",
    )


@student_bp.route(
    "/<int:student_id>", methods=["DELETE"], endpoint="delete_student_api"
)
@student_bp.route("/<int:student_id>/delete", methods=["POST"])
@login_required
def delete_student(student_id):
    if not current_user.is_admin:
        abort(403)

    student = db.session.get(Student, student_id)
    if not student:
        abort(404)

    full_name = student.full_name
    # Delete the parent User so both User & Student profile are removed cleanly (via cascade)
    db.session.delete(student.user)
    db.session.commit()

    if (
        request.method == "DELETE"
        or request.accept_mimetypes.best == "application/json"
    ):
        return jsonify({"message": f"Student {full_name} deleted"})

    flash(f"Student {full_name} and their portal account have been deleted.", "info")
    return redirect(url_for("student.students_collection"))


@student_bp.route("/<int:student_id>/guardians", methods=["GET", "POST"])
@login_required
def manage_student_guardians(student_id):
    student = db.session.get(Student, student_id)
    if not student:
        abort(404)

    is_owner = (
        current_user.student_profile and current_user.student_profile.id == student.id
    )
    if not (current_user.is_admin or current_user.is_teacher or is_owner):
        abort(403)

    can_edit = current_user.is_admin or is_owner
    form = GuardianForm()

    if request.method == "POST":
        if not can_edit:
            abort(403)

        if form.validate_on_submit():
            student.guardian_name = form.guardian_name.data.strip()
            student.guardian_relation = form.guardian_relation.data
            student.guardian_phone = form.guardian_phone.data.strip()
            student.guardian_email = (
                form.guardian_email.data.strip().lower()
                if form.guardian_email.data
                else None
            )

            db.session.commit()
            flash("Guardian information updated successfully!", "success")
            return redirect(
                url_for("student.manage_student_guardians", student_id=student.id)
            )
        else:
            flash("Please fix the errors below.", "danger")

    elif request.method == "GET":
        form.guardian_name.data = student.guardian_name
        form.guardian_relation.data = student.guardian_relation
        form.guardian_phone.data = student.guardian_phone
        form.guardian_email.data = student.guardian_email

    return render_template(
        "students/guardians.html",
        student=student,
        form=form,
        can_edit=can_edit,
        title=f"Guardian Details — {student.full_name}",
        badge="Guardian Info",
        endpoint=f"/students/{student.id}/guardians",
    )


CSV_HEADERS = [
    "username",
    "email",
    "password",
    "roll_number",
    "admission_number",
    "admission_date",
    "grade_level",
    "section",
    "first_name",
    "last_name",
    "date_of_birth",
    "gender",
    "phone",
    "address",
    "guardian_name",
    "guardian_relation",
    "guardian_phone",
    "guardian_email",
]


@student_bp.route("/bulk/sample-csv", methods=["GET"])
@login_required
def download_sample_csv():
    if not current_user.is_admin:
        abort(403)

    output = io.StringIO()
    writer = csv.writer(output)
    writer.writerow(CSV_HEADERS)

    students = Student.query.join(User).order_by(Student.roll_number.asc()).all()

    if students:
        for s in students:
            writer.writerow(
                [
                    s.user.username,
                    s.user.email,
                    "ChangeMe@123",  # Passwords are hashed in DB, so provide a default placeholder
                    s.roll_number,
                    s.admission_number,
                    s.admission_date.strftime("%Y-%m-%d") if s.admission_date else "",
                    s.grade_level,
                    s.section or "",
                    s.first_name,
                    s.last_name,
                    s.date_of_birth.strftime("%Y-%m-%d") if s.date_of_birth else "",
                    s.gender.name if s.gender else "",
                    s.phone or "",
                    s.address or "",
                    s.guardian_name,
                    s.guardian_relation,
                    s.guardian_phone,
                    s.guardian_email or "",
                ]
            )
    else:
        # Fallback sample row if no students exist in DB yet
        writer.writerow(
            [
                "aarav_patel",
                "aarav@eduflow.com",
                "Pass@123",
                "STU2026003",
                "ADM-2026-003",
                "2026-04-01",
                "Grade 10",
                "A",
                "Aarav",
                "Patel",
                "2010-05-14",
                "MALE",
                "9876543230",
                "Dwarka, New Delhi",
                "Rajesh Patel",
                "Father",
                "9876543231",
                "rajesh@example.com",
            ]
        )

    return Response(
        output.getvalue(),
        mimetype="text/csv",
        headers={"Content-Disposition": "attachment; filename=students_export.csv"},
    )


@student_bp.route("/bulk", methods=["GET", "POST"])
@login_required
def bulk_create_students():
    if not current_user.is_admin:
        abort(403)

    form = BulkUploadForm()
    created_count = 0
    errors = []

    if form.validate_on_submit():
        raw_bytes = form.csv_file.data.read()
        try:
            text_stream = io.StringIO(
                raw_bytes.decode("utf-8-sig")
            )  # utf-8-sig handles Excel BOM cleanly
        except UnicodeDecodeError:
            flash("Invalid file encoding. Please save your CSV as UTF-8.", "danger")
            return render_template(
                "students/bulk.html", form=form, title="Bulk Import Students"
            )

        reader = csv.DictReader(text_stream)

        # Verify required headers exist
        missing_cols = [
            col
            for col in [
                "username",
                "email",
                "roll_number",
                "admission_number",
                "grade_level",
                "first_name",
                "last_name",
                "date_of_birth",
                "gender",
                "guardian_name",
                "guardian_phone",
            ]
            if col not in (reader.fieldnames or [])
        ]
        if missing_cols:
            flash(f"Missing required CSV columns: {', '.join(missing_cols)}", "danger")
            return render_template(
                "students/bulk.html", form=form, title="Bulk Import Students"
            )

        for row_num, row in enumerate(reader, start=2):  # Row 1 is header
            try:
                username = (row.get("username") or "").strip()
                email = (row.get("email") or "").strip().lower()
                password = (row.get("password") or "Student@123").strip()
                roll_number = (row.get("roll_number") or "").strip()
                admission_number = (row.get("admission_number") or "").strip()
                grade_level = (row.get("grade_level") or "").strip()
                section = (row.get("section") or "").strip() or None
                first_name = (row.get("first_name") or "").strip()
                last_name = (row.get("last_name") or "").strip()
                gender_str = (row.get("gender") or "").strip().upper()
                guardian_name = (row.get("guardian_name") or "").strip()
                guardian_relation = (row.get("guardian_relation") or "Parent").strip()
                guardian_phone = (row.get("guardian_phone") or "").strip()

                # Specific duplicate checks before inserting
                if User.query.filter_by(username=username).first():
                    errors.append(
                        f"Row {row_num} ({roll_number}): Username '{username}' already exists."
                    )
                    continue
                if User.query.filter_by(email=email).first():
                    errors.append(
                        f"Row {row_num} ({roll_number}): Email '{email}' is already registered."
                    )
                    continue
                if Student.query.filter_by(roll_number=roll_number).first():
                    errors.append(
                        f"Row {row_num} ({roll_number}): Roll number '{roll_number}' already exists."
                    )
                    continue
                if Student.query.filter_by(admission_number=admission_number).first():
                    errors.append(
                        f"Row {row_num} ({roll_number}): Admission number '{admission_number}' already exists."
                    )
                    continue

                if not all(
                    [
                        username,
                        email,
                        roll_number,
                        admission_number,
                        grade_level,
                        first_name,
                        last_name,
                        gender_str,
                        guardian_name,
                        guardian_phone,
                    ]
                ):
                    errors.append(
                        f"Row {row_num}: Missing one or more required fields."
                    )
                    continue

                if gender_str not in Gender.__members__:
                    errors.append(
                        f"Row {row_num} ({roll_number}): Invalid gender '{gender_str}'. Use MALE, FEMALE, or OTHER."
                    )
                    continue

                dob = datetime.strptime(
                    (row.get("date_of_birth") or "").strip(), "%Y-%m-%d"
                ).date()
                adm_raw = (row.get("admission_date") or "").strip()
                adm_date = (
                    datetime.strptime(adm_raw, "%Y-%m-%d").date()
                    if adm_raw
                    else date.today()
                )

                # Use savepoint so a single row error doesn't roll back previous valid rows
                with db.session.begin_nested():
                    user = User(
                        username=username,
                        email=email,
                        role=UserRole.STUDENT,
                        account_status=AccountStatus.ACTIVE,
                    )
                    user.set_password(password)
                    db.session.add(user)
                    db.session.flush()

                    student = Student(
                        user_id=user.id,
                        roll_number=roll_number,
                        admission_number=admission_number,
                        admission_date=adm_date,
                        grade_level=grade_level,
                        section=section,
                        first_name=first_name,
                        last_name=last_name,
                        date_of_birth=dob,
                        gender=Gender[gender_str],
                        phone=(row.get("phone") or "").strip() or None,
                        address=(row.get("address") or "").strip() or None,
                        guardian_name=guardian_name,
                        guardian_relation=guardian_relation,
                        guardian_phone=guardian_phone,
                        guardian_email=(row.get("guardian_email") or "").strip().lower()
                        or None,
                    )
                    db.session.add(student)

                created_count += 1

            except ValueError as ve:
                errors.append(
                    f"Row {row_num}: Invalid date format ({ve}). Use YYYY-MM-DD."
                )
            except IntegrityError:
                errors.append(
                    f"Row {row_num} ({row.get('roll_number')}): Duplicate username, email, roll number, or admission number."
                )
            except Exception as e:
                errors.append(f"Row {row_num}: Unexpected error ({e}).")

        if created_count > 0:
            db.session.commit()
            flash(f"Successfully imported {created_count} student(s)!", "success")
        elif not errors:
            flash("The uploaded CSV file had no data rows.", "warning")

    return render_template(
        "students/bulk.html",
        form=form,
        created_count=created_count,
        errors=errors,
        title="Bulk Import Students",
        badge="CSV Import",
        endpoint="/students/bulk",
    )


@student_bp.route("/me/leave-requests", methods=["GET", "POST"])
@login_required
def manage_my_leave_requests():
    student = current_user.student_profile
    if not student:
        flash("No student profile is linked to your account.", "warning")
        return redirect(url_for("main.home"))

    form = LeaveRequestForm()

    if form.validate_on_submit():
        leave = LeaveRequest(
            student_id=student.id,
            leave_type=LeaveType[form.leave_type.data],
            start_date=form.start_date.data,
            end_date=form.end_date.data,
            reason=form.reason.data.strip(),
            status=LeaveStatus.PENDING,
        )
        db.session.add(leave)
        db.session.commit()
        flash("Leave request submitted! It is now awaiting approval.", "success")
        return redirect(url_for("student.manage_my_leave_requests"))

    return render_template(
        "students/leave_requests.html",
        student=student,
        leaves=student.leave_requests,
        form=form,
        title="My Leave Requests",
        badge="Student Portal",
        endpoint="/students/me/leave-requests",
    )


@student_bp.route("/me/leave-requests/<int:leave_id>/cancel", methods=["POST"])
@login_required
def cancel_my_leave_request(leave_id):
    student = current_user.student_profile
    if not student:
        abort(403)

    leave = db.session.get(LeaveRequest, leave_id)
    if not leave or leave.student_id != student.id:
        abort(404)

    if leave.status != LeaveStatus.PENDING:
        flash("Only pending leave requests can be cancelled.", "warning")
        return redirect(url_for("student.manage_my_leave_requests"))

    db.session.delete(leave)
    db.session.commit()
    flash("Pending leave request cancelled.", "info")
    return redirect(url_for("student.manage_my_leave_requests"))


@student_bp.route("/<int:student_id>/courses", methods=["GET", "POST"])
@login_required
def student_courses(student_id):
    student = db.session.get(Student, student_id)
    if not student:
        abort(404)

    is_owner = (
        current_user.student_profile and current_user.student_profile.id == student.id
    )
    if not (current_user.is_admin or current_user.is_teacher or is_owner):
        abort(403)

    can_manage = current_user.is_admin or is_owner

    # Active enrollments for this student
    active_enrollments = (
        Enrollment.query.join(Course)
        .filter(
            Enrollment.student_id == student.id,
            Enrollment.status == EnrollmentStatus.ENROLLED,
        )
        .order_by(Course.code.asc())
        .all()
    )
    enrolled_course_ids = {e.course_id for e in active_enrollments}

    # Available active courses not yet enrolled in
    available_courses = (
        Course.query.filter(
            Course.is_active.is_(True), ~Course.id.in_(enrolled_course_ids)
        )
        .order_by(Course.code.asc())
        .all()
    )

    form = EnrollCourseForm()
    form.course_id.choices = [
        (c.id, f"{c.code} — {c.name} ({c.credits} Credits)") for c in available_courses
    ]

    if request.method == "POST":
        if not can_manage:
            abort(403)

        if form.validate_on_submit():
            course = db.session.get(Course, form.course_id.data)
            if not course or not course.is_active:
                flash("Selected course is unavailable.", "danger")
                return redirect(
                    url_for("student.student_courses", student_id=student.id)
                )

            # Check if an old DROPPED enrollment exists; if so, reactivate it
            existing = Enrollment.query.filter_by(
                student_id=student.id, course_id=course.id
            ).first()
            if existing:
                if existing.status == EnrollmentStatus.ENROLLED:
                    flash(f"Already enrolled in {course.name}.", "warning")
                else:
                    existing.status = EnrollmentStatus.ENROLLED
                    db.session.commit()
                    flash(f"Re-enrolled in {course.code} — {course.name}!", "success")
            else:
                enrollment = Enrollment(
                    student_id=student.id,
                    course_id=course.id,
                    status=EnrollmentStatus.ENROLLED,
                )
                db.session.add(enrollment)
                db.session.commit()
                flash(f"Enrolled in {course.code} — {course.name}!", "success")

            return redirect(url_for("student.student_courses", student_id=student.id))

    total_credits = sum(e.course.credits for e in active_enrollments)

    return render_template(
        "students/courses.html",
        student=student,
        enrollments=active_enrollments,
        total_credits=total_credits,
        form=form,
        has_available_courses=len(available_courses) > 0,
        can_manage=can_manage,
        title=f"Courses — {student.full_name}",
        badge="Course Enrollment",
        endpoint=f"/students/{student.id}/courses",
    )


@student_bp.route(
    "/<int:student_id>/courses/<int:course_id>",
    methods=["DELETE"],
    endpoint="drop_student_course_api",
)
@student_bp.route("/<int:student_id>/courses/<int:course_id>/drop", methods=["POST"])
@login_required
def drop_student_course(student_id, course_id):
    student = db.session.get(Student, student_id)
    if not student:
        abort(404)

    is_owner = (
        current_user.student_profile and current_user.student_profile.id == student.id
    )
    if not (current_user.is_admin or is_owner):
        abort(403)

    enrollment = Enrollment.query.filter_by(
        student_id=student.id,
        course_id=course_id,
        status=EnrollmentStatus.ENROLLED,
    ).first()

    if not enrollment:
        if request.method == "DELETE":
            return jsonify({"error": "Active enrollment not found"}), 404
        flash("Active course enrollment not found.", "warning")
        return redirect(url_for("student.student_courses", student_id=student.id))

    course_name = f"{enrollment.course.code} — {enrollment.course.name}"
    enrollment.status = EnrollmentStatus.DROPPED
    db.session.commit()

    if (
        request.method == "DELETE"
        or request.accept_mimetypes.best == "application/json"
    ):
        return jsonify({"message": f"Dropped {course_name}"})

    flash(f"Dropped {course_name}.", "info")
    return redirect(url_for("student.student_courses", student_id=student.id))


@student_bp.route("/me/timetable", methods=["GET"])
@login_required
def get_my_timetable():
    student = current_user.student_profile
    if not student:
        flash("No student profile is linked to your account.", "warning")
        return redirect(url_for("main.home"))

    # Get all active course IDs for this student
    enrolled_course_ids = [
        e.course_id
        for e in Enrollment.query.filter_by(
            student_id=student.id, status=EnrollmentStatus.ENROLLED
        ).all()
    ]

    slots = []
    if enrolled_course_ids:
        slots = (
            TimetableSlot.query.join(Course)
            .filter(TimetableSlot.course_id.in_(enrolled_course_ids))
            .order_by(TimetableSlot.day_of_week.asc(), TimetableSlot.start_time.asc())
            .all()
        )

    # Group slots by DayOfWeek (Monday to Saturday)
    schedule = {day: [] for day in DayOfWeek}
    for slot in slots:
        schedule[slot.day_of_week].append(slot)

    today_idx = datetime.now().weekday()  # 0 = Monday ... 6 = Sunday

    return render_template(
        "students/timetable.html",
        student=student,
        schedule=schedule,
        today_idx=today_idx,
        has_courses=len(enrolled_course_ids) > 0,
        title="My Weekly Timetable",
        badge="Student Portal",
        endpoint="/students/me/timetable",
    )


@student_bp.route("/<int:student_id>/attendance", methods=["GET", "POST"])
@login_required
def student_attendance(student_id):
    student = db.session.get(Student, student_id)
    if not student:
        abort(404)

    is_owner = (
        current_user.student_profile and current_user.student_profile.id == student.id
    )
    if not (current_user.is_admin or current_user.is_teacher or is_owner):
        abort(403)

    can_mark = current_user.is_admin or current_user.is_teacher

    # Populate course dropdown with the student's enrolled courses
    enrolled_courses = (
        Course.query.join(Enrollment)
        .filter(
            Enrollment.student_id == student.id,
            Enrollment.status == EnrollmentStatus.ENROLLED,
        )
        .order_by(Course.code.asc())
        .all()
    )

    form = MarkAttendanceForm()
    form.course_id.choices = [(c.id, f"{c.code} — {c.name}") for c in enrolled_courses]

    if request.method == "POST":
        if not can_mark:
            abort(403)

        if form.validate_on_submit():
            # Upsert: update existing record if same student + course + date already exists
            record = AttendanceRecord.query.filter_by(
                student_id=student.id,
                course_id=form.course_id.data,
                date=form.date.data,
            ).first()

            if record:
                record.status = AttendanceStatus[form.status.data]
                record.remarks = (
                    form.remarks.data.strip() if form.remarks.data else None
                )
                record.marked_by_id = current_user.id
                flash("Existing attendance record updated.", "info")
            else:
                record = AttendanceRecord(
                    student_id=student.id,
                    course_id=form.course_id.data,
                    date=form.date.data,
                    status=AttendanceStatus[form.status.data],
                    remarks=form.remarks.data.strip() if form.remarks.data else None,
                    marked_by_id=current_user.id,
                )
                db.session.add(record)
                flash("Attendance recorded successfully!", "success")

            db.session.commit()
            return redirect(
                url_for("student.student_attendance", student_id=student.id)
            )
        else:
            flash("Please check the attendance form fields.", "danger")

    # Calculate summary metrics
    records = student.attendance_records
    total_classes = len(records)
    present_count = sum(1 for r in records if r.status == AttendanceStatus.PRESENT)
    late_count = sum(1 for r in records if r.status == AttendanceStatus.LATE)
    absent_count = sum(1 for r in records if r.status == AttendanceStatus.ABSENT)
    excused_count = sum(1 for r in records if r.status == AttendanceStatus.EXCUSED)

    # Count PRESENT and LATE as attended
    attended = present_count + late_count
    attendance_pct = (
        round((attended / total_classes) * 100, 1) if total_classes > 0 else 0.0
    )

    return render_template(
        "students/attendance.html",
        student=student,
        records=records,
        stats={
            "total": total_classes,
            "present": present_count,
            "late": late_count,
            "absent": absent_count,
            "excused": excused_count,
            "percentage": attendance_pct,
        },
        form=form,
        has_courses=len(enrolled_courses) > 0,
        can_mark=can_mark,
        title=f"Attendance — {student.full_name}",
        badge="Attendance Tracker",
        endpoint=f"/students/{student.id}/attendance",
    )


@student_bp.route("/<int:student_id>/grades", methods=["GET", "POST"])
@login_required
def student_grades(student_id):
    student = db.session.get(Student, student_id)
    if not student:
        abort(404)

    is_owner = (
        current_user.student_profile and current_user.student_profile.id == student.id
    )
    if not (current_user.is_admin or current_user.is_teacher or is_owner):
        abort(403)

    can_grade = current_user.is_admin or current_user.is_teacher

    enrolled_courses = (
        Course.query.join(Enrollment)
        .filter(
            Enrollment.student_id == student.id,
            Enrollment.status == EnrollmentStatus.ENROLLED,
        )
        .order_by(Course.code.asc())
        .all()
    )

    form = GradeEntryForm()
    form.course_id.choices = [(c.id, f"{c.code} — {c.name}") for c in enrolled_courses]

    if request.method == "POST":
        if not can_grade:
            abort(403)

        if form.validate_on_submit():
            # Upsert: update if same student + course + term + assessment_type already exists
            record = GradeRecord.query.filter_by(
                student_id=student.id,
                course_id=form.course_id.data,
                term=form.term.data.strip(),
                assessment_type=AssessmentType[form.assessment_type.data],
            ).first()

            if record:
                record.marks_obtained = form.marks_obtained.data
                record.max_marks = form.max_marks.data
                record.remarks = (
                    form.remarks.data.strip() if form.remarks.data else None
                )
                record.graded_by_id = current_user.id
                flash("Existing grade record updated.", "info")
            else:
                record = GradeRecord(
                    student_id=student.id,
                    course_id=form.course_id.data,
                    term=form.term.data.strip(),
                    assessment_type=AssessmentType[form.assessment_type.data],
                    marks_obtained=form.marks_obtained.data,
                    max_marks=form.max_marks.data,
                    remarks=form.remarks.data.strip() if form.remarks.data else None,
                    graded_by_id=current_user.id,
                )
                db.session.add(record)
                flash("Grade recorded successfully!", "success")

            notify_user(
                user_id=student.user_id,
                title=f"New Marks Posted: {record.course.code}",
                message=f"{record.assessment_type.value.title()} ({record.term}): {record.marks_obtained}/{record.max_marks} ({record.letter_grade}).",
                link=url_for("student.student_grades", student_id=student.id),
            )

            db.session.commit()
            return redirect(url_for("student.student_grades", student_id=student.id))
        else:
            flash("Please fix the errors in the marks entry form.", "danger")

    records = student.grade_records
    avg_pct = (
        round(sum(r.percentage for r in records) / len(records), 1) if records else 0.0
    )

    return render_template(
        "students/grades.html",
        student=student,
        records=records,
        avg_pct=avg_pct,
        form=form,
        has_courses=len(enrolled_courses) > 0,
        can_grade=can_grade,
        title=f"Grades & Marks — {student.full_name}",
        badge="Academic Performance",
        endpoint=f"/students/{student.id}/grades",
    )


@student_bp.route("/<int:student_id>/marks", methods=["GET", "POST"])
@login_required
def student_marks(student_id):
    return student_grades(student_id)


@student_bp.route("/<int:student_id>/transcript", methods=["GET"])
@login_required
def get_student_transcript(student_id):
    student = db.session.get(Student, student_id)
    if not student:
        abort(404)

    is_owner = (
        current_user.student_profile and current_user.student_profile.id == student.id
    )
    if not (current_user.is_admin or current_user.is_teacher or is_owner):
        abort(403)

    # Group grade records by Term and calculate credit-weighted CGPA
    terms = {}
    total_weighted_points = 0.0
    total_credits = 0

    for rec in student.grade_records:
        terms.setdefault(rec.term, []).append(rec)
        credits = rec.course.credits or 0
        total_weighted_points += rec.grade_points * credits
        total_credits += credits

    cgpa = round(total_weighted_points / total_credits, 2) if total_credits > 0 else 0.0

    return render_template(
        "students/transcript.html",
        student=student,
        terms=terms,
        cgpa=cgpa,
        total_credits=total_credits,
        title=f"Academic Transcript — {student.full_name}",
        badge="Official Transcript",
        endpoint=f"/students/{student.id}/transcript",
    )


@student_bp.route("/<int:student_id>/fees", methods=["GET", "POST"])
@login_required
def get_student_fees(student_id):
    student = db.session.get(Student, student_id)
    if not student:
        abort(404)

    is_owner = (
        current_user.student_profile and current_user.student_profile.id == student.id
    )
    if not (current_user.is_admin or is_owner):
        abort(403)

    form = FeeInvoiceForm()

    if request.method == "POST":
        if not current_user.is_admin:
            abort(403)

        if form.validate_on_submit():
            invoice = StudentFee(
                student_id=student.id,
                invoice_number=form.invoice_number.data.strip(),
                title=form.title.data.strip(),
                academic_term=form.academic_term.data.strip(),
                amount_due=form.amount_due.data,
                amount_paid=0.0,
                due_date=form.due_date.data,
            )
            invoice.refresh_status()
            db.session.add(invoice)
            notify_user(
                user_id=student.user_id,
                title=f"New Fee Invoice: {invoice.invoice_number}",
                message=f"{invoice.title} (₹{invoice.amount_due:,.2f}) is due on {invoice.due_date.strftime('%d %b %Y')}.",
                link=url_for("student.get_student_fees", student_id=student.id),
            )

            db.session.commit()
            flash(f"Invoice {invoice.invoice_number} created!", "success")
            return redirect(url_for("student.get_student_fees", student_id=student.id))
        else:
            flash("Please check the fee invoice form fields.", "danger")

    invoices = student.fee_invoices
    total_billed = round(sum(inv.amount_due for inv in invoices), 2)
    total_paid = round(sum(inv.amount_paid for inv in invoices), 2)
    total_balance = round(sum(inv.balance_due for inv in invoices), 2)

    return render_template(
        "students/fees.html",
        student=student,
        invoices=invoices,
        summary={
            "billed": total_billed,
            "paid": total_paid,
            "balance": total_balance,
        },
        form=form,
        title=f"Fee Ledger — {student.full_name}",
        badge="Fee Management",
        endpoint=f"/students/{student.id}/fees",
    )


@student_bp.route("/<int:student_id>/fees/<int:fee_id>/pay", methods=["POST"])
@login_required
def record_fee_payment(student_id, fee_id):
    if not current_user.is_admin:
        abort(403)

    invoice = db.session.get(StudentFee, fee_id)
    if not invoice or invoice.student_id != student_id:
        abort(404)

    method = (request.form.get("payment_method") or "Online / UPI").strip()
    invoice.amount_paid = invoice.amount_due
    invoice.paid_date = datetime.now(UTC).date()
    invoice.payment_method = method
    invoice.refresh_status()

    db.session.commit()
    flash(f"Payment recorded for invoice {invoice.invoice_number}!", "success")
    return redirect(url_for("student.get_student_fees", student_id=student_id))


def _save_assignment_file(file_storage, old_filename=None):
    random_hex = secrets.token_hex(8)
    safe_name = secure_filename(file_storage.filename)
    stored_name = f"{random_hex}_{safe_name}"

    upload_dir = os.path.join(current_app.root_path, "static", "upload", "assignments")
    os.makedirs(upload_dir, exist_ok=True)
    file_storage.save(os.path.join(upload_dir, stored_name))

    if old_filename:
        old_path = os.path.join(upload_dir, old_filename)
        if os.path.exists(old_path):
            os.remove(old_path)

    return stored_name


@student_bp.route("/me/assignments", methods=["GET"])
@login_required
def get_my_assignments():
    student = current_user.student_profile
    if not student:
        flash("No student profile is linked to your account.", "warning")
        return redirect(url_for("main.home"))

    enrolled_course_ids = [
        e.course_id
        for e in Enrollment.query.filter_by(
            student_id=student.id, status=EnrollmentStatus.ENROLLED
        ).all()
    ]

    assignments = []
    if enrolled_course_ids:
        assignments = (
            Assignment.query.filter(Assignment.course_id.in_(enrolled_course_ids))
            .order_by(Assignment.due_date.asc())
            .all()
        )

    submissions_map = {s.assignment_id: s for s in student.assignment_submissions}

    return render_template(
        "students/assignments.html",
        student=student,
        assignments=assignments,
        submissions_map=submissions_map,
        now=datetime.now(UTC).replace(tzinfo=None),
        title="My Assignments",
        badge="Student Portal",
        endpoint="/students/me/assignments",
    )


@student_bp.route("/assignments/<int:assignment_id>/submit", methods=["GET", "POST"])
@login_required
def submit_assignment(assignment_id):
    student = current_user.student_profile
    if not student:
        if request.accept_mimetypes.best == "application/json":
            return jsonify({"error": "Student profile required"}), 403
        flash("Only student accounts can submit assignments.", "warning")
        return redirect(url_for("main.home"))

    assignment = db.session.get(Assignment, assignment_id)
    if not assignment:
        abort(404)

    # Verify student is actively enrolled in this assignment's course
    is_enrolled = Enrollment.query.filter_by(
        student_id=student.id,
        course_id=assignment.course_id,
        status=EnrollmentStatus.ENROLLED,
    ).first()
    if not is_enrolled:
        abort(403)

    existing_sub = AssignmentSubmission.query.filter_by(
        assignment_id=assignment.id,
        student_id=student.id,
    ).first()

    form = AssignmentSubmissionForm()

    if form.validate_on_submit():
        if existing_sub and existing_sub.status == SubmissionStatus.GRADED:
            flash(
                "This assignment has already been graded and cannot be resubmitted.",
                "warning",
            )
            return redirect(
                url_for("student.submit_assignment", assignment_id=assignment.id)
            )

        now_utc = datetime.now(UTC).replace(tzinfo=None)
        sub_status = (
            SubmissionStatus.LATE
            if now_utc > assignment.due_date
            else SubmissionStatus.SUBMITTED
        )

        saved_file = existing_sub.file_path if existing_sub else None
        if form.attachment.data and form.attachment.data.filename:
            saved_file = _save_assignment_file(
                form.attachment.data, old_filename=saved_file
            )

        text_val = (
            form.submission_text.data.strip() if form.submission_text.data else None
        )

        if existing_sub:
            existing_sub.submission_text = text_val
            existing_sub.file_path = saved_file
            existing_sub.status = sub_status
        else:
            existing_sub = AssignmentSubmission(
                assignment_id=assignment.id,
                student_id=student.id,
                submission_text=text_val,
                file_path=saved_file,
                status=sub_status,
            )
            db.session.add(existing_sub)

        db.session.commit()

        if request.accept_mimetypes.best == "application/json":
            return jsonify(
                {
                    "message": f"Assignment {assignment.id} submitted",
                    "status": sub_status.value,
                }
            )

        flash(f"Assignment submitted ({sub_status.value})!", "success")
        return redirect(url_for("student.get_my_assignments"))

    elif request.method == "GET" and existing_sub:
        form.submission_text.data = existing_sub.submission_text

    return render_template(
        "students/submit_assignment.html",
        student=student,
        assignment=assignment,
        submission=existing_sub,
        form=form,
        title=f"Submit: {assignment.title}",
        badge="Assignment Portal",
        endpoint=f"/students/assignments/{assignment.id}/submit",
    )
