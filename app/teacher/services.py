from datetime import date, datetime
from app.extensions import db
from app.main.services import NotificationService
from app.student.models import (
    Assignment,
    AttendanceRecord,
    AttendanceStatus,
    SubmissionStatus,
)
from app.teacher.repositories import (
    TeacherAssignmentRepository,
    TeacherAttendanceRepository,
    TeacherRepository,
)


class TeacherError(Exception):
    def __init__(self, message: str, category: str = "danger"):
        super().__init__(message)
        self.category = category


class TeacherService:
    @staticmethod
    def get_authorized_course(user, course_id: int):
        course = TeacherRepository.get_course_by_id(course_id)
        if not course:
            raise LookupError("Course not found.")
        if user.is_admin:
            return course
        if (
            user.is_teacher
            and user.teacher_profile
            and course.teacher_id == user.teacher_profile.id
        ):
            return course
        raise PermissionError("Access denied to this course.")

    @staticmethod
    def get_courses_for_user(user):
        if not (user.is_teacher or user.is_admin):
            raise PermissionError("Faculty or Admin access required.")
        if user.is_admin:
            return TeacherRepository.get_all_courses()
        if not user.teacher_profile:
            raise TeacherError(
                "No faculty profile is linked to your account yet.", category="warning"
            )
        return user.teacher_profile.courses

    @staticmethod
    def get_course_roster(user, course_id: int):
        course = TeacherService.get_authorized_course(user, course_id)
        enrollments = TeacherRepository.get_enrolled_roster(course.id)
        return course, enrollments

    @staticmethod
    def parse_attendance_date(date_str: str) -> date:
        try:
            return (
                datetime.strptime(date_str, "%Y-%m-%d").date()
                if date_str
                else date.today()
            )
        except ValueError:
            return date.today()

    @staticmethod
    def get_attendance_sheet(user, course_id: int, selected_date: date):
        course, enrollments = TeacherService.get_course_roster(user, course_id)
        students = [e.student for e in enrollments]
        existing_records = {
            rec.student_id: rec
            for rec in TeacherAttendanceRepository.get_for_course_and_date(
                course.id, selected_date
            )
        }
        return course, students, existing_records

    @staticmethod
    def save_bulk_attendance(
        user, course_id: int, selected_date: date, form_data: dict
    ):
        course, enrollments = TeacherService.get_course_roster(user, course_id)
        students = [e.student for e in enrollments]

        for student in students:
            status_val = form_data.get(f"status_{student.id}")
            remarks_val = (form_data.get(f"remarks_{student.id}") or "").strip() or None

            if status_val in AttendanceStatus.__members__:
                record = TeacherAttendanceRepository.get_student_record(
                    student.id, course.id, selected_date
                )
                if record:
                    record.status = AttendanceStatus[status_val]
                    record.remarks = remarks_val
                    record.marked_by_id = user.id
                else:
                    TeacherAttendanceRepository.add(
                        AttendanceRecord(
                            student_id=student.id,
                            course_id=course.id,
                            date=selected_date,
                            status=AttendanceStatus[status_val],
                            remarks=remarks_val,
                            marked_by_id=user.id,
                        )
                    )

        db.session.commit()
        return course

    @staticmethod
    def list_course_assignments(user, course_id: int):
        course = TeacherService.get_authorized_course(user, course_id)
        assignments = TeacherAssignmentRepository.get_by_course(course.id)
        return course, assignments

    @staticmethod
    def create_assignment(
        user,
        course_id: int,
        title: str,
        description: str,
        due_date: datetime,
        max_marks: float,
        submit_url_builder,
    ) -> Assignment:
        course = TeacherService.get_authorized_course(user, course_id)
        assignment = Assignment(
            course_id=course.id,
            title=title.strip(),
            description=description.strip() if description else None,
            due_date=due_date,
            max_marks=max_marks,
        )
        TeacherAssignmentRepository.add(assignment)

        NotificationService.notify_course_students(
            course_id=course.id,
            title=f"New Assignment in {course.code}",
            message=f"'{assignment.title}' is due on {assignment.due_date.strftime('%d %b %Y, %I:%M %p')}.",
            link=submit_url_builder(assignment.id),
        )
        db.session.commit()
        return assignment

    @staticmethod
    def get_assignment_submissions(user, assignment_id: int):
        assignment = TeacherAssignmentRepository.get_by_id(assignment_id)
        if not assignment:
            raise LookupError("Assignment not found.")
        course = TeacherService.get_authorized_course(user, assignment.course_id)
        submissions = TeacherAssignmentRepository.get_submissions_for_assignment(
            assignment.id
        )
        return course, assignment, submissions

    @staticmethod
    def grade_submission(
        user,
        submission_id: int,
        raw_marks: str,
        raw_feedback: str,
        assignments_link: str = "/students/me/assignments",
    ):
        submission = TeacherAssignmentRepository.get_submission_by_id(submission_id)
        if not submission:
            raise LookupError("Submission not found.")

        assignment = submission.assignment
        TeacherService.get_authorized_course(user, assignment.course_id)

        try:
            marks = float(raw_marks)
        except (TypeError, ValueError):
            raise TeacherError("Invalid marks value.", assignment_id=assignment.id)

        if marks < 0 or marks > assignment.max_marks:
            raise TeacherError(f"Marks must be between 0 and {assignment.max_marks}.")

        feedback = (raw_feedback or "").strip() or None
        submission.marks_awarded = marks
        submission.teacher_feedback = feedback
        submission.status = SubmissionStatus.GRADED

        TeacherAssignmentRepository.upsert_assignment_grade(
            student_id=submission.student_id,
            course_id=assignment.course_id,
            term=assignment.title[:30],
            marks=marks,
            max_marks=assignment.max_marks,
            remarks=feedback,
            graded_by_id=user.id,
        )

        NotificationService.notify_user(
            user_id=submission.student.user_id,
            title=f"Assignment Graded: {assignment.course.code}",
            message=f"You scored {marks}/{assignment.max_marks} on '{assignment.title}'.",
            link=assignments_link,
        )
        db.session.commit()
        return submission, assignment
