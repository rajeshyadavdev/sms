from datetime import date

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

from app.models import Attendance, Course, Mark, Student, Teacher, db

teacher_bp = Blueprint("teacher", __name__)


@teacher_bp.before_request
def restrict_to_teacher():
    if "user_id" not in session:
        flash("Please sign in as Faculty.")
        return redirect(url_for("auth.login"))
    if session.get("role") not in ("teacher", "admin"):
        flash("Access Denied: Faculty privileges required.")
        return redirect(url_for("common.home"))


@teacher_bp.route("/me", methods=["GET"])
def get_my_teacher_profile():
    t = Teacher.query.first()
    return render_template(
        "detail_view.html",
        title="Faculty Profile",
        badge="Teacher",
        endpoint="GET /teachers/me",
        tag=t.employee_id,
        heading=t.user.name,
        subheading=t.user.email,
        fields=[
            {"label": "Designation", "value": t.designation},
            {
                "label": "Department",
                "value": t.department.name if t.department else "General",
            },
        ],
    )


@teacher_bp.route("/me/courses", methods=["GET"])
def get_teacher_courses():
    courses = Course.query.all()
    cards = [
        {
            "tag": c.code,
            "title": c.title,
            "description": f"Credits: {c.credits}",
            "link": {
                "label": "Open Roster & Attendance",
                "url": f"/teachers/courses/{c.id}/attendance",
            },
        }
        for c in courses
    ]
    return render_template(
        "cards_view.html",
        title="Assigned Courses",
        badge="Teacher",
        endpoint="GET /teachers/me/courses",
        cards=cards,
    )


@teacher_bp.route("/me/timetable", methods=["GET"])
def get_teacher_timetable():
    rows = [{"cells": ["Monday", "10:00 AM", "CS201", "Room 302"]}]
    return render_template(
        "table_view.html",
        title="Teaching Schedule",
        badge="Teacher",
        endpoint="GET /teachers/me/timetable",
        headers=["Day", "Time", "Course", "Room"],
        rows=rows,
    )


@teacher_bp.route("/courses/<int:course_id>/students", methods=["GET"])
def get_course_students(course_id):
    students = Student.query.all()
    rows = [
        {
            "cells": [s.roll_no, s.user.name, s.batch_name, s.gpa],
            "link": {"label": "Profile", "url": f"/students/{s.id}"},
        }
        for s in students
    ]
    return render_template(
        "table_view.html",
        title=f"Course #{course_id} Roster",
        badge="Teacher",
        endpoint=f"GET /teachers/courses/{course_id}/students",
        headers=["Roll No", "Student", "Batch", "CGPA", "Action"],
        rows=rows,
    )


@teacher_bp.route("/courses/<int:course_id>/attendance", methods=["GET", "POST"])
def course_attendance(course_id):
    if request.method == "POST":
        student_id = int(request.form.get("student_id"))
        status = request.form.get("status")
        db.session.add(
            Attendance(
                student_id=student_id,
                course_id=course_id,
                date=date.today(),
                status=status,
            )
        )
        db.session.commit()
        flash("Attendance recorded in database!")
        return redirect(url_for("teacher.course_attendance", course_id=course_id))

    records = (
        Attendance.query.filter_by(course_id=course_id)
        .order_by(Attendance.id.desc())
        .all()
    )
    rows = [
        {"cells": [r.student.roll_no, r.student.user.name, str(r.date), r.status]}
        for r in records
    ]
    students = Student.query.all()

    att_form = {
        "title": f"Mark Attendance for Course #{course_id}",
        "action": f"/teachers/courses/{course_id}/attendance",
        "submit_label": "Mark Attendance",
        "fields": [
            {
                "name": "student_id",
                "label": "Student ID",
                "type": "select",
                "options": [str(s.id) for s in students],
            },
            {
                "name": "status",
                "label": "Status",
                "type": "select",
                "options": ["Present", "Absent", "Late"],
            },
        ],
    }
    return render_template(
        "table_view.html",
        title=f"Course #{course_id} Attendance",
        badge="Teacher",
        endpoint=f"GET / POST /teachers/courses/{course_id}/attendance",
        headers=["Roll No", "Student", "Date", "Status"],
        rows=rows,
        form=att_form,
    )


