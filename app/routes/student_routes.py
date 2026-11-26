from flask import Blueprint, flash, jsonify, redirect, render_template, request, url_for

from app.models import Attendance, Course, Mark, Student, User, db

student_bp = Blueprint("student", __name__)


@student_bp.route("/me", methods=["GET"])
def get_my_profile():
    s = Student.query.first()
    return render_template(
        "detail_view.html",
        title="My Student Profile",
        badge="Student",
        endpoint="GET /students/me",
        tag=s.roll_no,
        heading=s.user.name,
        subheading=f"{s.batch_name} • {s.user.email}",
        fields=[
            {"label": "CGPA", "value": s.gpa},
            {"label": "Fee Status", "value": s.fee_status},
            {"label": "Guardian", "value": s.guardian_info or "Not Listed"},
        ],
        links=[
            {"label": "My Grades", "url": f"/students/{s.id}/grades"},
            {"label": "My Attendance", "url": f"/students/{s.id}/attendance"},
            {"label": "Official Transcript", "url": f"/students/{s.id}/transcript"},
        ],
    )


@student_bp.route("/me/timetable", methods=["GET"])
def get_my_timetable():
    rows = [{"cells": ["09:00 AM", "CS201 — Data Structures", "Room 302"]}]
    return render_template(
        "table_view.html",
        title="My Class Timetable",
        badge="Student",
        endpoint="GET /students/me/timetable",
        headers=["Time", "Course", "Room"],
        rows=rows,
    )


@student_bp.route("/me/leave-requests", methods=["GET", "POST"])
def manage_my_leave_requests():
    rows = [{"cells": ["2026-11-12", "Medical Leave", "Approved"]}]
    return render_template(
        "table_view.html",
        title="My Leave Requests",
        badge="Student",
        endpoint="GET / POST /students/me/leave-requests",
        headers=["Date", "Reason", "Status"],
        rows=rows,
    )


@student_bp.route("/", methods=["GET", "POST"])
def students_collection():
    if request.method == "POST":
        name = request.form.get("name")
        email = request.form.get("email")

        if User.query.filter_by(email=email).first():
            flash("Error: A user with that email already exists!")
            return redirect(url_for("student.students_collection"))

        user = User(name=name, email=email, role="student", status="Active")
        user.set_password("student123")
        db.session.add(user)
        db.session.flush()

        student = Student(
            user_id=user.id,
            roll_no=request.form.get("roll_no"),
            batch_name=request.form.get("batch"),
            guardian_info=request.form.get("guardian"),
            fee_status="Pending",
        )
        db.session.add(student)
        db.session.commit()
        flash(f"Student '{name}' enrolled permanently in database!")
        return redirect(url_for("student.students_collection"))

    students = Student.query.all()
    rows = [
        {
            "cells": [s.roll_no, s.user.name, s.batch_name, s.gpa, s.fee_status],
            "link": {"label": "Open", "url": f"/students/{s.id}"},
        }
        for s in students
    ]
    create_form = {
        "title": "Enroll New Student (POST /students)",
        "action": "/students",
        "submit_label": "Enroll Student",
        "fields": [
            {"name": "roll_no", "label": "Roll Number", "placeholder": "2026CS02"},
            {"name": "name", "label": "Full Name", "placeholder": "Ananya Iyer"},
            {
                "name": "email",
                "label": "Email",
                "type": "email",
                "placeholder": "ananya@student.edu",
            },
            {
                "name": "batch",
                "label": "Class / Batch",
                "type": "select",
                "options": ["B.Tech CSE - Sem 4", "B.Tech ECE - Sem 2", "MBA - Sem 1"],
            },
            {
                "name": "guardian",
                "label": "Guardian Contact",
                "placeholder": "Parent Name & Phone",
            },
        ],
    }
    return render_template(
        "table_view.html",
        title="Student Directory",
        badge="Student",
        endpoint="GET / POST /students",
        headers=["Roll No", "Full Name", "Class", "CGPA", "Fees", "Profile"],
        rows=rows,
        form=create_form,
    )


@student_bp.route("/<int:student_id>", methods=["GET"])
def get_student(student_id):
    s = Student.query.get_or_404(student_id)
    return render_template(
        "detail_view.html",
        title=s.user.name,
        badge="Student",
        endpoint=f"GET /students/{student_id}",
        tag=s.roll_no,
        heading=s.user.name,
        subheading=s.batch_name,
        fields=[
            {"label": "Email", "value": s.user.email},
            {"label": "CGPA", "value": s.gpa},
            {"label": "Fee Status", "value": s.fee_status},
            {"label": "Guardian", "value": s.guardian_info or "N/A"},
        ],
        links=[
            {"label": "Grades", "url": f"/students/{s.id}/grades"},
            {"label": "Attendance", "url": f"/students/{s.id}/attendance"},
            {"label": "Courses", "url": f"/students/{s.id}/courses"},
            {"label": "Transcript", "url": f"/students/{s.id}/transcript"},
            {"label": "Guardians", "url": f"/students/{s.id}/guardians"},
            {"label": "Fees", "url": f"/students/{s.id}/fees"},
        ],
    )


