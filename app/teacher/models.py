from datetime import UTC, datetime

from app.extensions import db


class Teacher(db.Model):
    __tablename__ = "teachers"

    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey("users.id", ondelete="CASCADE"), unique=True, nullable=False)

    employee_id = db.Column(db.String(30), unique=True, nullable=False, index=True)  # e.g., "EMP-2026-001"
    first_name = db.Column(db.String(50), nullable=False)
    last_name = db.Column(db.String(50), nullable=False)
    department = db.Column(db.String(80), nullable=False)        # e.g., "Computer Science", "Mathematics"
    designation = db.Column(db.String(80), nullable=False, default="Assistant Professor")
    qualification = db.Column(db.String(120), nullable=True)     # e.g., "M.Tech, Ph.D."
    phone = db.Column(db.String(20), nullable=True)
    joining_date = db.Column(db.Date, nullable=False, default=lambda: datetime.now(UTC).date())

    created_at = db.Column(db.DateTime, nullable=False, default=lambda: datetime.now(UTC))

    user = db.relationship("User", back_populates="teacher_profile")
    courses = db.relationship("Course", back_populates="teacher")

    @property
    def full_name(self):
        return f"{self.first_name} {self.last_name}"

    def __repr__(self):
        return f"<Teacher {self.employee_id} - {self.full_name}>"
