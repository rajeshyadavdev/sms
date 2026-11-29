import enum
from datetime import UTC, datetime
from typing import TYPE_CHECKING

from app.extensions import db

if TYPE_CHECKING:
    from app.course.models import Course  # noqa: F401


class Gender(enum.Enum):
    MALE = "MALE"
    FEMALE = "FEMALE"
    OTHER = "OTHER"


class GradeLevel(enum.Enum):
    NURSERY = "Nursery"
    LKG = "LKG"
    UKG = "UKG"
    CLASS_1 = "Class 1"
    CLASS_2 = "Class 2"
    CLASS_3 = "Class 3"
    CLASS_4 = "Class 4"
    CLASS_5 = "Class 5"
    CLASS_6 = "Class 6"
    CLASS_7 = "Class 7"
    CLASS_8 = "Class 8"
    CLASS_9 = "Class 9"
    CLASS_10 = "Class 10"
    CLASS_11 = "Class 11"
    CLASS_12 = "Class 12"


class Section(enum.Enum):
    SECTION_A = "A"
    SECTION_B = "B"
    SECTION_C = "C"
    SECTION_D = "D"
    SECTION_E = "E"
    SECTION_F = "F"
    SECTION_G = "G"
    SECTION_H = "H"


class GuardianRelation(enum.Enum):
    FATHER = "Father"
    MOTHER = "Mother"
    BROTHER = "Brother"
    SISTER = "Sister"
    GRANDFATHER = "Grandfather"
    GRANDMOTHER = "Grandmother"
    UNCLE = "Uncle"
    AUNT = "Aunt"
    LOCAL_GUARDIAN = "Local Guardian"
    OTHER = "Other"


class Student(db.Model):
    __tablename__ = "students"

    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(
        db.Integer, db.ForeignKey("users.id"), unique=True, nullable=False
    )

    # Academic Identity
    roll_number = db.Column(db.String(30), unique=True, nullable=False, index=True)
    admission_number = db.Column(db.String(30), unique=True, nullable=False)
    admission_date = db.Column(
        db.Date, nullable=False, default=lambda: datetime.now(UTC).date()
    )
    grade_level = db.Column(
        db.Enum(GradeLevel), nullable=False
    )  # e.g., "Grade 10", "B.Tech Sem 3"
    section = db.Column(db.Enum(Section), nullable=True)  # e.g., "A", "B"

    # Personal Details
    first_name = db.Column(db.String(50), nullable=False)
    last_name = db.Column(db.String(50), nullable=False)
    date_of_birth = db.Column(db.Date, nullable=False)
    gender = db.Column(db.Enum(Gender), nullable=False)
    phone = db.Column(db.String(20), nullable=True)
    address = db.Column(db.Text, nullable=True)

    # Guardian / Emergency Contact
    guardian_name = db.Column(db.String(100), nullable=False)
    guardian_relation = db.Column(
        db.Enum(GuardianRelation), nullable=False, default="Parent"
    )
    guardian_phone = db.Column(db.String(20), nullable=False)
    guardian_email = db.Column(db.String(120), nullable=True)

    # Timestamps
    created_at = db.Column(
        db.DateTime(timezone=True),
        nullable=False,
        default=lambda: datetime.now(UTC),
        server_default=db.func.now(),
    )
    updated_at = db.Column(
        db.DateTime(timezone=True),
        nullable=False,
        onupdate=lambda: datetime.now(UTC),
        default=lambda: datetime.now(UTC),
        server_default=db.func.now(),
    )

    # Relationships
    user = db.relationship("User", back_populates="student_profile")

    leave_requests = db.relationship(
        "LeaveRequest",
        back_populates="student",
        cascade="all, delete-orphan",
        order_by="LeaveRequest.created_at.desc()",
    )

    enrollments = db.relationship(
        "Enrollment", back_populates="student", cascade="all, delete-orphan"
    )

    attendance_records = db.relationship(
        "AttendanceRecord",
        back_populates="student",
        cascade="all, delete-orphan",
        order_by="AttendanceRecord.date.desc()",
    )

    grade_records = db.relationship(
        "GradeRecord",
        back_populates="student",
        cascade="all, delete-orphan",
        order_by="GradeRecord.created_at.desc()",
    )

    fee_invoices = db.relationship(
        "StudentFee",
        back_populates="student",
        cascade="all, delete-orphan",
        order_by="StudentFee.due_date.desc()",
    )

    assignment_submissions = db.relationship(
        "AssignmentSubmission", back_populates="student", cascade="all, delete-orphan"
    )

    @property
    def full_name(self):
        return f"{self.first_name} {self.last_name}"

    

    def __repr__(self):
        return f"<Student {self.roll_number} - {self.full_name}>"


class LeaveStatus(enum.Enum):
    PENDING = "PENDING"
    APPROVED = "APPROVED"
    REJECTED = "REJECTED"


