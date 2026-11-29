from datetime import date

from flask_wtf import FlaskForm
from flask_wtf.file import FileAllowed, FileField, FileRequired
from sqlalchemy import func, select
from wtforms import (
    DateField,
    FloatField,
    PasswordField,
    SelectField,
    StringField,
    SubmitField,
    TextAreaField,
)
from wtforms.validators import (
    DataRequired,
    Email,
    Length,
    NumberRange,
    Optional,
    Regexp,
    ValidationError,
)

from app.auth.models import User
from app.extensions import db
from app.student.models import (
    AssessmentType,
    AttendanceStatus,
    Gender,
    GradeLevel,
    GuardianRelation,
    LeaveType,
    Section,
    Student,
    StudentFee,
)


class StudentForm(FlaskForm):
    # Login Credentials
    username = StringField(
        "Username",
        validators=[
            DataRequired(),
            Length(min=3, max=30),
            Regexp(
                r"^[A-Za-z0-9_.-]+$",
                message="Username can only contain letters, numbers, dots, underscores, and hyphens.",
            ),
        ],
    )
    email = StringField(
        "Email Address", validators=[DataRequired(), Email(), Length(max=120)]
    )
    password = PasswordField(
        "Initial Password", validators=[DataRequired(), Length(min=6)]
    )

    # Academic Details
    roll_number = StringField(
        "Roll Number", validators=[DataRequired(), Length(max=30)]
    )
    admission_number = StringField(
        "Admission Number", validators=[DataRequired(), Length(max=30)]
    )
    admission_date = DateField(
        "Admission Date", default=date.today, validators=[DataRequired()]
    )
    grade_level = SelectField(
        "Grade / Class",
        choices=[(gl.name, gl.value) for gl in GradeLevel],
        default=GradeLevel.CLASS_1.name,
        validators=[DataRequired()],
    )
    section = SelectField(
        "Section", choices=[(s.name, s.value) for s in Section], validators=[Optional()]
    )

    # Personal Details
    first_name = StringField("First Name", validators=[DataRequired(), Length(max=50)])
    last_name = StringField("Last Name", validators=[Optional(), Length(max=50)])
    date_of_birth = DateField("Date of Birth", validators=[DataRequired()])
    gender = SelectField(
        "Gender",
        choices=[(g.name, g.value.title()) for g in Gender],
        default=Gender.MALE.name,
        validators=[DataRequired()],
    )
    phone = StringField("Phone Number", validators=[Optional(), Length(max=20)])
    address = TextAreaField("Address", validators=[Optional()])

    # Guardian Details
    guardian_name = StringField(
        "Guardian Name", validators=[DataRequired(), Length(max=100)]
    )
    guardian_relation = SelectField(
        "Relationship",
        choices=[(gr.name, gr.value) for gr in GuardianRelation],
        default=GuardianRelation.FATHER.name,
        validators=[DataRequired(message="Please select guardian relationship.")],
    )
    guardian_phone = StringField(
        "Guardian Phone", validators=[DataRequired(), Length(max=20)]
    )
    guardian_email = StringField("Guardian Email", validators=[Optional(), Email()])

    submit = SubmitField("Enroll Student")

    def validate_username(self, field):
        clean_username = field.data.strip().lower()
        if db.session.scalar(
            select(User).where(func.lower(User.username) == clean_username)
        ):
            raise ValidationError("Username already exists.")

    def validate_email(self, field):
        clean_email = field.data.strip().lower()
        if db.session.scalar(select(User).where(func.lower(User.email) == clean_email)):
            raise ValidationError("Email is already registered.")

    def validate_roll_number(self, field):
        if db.session.scalar(
            select(Student).where(Student.roll_number == field.data.strip())
        ):
            raise ValidationError("Roll number already exists.")

    def validate_admission_number(self, field):
        if db.session.scalar(
            select(Student).where(Student.admission_number == field.data.strip())
        ):
            raise ValidationError("Admission number already exists.")


