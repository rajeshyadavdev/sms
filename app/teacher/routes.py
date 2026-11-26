from datetime import date, datetime

from flask import Blueprint, abort, flash, redirect, render_template, request, url_for
from flask_login import current_user, login_required

from app.course.models import Course, Enrollment, EnrollmentStatus
from app.extensions import db
from app.main.utils import notify_course_students, notify_user
from app.student.models import (
    AssessmentType,
    Assignment,
    AssignmentSubmission,
    AttendanceRecord,
    AttendanceStatus,
    GradeRecord,
    Student,
    SubmissionStatus,
)
from app.teacher.forms import CreateAssignmentForm

teacher_bp = Blueprint("teacher", __name__, url_prefix="/teachers")


def _get_authorized_course(course_id):
    course = db.session.get(Course, course_id)
    if not course:
        abort(404)
    if current_user.is_admin:
        return course
    if (
        current_user.is_teacher
        and current_user.teacher_profile
        and course.teacher_id == current_user.teacher_profile.id
    ):
        return course
    abort(403)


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
    if not (current_user.is_teacher or current_user.is_admin):
        abort(403)

    if current_user.is_admin:
        courses = Course.query.order_by(Course.code.asc()).all()
    else:
        teacher = current_user.teacher_profile
        if not teacher:
            flash("No faculty profile is linked to your account.", "warning")
            return redirect(url_for("main.home"))
        courses = teacher.courses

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
    course = _get_authorized_course(course_id)

    enrollments = (
        Enrollment.query.join(Student)
        .filter(
            Enrollment.course_id == course.id,
            Enrollment.status == EnrollmentStatus.ENROLLED,
        )
        .order_by(Student.roll_number.asc())
        .all()
    )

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
    course = _get_authorized_course(course_id)

    enrollments = (
        Enrollment.query.join(Student)
        .filter(
            Enrollment.course_id == course.id,
            Enrollment.status == EnrollmentStatus.ENROLLED,
        )
        .order_by(Student.roll_number.asc())
        .all()
    )
    students = [e.student for e in enrollments]

    # Selected date from query param or form submission (defaults to today)
    date_str = request.form.get("attendance_date") or request.args.get("date")
    try:
        selected_date = (
            datetime.strptime(date_str, "%Y-%m-%d").date() if date_str else date.today()
        )
    except ValueError:
        selected_date = date.today()

    if request.method == "POST":
        for student in students:
            status_val = request.form.get(f"status_{student.id}")
            remarks_val = (
                request.form.get(f"remarks_{student.id}") or ""
            ).strip() or None

            if status_val in AttendanceStatus.__members__:
                record = AttendanceRecord.query.filter_by(
                    student_id=student.id,
                    course_id=course.id,
                    date=selected_date,
                ).first()

                if record:
                    record.status = AttendanceStatus[status_val]
                    record.remarks = remarks_val
                    record.marked_by_id = current_user.id
                else:
                    db.session.add(
                        AttendanceRecord(
                            student_id=student.id,
                            course_id=course.id,
                            date=selected_date,
                            status=AttendanceStatus[status_val],
                            remarks=remarks_val,
                            marked_by_id=current_user.id,
                        )
                    )

        db.session.commit()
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

    # Pre-load any existing attendance records for selected_date
    existing_records = {
        rec.student_id: rec
        for rec in AttendanceRecord.query.filter_by(
            course_id=course.id, date=selected_date
        ).all()
    }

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
    course = _get_authorized_course(course_id)
    form = CreateAssignmentForm()

    if form.validate_on_submit():
        assignment = Assignment(
            course_id=course.id,
            title=form.title.data.strip(),
            description=form.description.data.strip()
            if form.description.data
            else None,
            due_date=form.due_date.data,
            max_marks=form.max_marks.data,
        )
        db.session.add(assignment)
        db.session.flush()
        notify_course_students(
            course_id=course.id,
            title=f"New Assignment in {course.code}",
            message=f"'{assignment.title}' is due on {assignment.due_date.strftime('%d %b %Y, %I:%M %p')}.",
            link=url_for("student.submit_assignment", assignment_id=assignment.id),
        )
        db.session.commit()
        flash(f"Assignment '{assignment.title}' posted!", "success")
        return redirect(url_for("teacher.course_assignments", course_id=course.id))

    assignments = (
        Assignment.query.filter_by(course_id=course.id)
        .order_by(Assignment.due_date.desc())
        .all()
    )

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
    assignment = db.session.get(Assignment, assignment_id)
    if not assignment:
        abort(404)
    course = _get_authorized_course(assignment.course_id)

    submissions = (
        AssignmentSubmission.query.join(Student)
        .filter(AssignmentSubmission.assignment_id == assignment.id)
        .order_by(Student.roll_number.asc())
        .all()
    )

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
    submission = db.session.get(AssignmentSubmission, submission_id)
    if not submission:
        abort(404)

    assignment = submission.assignment
    _get_authorized_course(assignment.course_id)

    try:
        marks = float(request.form.get("marks_awarded", 0))
    except ValueError:
        flash("Invalid marks value.", "danger")
        return redirect(
            url_for("teacher.view_assignment_submissions", assignment_id=assignment.id)
        )

    if marks < 0 or marks > assignment.max_marks:
        flash(f"Marks must be between 0 and {assignment.max_marks}.", "danger")
        return redirect(
            url_for("teacher.view_assignment_submissions", assignment_id=assignment.id)
        )

    feedback = (request.form.get("teacher_feedback") or "").strip() or None

    submission.marks_awarded = marks
    submission.teacher_feedback = feedback
    submission.status = SubmissionStatus.GRADED

    # Also sync into GradeRecord so it appears on the student's Grades & Transcript automatically!
    grade_rec = GradeRecord.query.filter_by(
        student_id=submission.student_id,
        course_id=assignment.course_id,
        assessment_type=AssessmentType.ASSIGNMENT,
        term=assignment.title[:30],
    ).first()

    if grade_rec:
        grade_rec.marks_obtained = marks
        grade_rec.max_marks = assignment.max_marks
        grade_rec.remarks = feedback
        grade_rec.graded_by_id = current_user.id
    else:
        db.session.add(
            GradeRecord(
                student_id=submission.student_id,
                course_id=assignment.course_id,
                term=assignment.title[:30],
                assessment_type=AssessmentType.ASSIGNMENT,
                marks_obtained=marks,
                max_marks=assignment.max_marks,
                remarks=feedback,
                graded_by_id=current_user.id,
            )
        )
    notify_user(
        user_id=submission.student.user_id,
        title=f"Assignment Graded: {assignment.course.code}",
        message=f"You scored {marks}/{assignment.max_marks} on '{assignment.title}'.",
        link=url_for("student.get_my_assignments"),
    )

    db.session.commit()
    flash(
        f"Graded {submission.student.full_name}'s submission ({marks}/{assignment.max_marks})!",
        "success",
    )
    return redirect(
        url_for("teacher.view_assignment_submissions", assignment_id=assignment.id)
    )
