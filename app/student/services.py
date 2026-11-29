import csv
import io
import os
import secrets
from datetime import UTC, date, datetime

from flask import current_app
from sqlalchemy.exc import IntegrityError
from werkzeug.utils import secure_filename

from app.auth.models import Role, Status, User
from app.auth.repositories import UserRepository
from app.course.models import Course, Enrollment, EnrollmentStatus
from app.extensions import db
from app.main.services import NotificationService
from app.student.models import (
    AssessmentType,
    Assignment,
    AssignmentSubmission,
    AttendanceRecord,
    AttendanceStatus,
    DayOfWeek,
    Gender,
    GradeRecord,
    GuardianRelation,
    LeaveRequest,
    LeaveStatus,
    LeaveType,
    Student,
    StudentFee,
    SubmissionStatus,
)
from app.student.repositories import (
    StudentAcademicsRepository,
    StudentEnrollmentRepository,
    StudentFinanceRepository,
    StudentLeaveRepository,
    StudentRepository,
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


class StudentError(Exception):
    def __init__(self, message: str, category: str = "danger"):
        super().__init__(message)
        self.category = category


class StudentService:
    @staticmethod
    def get_student_with_access(
        user, student_id: int, require_owner_or_admin: bool = False
    ):
        student = StudentRepository.get_by_id(student_id)
        if not student:
            raise LookupError("Student not found.")

        is_owner = bool(user.student_profile and user.student_profile.id == student.id)
        if require_owner_or_admin:
            if not (user.is_admin or is_owner):
                raise PermissionError("Unauthorized.")
        else:
            if not (user.is_admin or user.is_teacher or is_owner):
                raise PermissionError("Unauthorized.")

        return student, is_owner

    # 1. Create, Update, Delete Student
    @staticmethod
    def enroll_new_student(form_data: dict) -> Student:
        try:
            user = User(
                username=form_data["username"].strip(),
                email=form_data["email"].strip().lower(),
                role=Role.STUDENT,
                status=Status.ACTIVE,
            )
            user.set_password(form_data["password"])
            db.session.add(user)
            db.session.flush()

            student = Student(
                user_id=user.id,
                roll_number=form_data["roll_number"].strip(),
                admission_number=form_data["admission_number"].strip(),
                admission_date=form_data["admission_date"],
                grade_level=form_data["grade_level"].strip(),
                section=form_data["section"].strip()
                if form_data.get("section")
                else None,
                first_name=form_data["first_name"].strip(),
                last_name=form_data["last_name"].strip(),
                date_of_birth=form_data["date_of_birth"],
                gender=Gender[form_data["gender"]],
                phone=form_data["phone"].strip() if form_data.get("phone") else None,
                address=form_data["address"].strip()
                if form_data.get("address")
                else None,
                guardian_name=form_data["guardian_name"].strip(),
                guardian_relation=form_data["guardian_relation"].strip(),
                guardian_phone=form_data["guardian_phone"].strip(),
                guardian_email=(
                    form_data["guardian_email"].strip().lower()
                    if form_data.get("guardian_email")
                    else None
                ),
            )
            StudentRepository.add(student)
            db.session.commit()
            return student
        except IntegrityError:
            db.session.rollback()
            raise StudentError(
                "Database error: Duplicate username, email, roll number, or admission number."
            )

    @staticmethod
    def update_student_from_form(student: Student, form_data: dict) -> Student:
        student.user.username = form_data["username"].strip()
        student.user.email = form_data["email"].strip().lower()
        student.roll_number = form_data["roll_number"].strip()
        student.admission_number = form_data["admission_number"].strip()
        student.admission_date = form_data["admission_date"]
        student.grade_level = form_data["grade_level"].strip()
        student.section = (
            form_data["section"].strip() if form_data.get("section") else None
        )
        student.first_name = form_data["first_name"].strip()
        student.last_name = form_data["last_name"].strip()
        student.date_of_birth = form_data["date_of_birth"]
        student.gender = Gender[form_data["gender"]]
        student.phone = form_data["phone"].strip() if form_data.get("phone") else None
        student.address = (
            form_data["address"].strip() if form_data.get("address") else None
        )
        student.guardian_name = form_data["guardian_name"].strip()
        student.guardian_relation = form_data["guardian_relation"].strip()
        student.guardian_phone = form_data["guardian_phone"].strip()
        student.guardian_email = (
            form_data["guardian_email"].strip().lower()
            if form_data.get("guardian_email")
            else None
        )
        try:
            db.session.commit()
            return student
        except IntegrityError:
            db.session.rollback()
            raise StudentError("Update failed due to a duplicate value.")

    @staticmethod
    def update_student_partial(student: Student, data: dict) -> Student:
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
            return student
        except IntegrityError:
            db.session.rollback()
            raise StudentError("Duplicate unique field")

    @staticmethod
    def delete_student(student_id: int) -> str:
        student = StudentRepository.get_by_id(student_id)
        if not student:
            raise LookupError("Student not found.")
        full_name = student.full_name
        db.session.delete(student.user)
        db.session.commit()
        return full_name

    @staticmethod
    def update_guardians(student: Student, form_data: dict) -> Student:
        student.guardian_name = form_data["guardian_name"].strip()
        raw_rel = form_data["guardian_relation"]
        student.guardian_relation = (
            GuardianRelation[raw_rel]
            if raw_rel in GuardianRelation.__members__
            else GuardianRelation(raw_rel)
        )
        student.guardian_phone = form_data["guardian_phone"].strip()
        student.guardian_email = (
            form_data["guardian_email"].strip().lower()
            if form_data.get("guardian_email")
            else None
        )
        db.session.commit()
        return student

    # 2. CSV Export & Bulk Import
    @staticmethod
    def generate_students_csv() -> str:
        output = io.StringIO()
        writer = csv.writer(output)
        writer.writerow(CSV_HEADERS)

        students = StudentRepository.get_all_with_users()
        if students:
            for s in students:
                writer.writerow(
                    [
                        s.user.username,
                        s.user.email,
                        "ChangeMe@123",
                        s.roll_number,
                        s.admission_number,
                        s.admission_date.strftime("%Y-%m-%d")
                        if s.admission_date
                        else "",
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
        return output.getvalue()

    @staticmethod
    def bulk_import_students(raw_bytes: bytes) -> tuple[int, list[str]]:
        try:
            text_stream = io.StringIO(raw_bytes.decode("utf-8-sig"))
        except UnicodeDecodeError:
            raise StudentError("Invalid file encoding. Please save your CSV as UTF-8.")

        reader = csv.DictReader(text_stream)
        required_cols = [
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
        missing_cols = [c for c in required_cols if c not in (reader.fieldnames or [])]
        if missing_cols:
            raise StudentError(
                f"Missing required CSV columns: {', '.join(missing_cols)}"
            )

        created_count = 0
        errors = []

        for row_num, row in enumerate(reader, start=2):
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

                if UserRepository.get_by_username(username):
                    errors.append(
                        f"Row {row_num} ({roll_number}): Username '{username}' already exists."
                    )
                    continue
                if UserRepository.get_by_email(email):
                    errors.append(
                        f"Row {row_num} ({roll_number}): Email '{email}' is already registered."
                    )
                    continue
                if StudentRepository.get_by_roll_number(roll_number):
                    errors.append(
                        f"Row {row_num} ({roll_number}): Roll number '{roll_number}' already exists."
                    )
                    continue
                if StudentRepository.get_by_admission_number(admission_number):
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

                with db.session.begin_nested():
                    user = User(
                        username=username,
                        email=email,
                        role=Role.STUDENT,
                        status=Status.ACTIVE,
                    )
                    user.set_password(password)
                    db.session.add(user)
                    db.session.flush()

                    db.session.add(
                        Student(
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
                            guardian_email=(row.get("guardian_email") or "")
                            .strip()
                            .lower()
                            or None,
                        )
                    )

                created_count += 1
            except ValueError as ve:
                errors.append(
                    f"Row {row_num}: Invalid date format ({ve}). Use YYYY-MM-DD."
                )
            except IntegrityError:
                errors.append(
                    f"Row {row_num} ({row.get('roll_number')}): Duplicate username, email, roll number, or admission number."
                )
            except Exception as exc:
                errors.append(f"Row {row_num}: Unexpected error ({exc}).")

        if created_count > 0:
            db.session.commit()

        return created_count, errors

    # 3. Leave Requests
    @staticmethod
    def create_leave_request(
        student: Student, leave_type: str, start_date, end_date, reason: str
    ) -> LeaveRequest:
        leave = LeaveRequest(
            student_id=student.id,
            leave_type=LeaveType[leave_type],
            start_date=start_date,
            end_date=end_date,
            reason=reason.strip(),
            status=LeaveStatus.PENDING,
        )
        StudentLeaveRepository.add(leave)
        db.session.commit()
        return leave

    @staticmethod
    def cancel_leave_request(student_id: int, leave_id: int) -> None:
        leave = StudentLeaveRepository.get_by_id(leave_id)
        if not leave or leave.student_id != student_id:
            raise LookupError("Leave request not found.")
        if leave.status != LeaveStatus.PENDING:
            raise StudentError(
                "Only pending leave requests can be cancelled.", category="warning"
            )
        StudentLeaveRepository.delete(leave)
        db.session.commit()

    # 4. Course Enrollments & Timetable
    @staticmethod
    def enroll_student_in_course(student: Student, course_id: int) -> tuple[str, str]:
        course = db.session.get(Course, course_id)
        if not course or not course.is_active:
            raise StudentError("Selected course is unavailable.")

        existing = StudentEnrollmentRepository.get_by_student_and_course(
            student.id, course.id
        )
        if existing:
            if existing.status == EnrollmentStatus.ENROLLED:
                return f"Already enrolled in {course.name}.", "warning"
            existing.status = EnrollmentStatus.ENROLLED
            db.session.commit()
            return f"Re-enrolled in {course.code} — {course.name}!", "success"

        StudentEnrollmentRepository.add(
            Enrollment(
                student_id=student.id,
                course_id=course.id,
                status=EnrollmentStatus.ENROLLED,
            )
        )
        db.session.commit()
        return f"Enrolled in {course.code} — {course.name}!", "success"

    @staticmethod
    def drop_student_course(student_id: int, course_id: int) -> str:
        enrollment = StudentEnrollmentRepository.get_by_student_and_course(
            student_id, course_id, status=EnrollmentStatus.ENROLLED
        )
        if not enrollment:
            raise LookupError("Active course enrollment not found.")
        course_name = f"{enrollment.course.code} — {enrollment.course.name}"
        enrollment.status = EnrollmentStatus.DROPPED
        db.session.commit()
        return course_name

    @staticmethod
    def get_weekly_timetable(student: Student):
        enrollments = StudentEnrollmentRepository.get_active_with_courses(student.id)
        enrolled_course_ids = [e.course_id for e in enrollments]
        slots = StudentAcademicsRepository.get_timetable_slots(enrolled_course_ids)
        schedule = {day: [] for day in DayOfWeek}
        for slot in slots:
            schedule[slot.day_of_week].append(slot)
        return schedule, len(enrolled_course_ids) > 0

        # 5. Attendance, Grades & Credit-Weighted CGPA Transcript

    @staticmethod
    def upsert_attendance(
        actor_id: int,
        student_id: int,
        course_id: int,
        target_date,
        status_name: str,
        remarks: str | None = None,
    ) -> bool:
        record = StudentAcademicsRepository.get_attendance_record(
            student_id, course_id, target_date
        )
        clean_remarks = remarks.strip() if remarks else None
        is_update = record is not None

        if record:
            record.status = AttendanceStatus[status_name]
            record.remarks = clean_remarks
            record.marked_by_id = actor_id
        else:
            db.session.add(
                AttendanceRecord(
                    student_id=student_id,
                    course_id=course_id,
                    date=target_date,
                    status=AttendanceStatus[status_name],
                    remarks=clean_remarks,
                    marked_by_id=actor_id,
                )
            )
        db.session.commit()
        return is_update

    @staticmethod
    def compute_attendance_stats(records) -> dict:
        total = len(records)
        present = sum(1 for r in records if r.status == AttendanceStatus.PRESENT)
        late = sum(1 for r in records if r.status == AttendanceStatus.LATE)
        absent = sum(1 for r in records if r.status == AttendanceStatus.ABSENT)
        excused = sum(1 for r in records if r.status == AttendanceStatus.EXCUSED)
        attended = present + late
        pct = round((attended / total) * 100, 1) if total > 0 else 0.0
        return {
            "total": total,
            "present": present,
            "late": late,
            "absent": absent,
            "excused": excused,
            "percentage": pct,
        }

    @staticmethod
    def upsert_grade(
        actor_id: int,
        student: Student,
        course_id: int,
        term: str,
        assessment_type_name: str,
        marks_obtained: float,
        max_marks: float,
        remarks: str,
        grades_link: str,
    ) -> bool:
        clean_term = term.strip()
        atype = AssessmentType[assessment_type_name]
        clean_remarks = remarks.strip() if remarks else None

        record = StudentAcademicsRepository.get_grade_record(
            student.id, course_id, clean_term, atype
        )
        is_update = record is not None

        if record:
            record.marks_obtained = marks_obtained
            record.max_marks = max_marks
            record.remarks = clean_remarks
            record.graded_by_id = actor_id
        else:
            record = GradeRecord(
                student_id=student.id,
                course_id=course_id,
                term=clean_term,
                assessment_type=atype,
                marks_obtained=marks_obtained,
                max_marks=max_marks,
                remarks=clean_remarks,
                graded_by_id=actor_id,
            )
            db.session.add(record)
            db.session.flush()

        NotificationService.notify_user(
            user_id=student.user_id,
            title=f"New Marks Posted: {record.course.code}",
            message=f"{record.assessment_type.value.title()} ({record.term}): {record.marks_obtained}/{record.max_marks} ({record.letter_grade}).",
            link=grades_link,
        )
        db.session.commit()
        return is_update

    @staticmethod
    def build_transcript(student: Student) -> tuple[dict, float, int]:
        terms = {}
        total_weighted_points = 0.0
        total_credits = 0

        for rec in student.grade_records:
            terms.setdefault(rec.term, []).append(rec)
            credits = rec.course.credits or 0
            total_weighted_points += rec.grade_points * credits
            total_credits += credits

        cgpa = (
            round(total_weighted_points / total_credits, 2)
            if total_credits > 0
            else 0.0
        )
        return terms, cgpa, total_credits

    # 6. Fee Invoices & Payments
    @staticmethod
    def create_fee_invoice(
        student: Student,
        invoice_number: str,
        title: str,
        academic_term: str,
        amount_due: float,
        due_date,
        fee_link: str,
    ) -> StudentFee:
        invoice = StudentFee(
            student_id=student.id,
            invoice_number=invoice_number.strip(),
            title=title.strip(),
            academic_term=academic_term.strip(),
            amount_due=amount_due,
            amount_paid=0.0,
            due_date=due_date,
        )
        invoice.refresh_status()
        StudentFinanceRepository.add(invoice)
        NotificationService.notify_user(
            user_id=student.user_id,
            title=f"New Fee Invoice: {invoice.invoice_number}",
            message=f"{invoice.title} (₹{invoice.amount_due:,.2f}) is due on {invoice.due_date.strftime('%d %b %Y')}.",
            link=fee_link,
        )
        db.session.commit()
        return invoice

    @staticmethod
    def record_fee_payment(
        student_id: int, fee_id: int, method: str = "Online / UPI"
    ) -> StudentFee:
        invoice = StudentFinanceRepository.get_by_id(fee_id)
        if not invoice or invoice.student_id != student_id:
            raise LookupError("Invoice not found.")

        invoice.amount_paid = invoice.amount_due
        invoice.paid_date = datetime.now(UTC).date()
        invoice.payment_method = (method or "Online / UPI").strip()
        invoice.refresh_status()
        db.session.commit()
        return invoice

    # 7. Assignments & Submissions
    @staticmethod
    def get_student_assignments(student: Student):
        enrollments = StudentEnrollmentRepository.get_active_with_courses(student.id)
        enrolled_course_ids = [e.course_id for e in enrollments]
        assignments = StudentAcademicsRepository.get_assignments_for_courses(
            enrolled_course_ids
        )
        submissions_map = {s.assignment_id: s for s in student.assignment_submissions}
        return assignments, submissions_map

    @staticmethod
    def _save_assignment_file(file_storage, old_filename=None) -> str:
        random_hex = secrets.token_hex(8)
        safe_name = secure_filename(file_storage.filename)
        stored_name = f"{random_hex}_{safe_name}"

        upload_dir = os.path.join(
            current_app.root_path, "static", "upload", "assignments"
        )
        os.makedirs(upload_dir, exist_ok=True)
        file_storage.save(os.path.join(upload_dir, stored_name))

        if old_filename:
            old_path = os.path.join(upload_dir, old_filename)
            if os.path.exists(old_path):
                os.remove(old_path)

        return stored_name

    @staticmethod
    def get_assignment_submission_context(student: Student, assignment_id: int):
        assignment = db.session.get(Assignment, assignment_id)
        if not assignment:
            raise LookupError("Assignment not found.")

        is_enrolled = StudentEnrollmentRepository.get_by_student_and_course(
            student.id, assignment.course_id, status=EnrollmentStatus.ENROLLED
        )
        if not is_enrolled:
            raise PermissionError("Not enrolled in this course.")

        existing_sub = StudentAcademicsRepository.get_submission(
            assignment.id, student.id
        )
        return assignment, existing_sub

    @staticmethod
    def submit_assignment(
        student: Student, assignment_id: int, submission_text: str, attachment_file
    ) -> SubmissionStatus:
        assignment, existing_sub = StudentService.get_assignment_submission_context(
            student, assignment_id
        )

        if existing_sub and existing_sub.status == SubmissionStatus.GRADED:
            raise StudentError(
                "This assignment has already been graded and cannot be resubmitted.",
                category="warning",
            )

        now_utc = datetime.now(UTC).replace(tzinfo=None)
        sub_status = (
            SubmissionStatus.LATE
            if now_utc > assignment.due_date
            else SubmissionStatus.SUBMITTED
        )

        saved_file = existing_sub.file_path if existing_sub else None
        if attachment_file and getattr(attachment_file, "filename", ""):
            saved_file = StudentService._save_assignment_file(
                attachment_file, old_filename=saved_file
            )

        text_val = submission_text.strip() if submission_text else None

        if existing_sub:
            existing_sub.submission_text = text_val
            existing_sub.file_path = saved_file
            existing_sub.status = sub_status
        else:
            db.session.add(
                AssignmentSubmission(
                    assignment_id=assignment.id,
                    student_id=student.id,
                    submission_text=text_val,
                    file_path=saved_file,
                    status=sub_status,
                )
            )

        db.session.commit()
        return sub_status