@student_bp.route("/<int:student_id>/grades", methods=["GET", "POST"])
def student_grades(student_id):
    s = Student.query.get_or_404(student_id)
    rows = [
        {"cells": [m.course.title, m.midterm, m.final, m.total, m.grade]}
        for m in s.marks
    ]
    return render_template(
        "table_view.html",
        title=f"{s.user.name} • Grades",
        badge="Student",
        endpoint=f"GET /students/{student_id}/grades",
        headers=["Course", "Midterm", "Final", "Total", "Grade"],
        rows=rows,
    )


@student_bp.route("/<int:student_id>/marks", methods=["GET", "POST"])
def student_marks(student_id):
    return student_grades(student_id)


@student_bp.route("/<int:student_id>/attendance", methods=["GET", "POST"])
def student_attendance(student_id):
    s = Student.query.get_or_404(student_id)
    rows = [
        {"cells": [str(a.date), a.course.code, a.status]} for a in s.attendance_records
    ]
    return render_template(
        "table_view.html",
        title=f"{s.user.name} • Attendance",
        badge="Student",
        endpoint=f"GET /students/{student_id}/attendance",
        headers=["Date", "Course", "Status"],
        rows=rows,
    )


@student_bp.route("/<int:student_id>/courses", methods=["GET", "POST"])
def student_courses(student_id):
    rows = [
        {
            "cells": [
                c.code,
                c.title,
                c.teacher.user.name if c.teacher else "TBD",
                c.credits,
            ]
        }
        for c in Course.query.all()
    ]
    return render_template(
        "table_view.html",
        title=f"Student #{student_id} Courses",
        badge="Student",
        endpoint=f"GET /students/{student_id}/courses",
        headers=["Code", "Course", "Faculty", "Credits"],
        rows=rows,
    )


@student_bp.route("/<int:student_id>/transcript", methods=["GET"])
def get_student_transcript(student_id):
    s = Student.query.get_or_404(student_id)
    return render_template(
        "detail_view.html",
        title=f"Transcript • {s.user.name}",
        badge="Student",
        endpoint=f"GET /students/{student_id}/transcript",
        tag="OFFICIAL",
        heading=s.user.name,
        subheading=f"Roll No: {s.roll_no}",
        fields=[
            {"label": "Batch", "value": s.batch_name},
            {"label": "CGPA", "value": f"{s.gpa} / 10.0"},
        ],
    )


@student_bp.route("/<int:student_id>/guardians", methods=["GET", "POST"])
def manage_student_guardians(student_id):
    s = Student.query.get_or_404(student_id)
    return render_template(
        "detail_view.html",
        title=f"Guardians • {s.user.name}",
        badge="Student",
        endpoint=f"GET /students/{student_id}/guardians",
        heading=s.guardian_info or "No Guardian Listed",
        fields=[{"label": "Student", "value": s.user.name}],
    )


@student_bp.route("/<int:student_id>/fees", methods=["GET"])
def get_student_fees(student_id):
    s = Student.query.get_or_404(student_id)
    return render_template(
        "detail_view.html",
        title=f"Fees • {s.user.name}",
        badge="Student",
        endpoint=f"GET /students/{student_id}/fees",
        heading=s.fee_status,
        fields=[
            {"label": "Student", "value": s.user.name},
            {"label": "Roll No", "value": s.roll_no},
        ],
    )


@student_bp.route("/<int:student_id>", methods=["PUT", "PATCH"])
def update_student(student_id):
    return jsonify({"message": f"Student {student_id} updated"})


@student_bp.route("/<int:student_id>", methods=["DELETE"])
def delete_student(student_id):
    return jsonify({"message": f"Student {student_id} deleted"})


@student_bp.route("/<int:student_id>/courses/<int:course_id>", methods=["DELETE"])
def drop_student_course(student_id, course_id):
    return jsonify({"message": f"Course {course_id} dropped"})


@student_bp.route("/assignments/<int:assignment_id>/submit", methods=["POST"])
def submit_assignment(assignment_id):
    return jsonify({"message": f"Assignment {assignment_id} submitted"})


@student_bp.route("/bulk", methods=["POST"])
def bulk_create_students():
    return jsonify({"message": "Bulk import complete"})