class EditStudentForm(FlaskForm):
    # Account Info (no password required when editing)
    username = StringField(
        "Username", validators=[DataRequired(), Length(min=2, max=20)]
    )
    email = StringField("Email Address", validators=[DataRequired(), Email()])

    # Academic Details
    roll_number = StringField(
        "Roll Number", validators=[DataRequired(), Length(max=30)]
    )
    admission_number = StringField(
        "Admission Number", validators=[DataRequired(), Length(max=30)]
    )
    admission_date = DateField("Admission Date", validators=[DataRequired()])

    grade_level = SelectField(
        "Grade / Class",
        choices=[(gl.name, gl.value) for gl in GradeLevel],
        default=GradeLevel.CLASS_1.name,
        validators=[DataRequired()],
    )
    section = SelectField(
        "Section", choices=[(s.name, s.value) for s in Section], validators=[Optional()]
    )

    # Personal Details
    first_name = StringField("First Name", validators=[DataRequired(), Length(max=50)])
    last_name = StringField("Last Name", validators=[DataRequired(), Length(max=50)])
    date_of_birth = DateField("Date of Birth", validators=[DataRequired()])
    gender = SelectField(
        "Gender",
        choices=[(g.name, g.value.title()) for g in Gender],
        validators=[DataRequired()],
    )
    phone = StringField("Phone Number", validators=[Optional(), Length(max=20)])
    address = TextAreaField("Address", validators=[Optional()])

    # Guardian Details
    guardian_name = StringField(
        "Guardian Name", validators=[DataRequired(), Length(max=100)]
    )
    guardian_relation = SelectField(
        "Relationship",
        choices=[(gr.name, gr.value) for gr in GuardianRelation],
        default=GuardianRelation.FATHER.name,
        validators=[DataRequired(message="Please select guardian relationship.")],
    )
    guardian_phone = StringField(
        "Guardian Phone", validators=[DataRequired(), Length(max=20)]
    )
    guardian_email = StringField("Guardian Email", validators=[Optional(), Email()])

    submit = SubmitField("Save Changes")

    def __init__(self, student, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.student = student

    def validate_username(self, field):
        val = field.data.strip()
        if (
            val != self.student.user.username
            and User.query.filter_by(username=val).first()
        ):
            raise ValidationError("Username already exists.")

    def validate_email(self, field):
        val = field.data.strip().lower()
        if val != self.student.user.email and User.query.filter_by(email=val).first():
            raise ValidationError("Email is already registered.")

    def validate_roll_number(self, field):
        val = field.data.strip()
        if (
            val != self.student.roll_number
            and Student.query.filter_by(roll_number=val).first()
        ):
            raise ValidationError("Roll number already exists.")

    def validate_admission_number(self, field):
        val = field.data.strip()
        if (
            val != self.student.admission_number
            and Student.query.filter_by(admission_number=val).first()
        ):
            raise ValidationError("Admission number already exists.")


class BulkUploadForm(FlaskForm):
    csv_file = FileField(
        "Student CSV File",
        validators=[
            FileRequired(message="Please select a CSV file."),
            FileAllowed(["csv"], "Only .csv files are allowed!"),
        ],
    )
    submit = SubmitField("Upload & Import Students")


class GuardianForm(FlaskForm):
    guardian_name = StringField(
        "Guardian Name", validators=[DataRequired(), Length(max=100)]
    )
    guardian_relation = SelectField(
        "Relationship",
        choices=[
            ("Father", "Father"),
            ("Mother", "Mother"),
            ("Grandparent", "Grandparent"),
            ("Local Guardian", "Local Guardian"),
            ("Other", "Other"),
        ],
        validators=[DataRequired()],
    )
    guardian_phone = StringField(
        "Guardian Phone", validators=[DataRequired(), Length(max=20)]
    )
    guardian_email = StringField("Guardian Email", validators=[Optional(), Email()])
    submit = SubmitField("Save Guardian Details")


class LeaveRequestForm(FlaskForm):
    leave_type = SelectField(
        "Leave Type",
        choices=[(lt.name, lt.value.title()) for lt in LeaveType],
        validators=[DataRequired()],
    )
    start_date = DateField("From Date", default=date.today, validators=[DataRequired()])
    end_date = DateField("To Date", default=date.today, validators=[DataRequired()])
    reason = TextAreaField(
        "Reason for Leave",
        validators=[
            DataRequired(),
            Length(
                min=10,
                max=500,
                message="Please provide a clear reason (10–500 characters).",
            ),
        ],
    )
    submit = SubmitField("Submit Leave Request")

    def validate_end_date(self, field):
        if self.start_date.data and field.data < self.start_date.data:
            raise ValidationError("End date cannot be earlier than start date.")


class MarkAttendanceForm(FlaskForm):
    course_id = SelectField("Course", coerce=int, validators=[DataRequired()])
    date = DateField("Date", default=date.today, validators=[DataRequired()])
    status = SelectField(
        "Status",
        choices=[(s.name, s.value.title()) for s in AttendanceStatus],
        validators=[DataRequired()],
    )
    remarks = StringField(
        "Remarks (Optional)", validators=[Optional(), Length(max=200)]
    )
    submit = SubmitField("Save Attendance")


class GradeEntryForm(FlaskForm):
    course_id = SelectField("Course", coerce=int, validators=[DataRequired()])
    term = StringField(
        "Term / Semester",
        default="Term 1 2026",
        validators=[DataRequired(), Length(max=30)],
    )
    assessment_type = SelectField(
        "Assessment Type",
        choices=[(a.name, a.value.title()) for a in AssessmentType],
        validators=[DataRequired()],
    )
    marks_obtained = FloatField(
        "Marks Obtained", validators=[DataRequired(), NumberRange(min=0)]
    )
    max_marks = FloatField(
        "Maximum Marks", default=100.0, validators=[DataRequired(), NumberRange(min=1)]
    )
    remarks = StringField(
        "Remarks (Optional)", validators=[Optional(), Length(max=200)]
    )
    submit = SubmitField("Save Marks / Grade")

    def validate_marks_obtained(self, field):
        if self.max_marks.data is not None and field.data > self.max_marks.data:
            raise ValidationError("Marks obtained cannot exceed maximum marks.")


class FeeInvoiceForm(FlaskForm):
    invoice_number = StringField(
        "Invoice Number", validators=[DataRequired(), Length(max=30)]
    )
    title = StringField("Fee Title", validators=[DataRequired(), Length(max=100)])
    academic_term = StringField(
        "Academic Session",
        default="2026-27",
        validators=[DataRequired(), Length(max=30)],
    )
    amount_due = FloatField(
        "Amount (₹)", validators=[DataRequired(), NumberRange(min=1)]
    )
    due_date = DateField("Due Date", default=date.today, validators=[DataRequired()])
    submit = SubmitField("Create Fee Invoice")

    def validate_invoice_number(self, field):
        if StudentFee.query.filter_by(invoice_number=field.data.strip()).first():
            raise ValidationError("Invoice number already exists.")


class AssignmentSubmissionForm(FlaskForm):
    submission_text = TextAreaField(
        "Answer / Submission Notes", validators=[Optional(), Length(max=5000)]
    )
    attachment = FileField(
        "Attach File (PDF, DOCX, ZIP, Image)",
        validators=[
            FileAllowed(
                ["pdf", "doc", "docx", "zip", "txt", "png", "jpg", "jpeg"],
                "Unsupported file type!",
            )
        ],
    )
    submit = SubmitField("Submit Assignment")

    def validate(self, extra_validators=None):
        if not super().validate(extra_validators=extra_validators):
            return False
        has_text = bool(self.submission_text.data and self.submission_text.data.strip())
        has_file = bool(self.attachment.data and self.attachment.data.filename)
        if not has_text and not has_file:
            self.submission_text.errors.append(
                "Please enter written text or attach a file before submitting."
            )
            return False
        return True
