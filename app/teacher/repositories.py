from datetime import date

from app.core.base_repository import BaseRepository
from app.course.models import Course, Enrollment, EnrollmentStatus
from app.extensions import db
from app.student.models import (
    AssessmentType,
    Assignment,
    AssignmentSubmission,
    AttendanceRecord,
    GradeRecord,
    Student,
)
from app.teacher.models import Teacher


class TeacherRepository(BaseRepository):
    model = Teacher

    @classmethod
    def get_all_courses(cls):
        return Course.query.order_by(Course.code.asc()).all()

    @classmethod
    def get_course_by_id(cls, course_id: int):
        return db.session.get(Course, course_id)

    @classmethod
    def get_enrolled_roster(cls, course_id: int):
        return (
            Enrollment.query.join(Student)
            .filter(
                Enrollment.course_id == course_id,
                Enrollment.status == EnrollmentStatus.ENROLLED,
            )
            .order_by(Student.roll_number.asc())
            .all()
        )


class TeacherAttendanceRepository(BaseRepository):
    model = AttendanceRecord

    @classmethod
    def get_for_course_and_date(cls, course_id: int, target_date: date):
        return AttendanceRecord.query.filter_by(
            course_id=course_id, date=target_date
        ).all()

    @classmethod
    def get_student_record(cls, student_id: int, course_id: int, target_date: date):
        return AttendanceRecord.query.filter_by(
            student_id=student_id,
            course_id=course_id,
            date=target_date,
        ).first()


class TeacherAssignmentRepository(BaseRepository):
    model = Assignment

    @classmethod
    def get_by_course(cls, course_id: int):
        return (
            Assignment.query.filter_by(course_id=course_id)
            .order_by(Assignment.due_date.desc())
            .all()
        )

    @classmethod
    def get_submission_by_id(cls, submission_id: int):
        return db.session.get(AssignmentSubmission, submission_id)

    @classmethod
    def get_submissions_for_assignment(cls, assignment_id: int):
        return (
            AssignmentSubmission.query.join(Student)
            .filter(AssignmentSubmission.assignment_id == assignment_id)
            .order_by(Student.roll_number.asc())
            .all()
        )

    @classmethod
    def upsert_assignment_grade(
        cls,
        student_id: int,
        course_id: int,
        term: str,
        marks: float,
        max_marks: float,
        remarks: str,
        graded_by_id: int,
    ) -> None:
        grade_rec = GradeRecord.query.filter_by(
            student_id=student_id,
            course_id=course_id,
            assessment_type=AssessmentType.ASSIGNMENT,
            term=term,
        ).first()

        if grade_rec:
            grade_rec.marks_obtained = marks
            grade_rec.max_marks = max_marks
            grade_rec.remarks = remarks
            grade_rec.graded_by_id = graded_by_id
        else:
            db.session.add(
                GradeRecord(
                    student_id=student_id,
                    course_id=course_id,
                    term=term,
                    assessment_type=AssessmentType.ASSIGNMENT,
                    marks_obtained=marks,
                    max_marks=max_marks,
                    remarks=remarks,
                    graded_by_id=graded_by_id,
                )
            )
