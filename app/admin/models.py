from datetime import UTC, datetime

from app.extensions import db


class Department(db.Model):
    __tablename__ = "departments"

    id = db.Column(db.Integer, primary_key=True)
    code = db.Column(db.String(20), unique=True, nullable=False)  # e.g., "CSE", "MATH"
    name = db.Column(
        db.String(100), unique=True, nullable=False
    )  # e.g., "Computer Science"
    head_of_dept = db.Column(db.String(100), nullable=True)
    description = db.Column(db.Text, nullable=True)
    created_at = db.Column(
        db.DateTime, nullable=False, default=lambda: datetime.now(UTC)
    )


class FeeStructure(db.Model):
    __tablename__ = "fee_structures"

    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(100), nullable=False)  # e.g., "Annual Tuition Fee"
    grade_level = db.Column(db.String(30), nullable=False)  # e.g., "Grade 10"
    academic_session = db.Column(db.String(30), nullable=False, default="2026-27")
    amount = db.Column(db.Float, nullable=False)
    frequency = db.Column(
        db.String(30), nullable=False, default="Term-wise"
    )  # Annual, Term-wise, Monthly
    created_at = db.Column(
        db.DateTime, nullable=False, default=lambda: datetime.now(UTC)
    )


class AuditLog(db.Model):
    __tablename__ = "audit_logs"

    id = db.Column(db.Integer, primary_key=True)
    actor_id = db.Column(db.Integer, db.ForeignKey("users.id"), nullable=True)
    action = db.Column(
        db.String(100), nullable=False
    )  # e.g., "ROLE_UPDATED", "LEAVE_APPROVED"
    target = db.Column(
        db.String(120), nullable=True
    )  # e.g., "User #4 (rahul@eduflow.com)"
    details = db.Column(db.String(255), nullable=True)
    created_at = db.Column(
        db.DateTime,
        nullable=False,
        default=lambda: datetime.now(UTC),
        index=True,
    )

    actor = db.relationship("User", foreign_keys=[actor_id])
