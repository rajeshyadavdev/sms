import enum
from datetime import UTC, datetime

from app.extensions import db


class EnrollmentStatus(enum.Enum):
    ENROLLED = "ENROLLED"
    DROPPED = "DROPPED"
    COMPLETED = "COMPLETED"


class Course(db.Model):
    __tablename__ = "courses"

    id = db.Column(db.Integer, primary_key=True)
    code = db.Column(
        db.String(20), unique=True, nullable=False, index=True
    )  # e.g., "MATH-101"
    name = db.Column(db.String(120), nullable=False)  # e.g., "Mathematics"
    description = db.Column(db.Text, nullable=True)
    credits = db.Column(db.Integer, nullable=False, default=3)
    grade_level = db.Column(db.String(20), nullable=True)  # e.g., "Grade 10"
    is_active = db.Column(db.Boolean, nullable=False, default=True)
    created_at = db.Column(
        db.DateTime, nullable=False, default=lambda: datetime.now(UTC)
    )

    enrollments = db.relationship(
        "Enrollment", back_populates="course", cascade="all, delete-orphan"
    )

    timetable_slots = db.relationship(
        "TimetableSlot",
        back_populates="course",
        cascade="all, delete-orphan",
        order_by="TimetableSlot.start_time.asc()",
    )

    assignments = db.relationship(
        "Assignment", back_populates="course", cascade="all, delete-orphan"
    )

    teacher_id = db.Column(db.Integer, db.ForeignKey("teachers.id"), nullable=True)
    teacher = db.relationship("Teacher", back_populates="courses")

    def __repr__(self):
        return f"<Course {self.code} - {self.name}>"


class Enrollment(db.Model):
    __tablename__ = "enrollments"
    __table_args__ = (
        db.UniqueConstraint("student_id", "course_id", name="uq_student_course"),
    )

    id = db.Column(db.Integer, primary_key=True)
    student_id = db.Column(
        db.Integer,
        db.ForeignKey("students.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    course_id = db.Column(
        db.Integer,
        db.ForeignKey("courses.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )

    status = db.Column(
        db.Enum(EnrollmentStatus), nullable=False, default=EnrollmentStatus.ENROLLED
    )
    enrolled_at = db.Column(
        db.DateTime, nullable=False, default=lambda: datetime.now(UTC)
    )

    student = db.relationship("Student", back_populates="enrollments")
    course = db.relationship("Course", back_populates="enrollments")
