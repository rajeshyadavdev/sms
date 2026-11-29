from datetime import UTC, datetime

from flask import (
    Blueprint,
    Response,
    abort,
    flash,
    jsonify,
    redirect,
    render_template,
    request,
    url_for,
)
from flask_login import current_user, login_required

from app.course.forms import EnrollCourseForm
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
from app.student.repositories import (
    StudentEnrollmentRepository,
    StudentRepository,
)
from app.student.services import StudentError, StudentService

student_bp = Blueprint("student", __name__, url_prefix="/students")


@student_bp.route("/me", methods=["GET"])
@login_required
def get_my_profile():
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
                "grade_level": student.grade_level.value
                if student.grade_level
                else None,
                "section": student.section.value if student.section else None,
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
    try:
        student, _ = StudentService.get_student_with_access(current_user, student_id)
    except LookupError:
        abort(404)
    except PermissionError:
        abort(403)

    if request.accept_mimetypes.best == "application/json":
        return jsonify(
            {
                "id": student.id,
                "roll_number": student.roll_number,
                "full_name": student.full_name,
                "email": student.user.email,
                "grade_level": student.grade_level.value
                if student.grade_level
                else None,
                "section": student.section.value if student.section else None,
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
    if not (current_user.is_admin or current_user.is_teacher):
        abort(403)

    form = StudentForm()
    if request.method == "POST":
        if not current_user.is_admin:
            abort(403)

        if form.validate_on_submit():
            try:
                student = StudentService.enroll_new_student(form.data)
                flash(f"Student {student.full_name} enrolled successfully!", "success")
                return redirect(url_for("student.students_collection"))
            except StudentError as exc:
                flash(str(exc), exc.category)
        else:
            flash("Please fix the errors in the enrollment form below.", "danger")

    page = request.args.get("page", 1, type=int)
    search_query = request.args.get("q", "", type=str).strip()
    pagination = StudentRepository.get_paginated(
        page=page, per_page=10, search_query=search_query
    )

    return render_template(
        "students/index.html",
        students=pagination.items,
        pagination=pagination,
        search_query=search_query,
        form=form,
        show_form=(request.method == "POST"),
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

    student = StudentRepository.get_by_id(student_id)
    if not student:
        abort(404)

    if request.method in ["PUT", "PATCH"]:
        try:
            StudentService.update_student_partial(
                student, request.get_json(silent=True) or {}
            )
            return jsonify(
                {"message": f"Student {student.full_name} updated", "id": student.id}
            )
        except StudentError as exc:
            return jsonify({"error": str(exc)}), 400

    form = EditStudentForm(student=student)
    if form.validate_on_submit():
        try:
            StudentService.update_student_from_form(student, form.data)
            flash(f"Updated record for {student.full_name}.", "success")
            return redirect(url_for("student.get_student", student_id=student.id))
        except StudentError as exc:
            flash(str(exc), exc.category)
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

    try:
        full_name = StudentService.delete_student(student_id)
    except LookupError:
        abort(404)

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
    try:
        student, is_owner = StudentService.get_student_with_access(
            current_user, student_id
        )
    except LookupError:
        abort(404)
    except PermissionError:
        abort(403)

    can_edit = current_user.is_admin or is_owner
    form = GuardianForm()

    if request.method == "POST":
        if not can_edit:
            abort(403)
        if form.validate_on_submit():
            StudentService.update_guardians(student, form.data)
            flash("Guardian information updated successfully!", "success")
            return redirect(
                url_for("student.manage_student_guardians", student_id=student.id)
            )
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


@student_bp.route("/bulk/sample-csv", methods=["GET"])
@login_required
def download_sample_csv():
    if not current_user.is_admin:
        abort(403)
    csv_text = StudentService.generate_students_csv()
    return Response(
        csv_text,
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
        try:
            created_count, errors = StudentService.bulk_import_students(
                form.csv_file.data.read()
            )
            if created_count > 0:
                flash(f"Successfully imported {created_count} student(s)!", "success")
            elif not errors:
                flash("The uploaded CSV file had no data rows.", "warning")
        except StudentError as exc:
            flash(str(exc), exc.category)
            return render_template(
                "students/bulk.html", form=form, title="Bulk Import Students"
            )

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
        StudentService.create_leave_request(
            student=student,
            leave_type=form.leave_type.data,
            start_date=form.start_date.data,
            end_date=form.end_date.data,
            reason=form.reason.data,
        )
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
    try:
        StudentService.cancel_leave_request(student.id, leave_id)
        flash("Pending leave request cancelled.", "info")
    except LookupError:
        abort(404)
    except StudentError as exc:
        flash(str(exc), exc.category)
    return redirect(url_for("student.manage_my_leave_requests"))


@student_bp.route("/<int:student_id>/courses", methods=["GET", "POST"])
@login_required
def student_courses(student_id):
    try:
        student, is_owner = StudentService.get_student_with_access(
            current_user, student_id
        )
    except LookupError:
        abort(404)
    except PermissionError:
        abort(403)

    can_manage = current_user.is_admin or is_owner
    active_enrollments = StudentEnrollmentRepository.get_active_with_courses(student.id)
    enrolled_course_ids = {e.course_id for e in active_enrollments}
    available_courses = StudentEnrollmentRepository.get_available_courses(
        enrolled_course_ids
    )

    form = EnrollCourseForm()
    form.course_id.choices = [
        (c.id, f"{c.code} — {c.name} ({c.credits} Credits)") for c in available_courses
    ]

    if request.method == "POST":
        if not can_manage:
            abort(403)
        if form.validate_on_submit():
            try:
                msg, category = StudentService.enroll_student_in_course(
                    student, form.course_id.data
                )
                flash(msg, category)
            except StudentError as exc:
                flash(str(exc), exc.category)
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
    try:
        StudentService.get_student_with_access(
            current_user, student_id, require_owner_or_admin=True
        )
        course_name = StudentService.drop_student_course(student_id, course_id)
    except LookupError:
        if request.method == "DELETE":
            return jsonify({"error": "Active enrollment not found"}), 404
        flash("Active course enrollment not found.", "warning")
        return redirect(url_for("student.student_courses", student_id=student_id))
    except PermissionError:
        abort(403)

    if (
        request.method == "DELETE"
        or request.accept_mimetypes.best == "application/json"
    ):
        return jsonify({"message": f"Dropped {course_name}"})

    flash(f"Dropped {course_name}.", "info")
    return redirect(url_for("student.student_courses", student_id=student_id))


@student_bp.route("/me/timetable", methods=["GET"])
@login_required
def get_my_timetable():
    student = current_user.student_profile
    if not student:
        flash("No student profile is linked to your account.", "warning")
        return redirect(url_for("main.home"))

    schedule, has_courses = StudentService.get_weekly_timetable(student)
    return render_template(
        "students/timetable.html",
        student=student,
        schedule=schedule,
        today_idx=datetime.now().weekday(),
        has_courses=has_courses,
        title="My Weekly Timetable",
        badge="Student Portal",
        endpoint="/students/me/timetable",
    )


@student_bp.route("/<int:student_id>/attendance", methods=["GET", "POST"])
@login_required
def student_attendance(student_id):
    try:
        student, _ = StudentService.get_student_with_access(current_user, student_id)
    except LookupError:
        abort(404)
    except PermissionError:
        abort(403)

    can_mark = current_user.is_admin or current_user.is_teacher
    enrolled_courses = StudentEnrollmentRepository.get_enrolled_courses(student.id)

    form = MarkAttendanceForm()
    form.course_id.choices = [(c.id, f"{c.code} — {c.name}") for c in enrolled_courses]

    if request.method == "POST":
        if not can_mark:
            abort(403)
        if form.validate_on_submit():
            is_update = StudentService.upsert_attendance(
                actor_id=current_user.id,
                student_id=student.id,
                course_id=form.course_id.data,
                target_date=form.date.data,
                status_name=form.status.data,
                remarks=form.remarks.data,
            )
            flash(
                "Existing attendance record updated."
                if is_update
                else "Attendance recorded successfully!",
                "info" if is_update else "success",
            )
            return redirect(
                url_for("student.student_attendance", student_id=student.id)
            )
        flash("Please check the attendance form fields.", "danger")

    records = student.attendance_records
    stats = StudentService.compute_attendance_stats(records)
    return render_template(
        "students/attendance.html",
        student=student,
        records=records,
        stats=stats,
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
    try:
        student, _ = StudentService.get_student_with_access(current_user, student_id)
    except LookupError:
        abort(404)
    except PermissionError:
        abort(403)

    can_grade = current_user.is_admin or current_user.is_teacher
    enrolled_courses = StudentEnrollmentRepository.get_enrolled_courses(student.id)

    form = GradeEntryForm()
    form.course_id.choices = [(c.id, f"{c.code} — {c.name}") for c in enrolled_courses]

    if request.method == "POST":
        if not can_grade:
            abort(403)
        if form.validate_on_submit():
            is_update = StudentService.upsert_grade(
                actor_id=current_user.id,
                student=student,
                course_id=form.course_id.data,
                term=form.term.data,
                assessment_type_name=form.assessment_type.data,
                marks_obtained=form.marks_obtained.data,
                max_marks=form.max_marks.data,
                remarks=form.remarks.data,
                grades_link=url_for("student.student_grades", student_id=student.id),
            )
            flash(
                "Existing grade record updated."
                if is_update
                else "Grade recorded successfully!",
                "info" if is_update else "success",
            )
            return redirect(url_for("student.student_grades", student_id=student.id))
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
    try:
        student, _ = StudentService.get_student_with_access(current_user, student_id)
    except LookupError:
        abort(404)
    except PermissionError:
        abort(403)

    terms, cgpa, total_credits = StudentService.build_transcript(student)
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
    try:
        student, _ = StudentService.get_student_with_access(
            current_user, student_id, require_owner_or_admin=True
        )
    except LookupError:
        abort(404)
    except PermissionError:
        abort(403)

    form = FeeInvoiceForm()
    if request.method == "POST":
        if not current_user.is_admin:
            abort(403)
        if form.validate_on_submit():
            invoice = StudentService.create_fee_invoice(
                student=student,
                invoice_number=form.invoice_number.data,
                title=form.title.data,
                academic_term=form.academic_term.data,
                amount_due=form.amount_due.data,
                due_date=form.due_date.data,
                fee_link=url_for("student.get_student_fees", student_id=student.id),
            )
            flash(f"Invoice {invoice.invoice_number} created!", "success")
            return redirect(url_for("student.get_student_fees", student_id=student.id))
        flash("Please check the fee invoice form fields.", "danger")

    invoices = student.fee_invoices
    summary = {
        "billed": round(sum(inv.amount_due for inv in invoices), 2),
        "paid": round(sum(inv.amount_paid for inv in invoices), 2),
        "balance": round(sum(inv.balance_due for inv in invoices), 2),
    }
    return render_template(
        "students/fees.html",
        student=student,
        invoices=invoices,
        summary=summary,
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
    try:
        invoice = StudentService.record_fee_payment(
            student_id, fee_id, method=request.form.get("payment_method")
        )
        flash(f"Payment recorded for invoice {invoice.invoice_number}!", "success")
    except LookupError:
        abort(404)
    return redirect(url_for("student.get_student_fees", student_id=student_id))


@student_bp.route("/me/assignments", methods=["GET"])
@login_required
def get_my_assignments():
    student = current_user.student_profile
    if not student:
        flash("No student profile is linked to your account.", "warning")
        return redirect(url_for("main.home"))

    assignments, submissions_map = StudentService.get_student_assignments(student)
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

    try:
        assignment, existing_sub = StudentService.get_assignment_submission_context(
            student, assignment_id
        )
    except LookupError:
        abort(404)
    except PermissionError:
        abort(403)

    form = AssignmentSubmissionForm()
    if form.validate_on_submit():
        try:
            sub_status = StudentService.submit_assignment(
                student=student,
                assignment_id=assignment.id,
                submission_text=form.submission_text.data,
                attachment_file=form.attachment.data,
            )
            if request.accept_mimetypes.best == "application/json":
                return jsonify(
                    {
                        "message": f"Assignment {assignment.id} submitted",
                        "status": sub_status.value,
                    }
                )
            flash(f"Assignment submitted ({sub_status.value})!", "success")
            return redirect(url_for("student.get_my_assignments"))
        except StudentError as exc:
            flash(str(exc), exc.category)
            return redirect(
                url_for("student.submit_assignment", assignment_id=assignment.id)
            )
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
