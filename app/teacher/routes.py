from flask import Blueprint, abort, flash, redirect, render_template, request, url_for
from flask_login import current_user, login_required

from app.student.models import AttendanceStatus
from app.teacher.forms import CreateAssignmentForm
from app.teacher.repositories import TeacherAssignmentRepository
from app.teacher.services import TeacherError, TeacherService

teacher_bp = Blueprint("teacher", __name__, url_prefix="/teachers")


@teacher_bp.route("/me", methods=["GET"])
@login_required
def get_my_profile():
    if not (current_user.is_teacher or current_user.is_admin):
        abort(403)

    teacher = current_user.teacher_profile
    if not teacher:
        flash("No faculty profile is linked to your account yet.", "warning")
        return redirect(url_for("main.home"))

    return render_template(
        "teachers/profile.html",
        teacher=teacher,
        title="Faculty Profile",
        badge="Faculty Portal",
        endpoint="/teachers/me",
    )


@teacher_bp.route("/me/courses", methods=["GET"])
@login_required
def get_my_courses():
    try:
        courses = TeacherService.get_courses_for_user(current_user)
    except PermissionError:
        abort(403)
    except TeacherError as exc:
        flash(str(exc), exc.category)
        return redirect(url_for("main.home"))

    return render_template(
        "teachers/courses.html",
        courses=courses,
        title="Assigned Courses",
        badge="Faculty Portal",
        endpoint="/teachers/me/courses",
    )


@teacher_bp.route("/courses/<int:course_id>/students", methods=["GET"])
@login_required
def course_roster(course_id):
    try:
        course, enrollments = TeacherService.get_course_roster(current_user, course_id)
    except LookupError:
        abort(404)
    except PermissionError:
        abort(403)

    return render_template(
        "teachers/roster.html",
        course=course,
        enrollments=enrollments,
        title=f"Roster — {course.code}",
        badge="Class Roster",
        endpoint=f"/teachers/courses/{course.id}/students",
    )


@teacher_bp.route("/courses/<int:course_id>/attendance", methods=["GET", "POST"])
@login_required
def bulk_course_attendance(course_id):
    date_str = request.form.get("attendance_date") or request.args.get("date")
    selected_date = TeacherService.parse_attendance_date(date_str)

    try:
        if request.method == "POST":
            course = TeacherService.save_bulk_attendance(
                user=current_user,
                course_id=course_id,
                selected_date=selected_date,
                form_data=request.form,
            )
            flash(
                f"Saved attendance for {course.code} on {selected_date.strftime('%d %b %Y')}!",
                "success",
            )
            return redirect(
                url_for(
                    "teacher.bulk_course_attendance",
                    course_id=course.id,
                    date=selected_date.isoformat(),
                )
            )

        course, students, existing_records = TeacherService.get_attendance_sheet(
            current_user, course_id, selected_date
        )
    except LookupError:
        abort(404)
    except PermissionError:
        abort(403)

    return render_template(
        "teachers/attendance.html",
        course=course,
        students=students,
        selected_date=selected_date,
        existing_records=existing_records,
        statuses=AttendanceStatus,
        title=f"Class Attendance — {course.code}",
        badge="Attendance Sheet",
        endpoint=f"/teachers/courses/{course.id}/attendance",
    )


@teacher_bp.route("/courses/<int:course_id>/assignments", methods=["GET", "POST"])
@login_required
def course_assignments(course_id):
    form = CreateAssignmentForm()
    try:
        if form.validate_on_submit():
            assignment = TeacherService.create_assignment(
                user=current_user,
                course_id=course_id,
                title=form.title.data,
                description=form.description.data,
                due_date=form.due_date.data,
                max_marks=form.max_marks.data,
                submit_url_builder=lambda aid: url_for(
                    "student.submit_assignment", assignment_id=aid
                ),
            )
            flash(f"Assignment '{assignment.title}' posted!", "success")
            return redirect(url_for("teacher.course_assignments", course_id=course_id))

        course, assignments = TeacherService.list_course_assignments(
            current_user, course_id
        )
    except LookupError:
        abort(404)
    except PermissionError:
        abort(403)

    return render_template(
        "teachers/assignments.html",
        course=course,
        assignments=assignments,
        form=form,
        title=f"Assignments — {course.code}",
        badge="Coursework",
        endpoint=f"/teachers/courses/{course.id}/assignments",
    )


@teacher_bp.route("/assignments/<int:assignment_id>/submissions", methods=["GET"])
@login_required
def view_assignment_submissions(assignment_id):
    try:
        course, assignment, submissions = TeacherService.get_assignment_submissions(
            current_user, assignment_id
        )
    except LookupError:
        abort(404)
    except PermissionError:
        abort(403)

    return render_template(
        "teachers/submissions.html",
        course=course,
        assignment=assignment,
        submissions=submissions,
        title=f"Submissions — {assignment.title}",
        badge="Grade Work",
        endpoint=f"/teachers/assignments/{assignment.id}/submissions",
    )


@teacher_bp.route("/submissions/<int:submission_id>/grade", methods=["POST"])
@login_required
def grade_submission(submission_id):
    sub = TeacherAssignmentRepository.get_submission_by_id(submission_id)
    if not sub:
        abort(404)
    assignment_id = sub.assignment_id

    try:
        submission, assignment = TeacherService.grade_submission(
            user=current_user,
            submission_id=submission_id,
            raw_marks=request.form.get("marks_awarded", 0),
            raw_feedback=request.form.get("teacher_feedback"),
            assignments_link=url_for("student.get_my_assignments"),
        )
        flash(
            f"Graded {submission.student.full_name}'s submission ({submission.marks_awarded}/{assignment.max_marks})!",
            "success",
        )
    except LookupError:
        abort(404)
    except PermissionError:
        abort(403)
    except TeacherError as exc:
        flash(str(exc), exc.category)

    return redirect(
        url_for("teacher.view_assignment_submissions", assignment_id=assignment_id)
    )