@teacher_bp.route("/courses/<int:course_id>/marks", methods=["GET", "POST"])
def submit_course_marks(course_id):
    if request.method == "POST":
        student_id = int(request.form.get("student_id"))
        midterm = float(request.form.get("midterm", 0))
        final = float(request.form.get("final", 0))
        total = midterm + final
        grade = (
            "A+"
            if total >= 90
            else ("A" if total >= 80 else ("B" if total >= 70 else "C"))
        )

        db.session.add(
            Mark(
                student_id=student_id,
                course_id=course_id,
                midterm=midterm,
                final=final,
                grade=grade,
            )
        )
        db.session.commit()
        flash("Marks saved & grade calculated!")
        return redirect(url_for("teacher.submit_course_marks", course_id=course_id))

    marks = Mark.query.filter_by(course_id=course_id).all()
    rows = [
        {
            "cells": [
                m.student.roll_no,
                m.student.user.name,
                m.midterm,
                m.final,
                m.total,
                m.grade,
            ]
        }
        for m in marks
    ]
    students = Student.query.all()

    marks_form = {
        "title": f"Enter Exam Marks for Course #{course_id}",
        "action": f"/teachers/courses/{course_id}/marks",
        "submit_label": "Save Marks",
        "fields": [
            {
                "name": "student_id",
                "label": "Student ID",
                "type": "select",
                "options": [str(s.id) for s in students],
            },
            {
                "name": "midterm",
                "label": "Midterm (Max 50)",
                "type": "number",
                "placeholder": "42",
            },
            {
                "name": "final",
                "label": "Final (Max 50)",
                "type": "number",
                "placeholder": "45",
            },
        ],
    }
    return render_template(
        "table_view.html",
        title=f"Course #{course_id} Marks",
        badge="Teacher",
        endpoint=f"GET / POST /teachers/courses/{course_id}/marks",
        headers=["Roll No", "Student", "Midterm", "Final", "Total", "Grade"],
        rows=rows,
        form=marks_form,
    )


@teacher_bp.route("/courses/<int:course_id>/assignments", methods=["GET", "POST"])
def manage_course_assignments(course_id):
    cards = [
        {
            "tag": "Active",
            "title": "Assignment 1: Data Structures Lab",
            "description": "Submit via student portal.",
            "link": {
                "label": "Submissions",
                "url": "/teachers/assignments/1/submissions",
            },
        }
    ]
    return render_template(
        "cards_view.html",
        title=f"Course #{course_id} Assignments",
        badge="Teacher",
        endpoint=f"GET / POST /teachers/courses/{course_id}/assignments",
        cards=cards,
    )


@teacher_bp.route("/assignments/<int:assignment_id>/submissions", methods=["GET"])
def get_assignment_submissions(assignment_id):
    rows = [
        {"cells": [s.roll_no, s.user.name, "Submitted"]} for s in Student.query.all()
    ]
    return render_template(
        "table_view.html",
        title=f"Assignment #{assignment_id} Submissions",
        badge="Teacher",
        endpoint=f"GET /teachers/assignments/{assignment_id}/submissions",
        headers=["Roll No", "Student", "Status"],
        rows=rows,
    )


@teacher_bp.route("/courses/<int:course_id>/materials", methods=["GET", "POST"])
def manage_course_materials(course_id):
    cards = [
        {
            "tag": "PDF",
            "title": "Lecture Notes Module 1",
            "description": "Available for download.",
        }
    ]
    return render_template(
        "cards_view.html",
        title=f"Course #{course_id} Materials",
        badge="Teacher",
        endpoint=f"GET / POST /teachers/courses/{course_id}/materials",
        cards=cards,
    )


@teacher_bp.route("/courses/<int:course_id>/announcements", methods=["GET", "POST"])
def manage_course_announcements(course_id):
    cards = [
        {
            "tag": "Class Notice",
            "title": "Lab Evaluation Next Week",
            "description": "Bring completed lab records.",
        }
    ]
    return render_template(
        "cards_view.html",
        title=f"Course #{course_id} Announcements",
        badge="Teacher",
        endpoint=f"GET / POST /teachers/courses/{course_id}/announcements",
        cards=cards,
    )


@teacher_bp.route("/attendance/<int:attendance_id>", methods=["PATCH"])
def update_attendance_record(attendance_id):
    return jsonify({"message": f"Attendance {attendance_id} updated"})


@teacher_bp.route("/marks/<int:mark_id>", methods=["PATCH"])
def update_student_mark(mark_id):
    return jsonify({"message": f"Mark {mark_id} updated"})
