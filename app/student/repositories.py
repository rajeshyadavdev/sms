from sqlalchemy import or_

from app.auth.models import User
from app.core.base_repository import BaseRepository
from app.course.models import Course, Enrollment, EnrollmentStatus
from app.extensions import db
from app.student.models import (
    AssessmentType,
    Assignment,
    AssignmentSubmission,
    AttendanceRecord,
    GradeRecord,
    LeaveRequest,
    Student,
    StudentFee,
    TimetableSlot,
)


class StudentRepository(BaseRepository):
    model = Student

    @classmethod
    def get_paginated(cls, page: int = 1, per_page: int = 10, search_query: str = ""):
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
        return query.order_by(Student.roll_number.asc()).paginate(
            page=page, per_page=per_page, error_out=False
        )

    @classmethod
    def get_all_with_users(cls):
        return Student.query.join(User).order_by(Student.roll_number.asc()).all()

    @classmethod
    def get_by_roll_number(cls, roll_number: str):
        return Student.query.filter_by(roll_number=roll_number).first()

    @classmethod
    def get_by_admission_number(cls, admission_number: str):
        return Student.query.filter_by(admission_number=admission_number).first()


class StudentEnrollmentRepository(BaseRepository):
    model = Enrollment

    @classmethod
    def get_active_with_courses(cls, student_id: int):
        return (
            Enrollment.query.join(Course)
            .filter(
                Enrollment.student_id == student_id,
                Enrollment.status == EnrollmentStatus.ENROLLED,
            )
            .order_by(Course.code.asc())
            .all()
        )

    @classmethod
    def get_enrolled_courses(cls, student_id: int):
        return (
            Course.query.join(Enrollment)
            .filter(
                Enrollment.student_id == student_id,
                Enrollment.status == EnrollmentStatus.ENROLLED,
            )
            .order_by(Course.code.asc())
            .all()
        )

    @classmethod
    def get_available_courses(cls, enrolled_course_ids: set[int]):
        return (
            Course.query.filter(
                Course.is_active.is_(True), ~Course.id.in_(enrolled_course_ids)
            )
            .order_by(Course.code.asc())
            .all()
        )

    @classmethod
    def get_by_student_and_course(cls, student_id: int, course_id: int, status=None):
        query = Enrollment.query.filter_by(student_id=student_id, course_id=course_id)
        if status is not None:
            query = query.filter_by(status=status)
        return query.first()


class StudentAcademicsRepository:
    @staticmethod
    def get_timetable_slots(course_ids: list[int]):
        if not course_ids:
            return []
        return (
            TimetableSlot.query.join(Course)
            .filter(TimetableSlot.course_id.in_(course_ids))
            .order_by(TimetableSlot.day_of_week.asc(), TimetableSlot.start_time.asc())
            .all()
        )

    @staticmethod
    def get_attendance_record(student_id: int, course_id: int, target_date):
        return AttendanceRecord.query.filter_by(
            student_id=student_id, course_id=course_id, date=target_date
        ).first()

    @staticmethod
    def get_grade_record(
        student_id: int, course_id: int, term: str, assessment_type: AssessmentType
    ):
        return GradeRecord.query.filter_by(
            student_id=student_id,
            course_id=course_id,
            term=term,
            assessment_type=assessment_type,
        ).first()

    @staticmethod
    def get_assignments_for_courses(course_ids: list[int]):
        if not course_ids:
            return []
        return (
            Assignment.query.filter(Assignment.course_id.in_(course_ids))
            .order_by(Assignment.due_date.asc())
            .all()
        )

    @staticmethod
    def get_submission(assignment_id: int, student_id: int):
        return AssignmentSubmission.query.filter_by(
            assignment_id=assignment_id, student_id=student_id
        ).first()


class StudentFinanceRepository(BaseRepository):
    model = StudentFee


class StudentLeaveRepository(BaseRepository):
    model = LeaveRequest