class LeaveType(enum.Enum):
    SICK = "SICK"
    PERSONAL = "PERSONAL"
    FAMILY = "FAMILY"
    ACADEMIC = "ACADEMIC"
    OTHER = "OTHER"


class LeaveRequest(db.Model):
    __tablename__ = "leave_requests"

    id = db.Column(db.Integer, primary_key=True)
    student_id = db.Column(
        db.Integer,
        db.ForeignKey("students.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )

    leave_type = db.Column(db.Enum(LeaveType), nullable=False, default=LeaveType.SICK)
    start_date = db.Column(db.Date, nullable=False)
    end_date = db.Column(db.Date, nullable=False)
    reason = db.Column(db.Text, nullable=False)

    status = db.Column(
        db.Enum(LeaveStatus), nullable=False, default=LeaveStatus.PENDING
    )
    reviewed_by_id = db.Column(db.Integer, db.ForeignKey("users.id"), nullable=True)
    admin_remarks = db.Column(db.String(255), nullable=True)

    created_at = db.Column(
        db.DateTime, nullable=False, default=lambda: datetime.now(UTC)
    )
    updated_at = db.Column(
        db.DateTime,
        nullable=False,
        default=lambda: datetime.now(UTC),
        onupdate=lambda: datetime.now(UTC),
    )

    student = db.relationship("Student", back_populates="leave_requests")
    reviewed_by = db.relationship("User", foreign_keys=[reviewed_by_id])

    @property
    def total_days(self):
        return (self.end_date - self.start_date).days + 1


class DayOfWeek(enum.IntEnum):
    MONDAY = 0
    TUESDAY = 1
    WEDNESDAY = 2
    THURSDAY = 3
    FRIDAY = 4
    SATURDAY = 5


class TimetableSlot(db.Model):
    __tablename__ = "timetable_slots"

    id = db.Column(db.Integer, primary_key=True)
    course_id = db.Column(
        db.Integer,
        db.ForeignKey("courses.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )

    day_of_week = db.Column(db.Enum(DayOfWeek), nullable=False)
    start_time = db.Column(db.Time, nullable=False)  # e.g., time(9, 0)
    end_time = db.Column(db.Time, nullable=False)  # e.g., time(10, 0)
    room_number = db.Column(db.String(30), nullable=True)  # e.g., "Room 204", "Lab B"
    teacher_name = db.Column(
        db.String(100), nullable=True
    )  # Optional display name until Teacher FK is linked

    course = db.relationship("Course", back_populates="timetable_slots")


class AttendanceStatus(enum.Enum):
    PRESENT = "PRESENT"
    ABSENT = "ABSENT"
    LATE = "LATE"
    EXCUSED = "EXCUSED"


class AttendanceRecord(db.Model):
    __tablename__ = "attendance_records"
    __table_args__ = (
        db.UniqueConstraint(
            "student_id", "course_id", "date", name="uq_student_course_date"
        ),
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

    date = db.Column(db.Date, nullable=False, index=True)
    status = db.Column(
        db.Enum(AttendanceStatus), nullable=False, default=AttendanceStatus.PRESENT
    )
    remarks = db.Column(db.String(200), nullable=True)

    marked_by_id = db.Column(db.Integer, db.ForeignKey("users.id"), nullable=True)
    created_at = db.Column(
        db.DateTime, nullable=False, default=lambda: datetime.now(UTC)
    )

    student = db.relationship("Student", back_populates="attendance_records")
    course = db.relationship("Course")
    marked_by = db.relationship("User", foreign_keys=[marked_by_id])


class AssessmentType(enum.Enum):
    QUIZ = "QUIZ"
    ASSIGNMENT = "ASSIGNMENT"
    MIDTERM = "MIDTERM"
    FINAL = "FINAL"
    PRACTICAL = "PRACTICAL"


class GradeRecord(db.Model):
    __tablename__ = "grade_records"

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

    term = db.Column(
        db.String(30), nullable=False, default="Term 1 2026"
    )  # e.g., "Semester 1", "Midterm 2026"
    assessment_type = db.Column(
        db.Enum(AssessmentType), nullable=False, default=AssessmentType.FINAL
    )
    marks_obtained = db.Column(db.Float, nullable=False)
    max_marks = db.Column(db.Float, nullable=False, default=100.0)
    remarks = db.Column(db.String(200), nullable=True)

    graded_by_id = db.Column(db.Integer, db.ForeignKey("users.id"), nullable=True)
    created_at = db.Column(
        db.DateTime, nullable=False, default=lambda: datetime.now(UTC)
    )

    student = db.relationship("Student", back_populates="grade_records")
    course = db.relationship("Course")
    graded_by = db.relationship("User", foreign_keys=[graded_by_id])

    @property
    def percentage(self):
        if not self.max_marks or self.max_marks <= 0:
            return 0.0
        return round((self.marks_obtained / self.max_marks) * 100, 1)

    @property
    def letter_grade(self):
        pct = self.percentage
        if pct >= 90:
            return "A+"
        elif pct >= 80:
            return "A"
        elif pct >= 70:
            return "B+"
        elif pct >= 60:
            return "B"
        elif pct >= 50:
            return "C"
        elif pct >= 40:
            return "D"
        return "F"

    @property
    def grade_points(self):
        # 10-point CGPA scale (standard in Indian schools/universities)
        mapping = {
            "A+": 10.0,
            "A": 9.0,
            "B+": 8.0,
            "B": 7.0,
            "C": 6.0,
            "D": 5.0,
            "F": 0.0,
        }
        return mapping.get(self.letter_grade, 0.0)


class FeeStatus(enum.Enum):
    PENDING = "PENDING"
    PARTIAL = "PARTIAL"
    PAID = "PAID"
    OVERDUE = "OVERDUE"


class StudentFee(db.Model):
    __tablename__ = "student_fees"

    id = db.Column(db.Integer, primary_key=True)
    student_id = db.Column(
        db.Integer,
        db.ForeignKey("students.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )

    invoice_number = db.Column(
        db.String(30), unique=True, nullable=False
    )  # e.g., "INV-2026-001"
    title = db.Column(db.String(100), nullable=False)  # e.g., "Term 1 Tuition Fee"
    academic_term = db.Column(db.String(30), nullable=False, default="2026-27")

    amount_due = db.Column(db.Float, nullable=False)
    amount_paid = db.Column(db.Float, nullable=False, default=0.0)
    due_date = db.Column(db.Date, nullable=False)
    paid_date = db.Column(db.Date, nullable=True)
    payment_method = db.Column(
        db.String(40), nullable=True
    )  # e.g., "UPI", "Bank Transfer", "Cash"

    status = db.Column(db.Enum(FeeStatus), nullable=False, default=FeeStatus.PENDING)
    created_at = db.Column(
        db.DateTime, nullable=False, default=lambda: datetime.now(UTC)
    )

    student = db.relationship("Student", back_populates="fee_invoices")

    @property
    def balance_due(self):
        return max(round(self.amount_due - self.amount_paid, 2), 0.0)

    def refresh_status(self):
        if self.amount_paid >= self.amount_due:
            self.status = FeeStatus.PAID
        elif self.amount_paid > 0:
            self.status = FeeStatus.PARTIAL
        elif self.due_date < datetime.now(UTC).date():
            self.status = FeeStatus.OVERDUE
        else:
            self.status = FeeStatus.PENDING


class SubmissionStatus(enum.Enum):
    SUBMITTED = "SUBMITTED"
    LATE = "LATE"
    GRADED = "GRADED"


class Assignment(db.Model):
    __tablename__ = "assignments"

    id = db.Column(db.Integer, primary_key=True)
    course_id = db.Column(
        db.Integer,
        db.ForeignKey("courses.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )

    title = db.Column(db.String(150), nullable=False)
    description = db.Column(db.Text, nullable=True)
    due_date = db.Column(db.DateTime, nullable=False)
    max_marks = db.Column(db.Float, nullable=False, default=100.0)
    created_at = db.Column(
        db.DateTime, nullable=False, default=lambda: datetime.now(UTC)
    )

    course = db.relationship("Course", back_populates="assignments")
    submissions = db.relationship(
        "AssignmentSubmission",
        back_populates="assignment",
        cascade="all, delete-orphan",
    )


class AssignmentSubmission(db.Model):
    __tablename__ = "assignment_submissions"
    __table_args__ = (
        db.UniqueConstraint(
            "assignment_id", "student_id", name="uq_assignment_student"
        ),
    )

    id = db.Column(db.Integer, primary_key=True)
    assignment_id = db.Column(
        db.Integer,
        db.ForeignKey("assignments.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    student_id = db.Column(
        db.Integer,
        db.ForeignKey("students.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )

    submission_text = db.Column(db.Text, nullable=True)
    file_path = db.Column(
        db.String(255), nullable=True
    )  # Stored filename under static/upload/assignments/
    status = db.Column(
        db.Enum(SubmissionStatus), nullable=False, default=SubmissionStatus.SUBMITTED
    )

    marks_awarded = db.Column(db.Float, nullable=True)
    teacher_feedback = db.Column(db.Text, nullable=True)
    submitted_at = db.Column(
        db.DateTime,
        nullable=False,
        default=lambda: datetime.now(UTC),
        onupdate=lambda: datetime.now(UTC),
    )

    assignment = db.relationship("Assignment", back_populates="submissions")
    student = db.relationship("Student", back_populates="assignment_submissions")
