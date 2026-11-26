import enum
from datetime import UTC, datetime

from flask import current_app, url_for
from flask_login import UserMixin
from itsdangerous import URLSafeTimedSerializer as Serializer
from itsdangerous.exc import BadData
from werkzeug.security import check_password_hash, generate_password_hash

from app.extensions import db


class UserRole(enum.Enum):
    USER = "user"
    STUDENT = "student"
    TEACHER = "teacher"
    ADMIN = "admin"


class AccountStatus(enum.Enum):
    ACTIVE = "active"
    PENDING = "pending"
    SUSPENDED = "suspended"


class User(UserMixin, db.Model):
    __tablename__ = "users"

    id = db.Column(db.Integer, primary_key=True)

    username = db.Column(db.String(120), nullable=False)

    email = db.Column(db.String(120), unique=True, nullable=False, index=True)

    image_file = db.Column(db.String(64), nullable=False, default="default.jpg")

    password_hash = db.Column(db.String(256), nullable=False)

    role = db.Column(
        db.Enum(UserRole), nullable=False, default=UserRole.USER, server_default="USER"
    )

    account_status = db.Column(
        db.Enum(AccountStatus),
        nullable=False,
        default=AccountStatus.ACTIVE,
        server_default="ACTIVE",
    )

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

    # # One-to-One Profiles
    student_profile = db.relationship(
        "Student", back_populates="user", uselist=False, cascade="all, delete-orphan"
    )
    teacher_profile = db.relationship(
        "Teacher", back_populates="user", uselist=False, cascade="all, delete-orphan"
    )

    def set_password(self, raw_password):
        self.password_hash = generate_password_hash(raw_password)

    def check_password(self, raw_password):
        return check_password_hash(self.password_hash, raw_password)

    @property
    def avatar_url(self):
        filename = self.image_file or "default.jpg"
        return url_for("static", filename=f"uploads/avatars/{filename}")

    # Role helper properties for routes and Jinja2 templates
    @property
    def is_user(self):
        return self.role == UserRole.USER

    @property
    def is_student(self):
        return self.role == UserRole.STUDENT

    @property
    def is_teacher(self):
        return self.role == UserRole.TEACHER

    @property
    def is_admin(self):
        return self.role == UserRole.ADMIN

    @property
    def is_account_active(self):
        return self.account_status == AccountStatus.ACTIVE

    @property
    def is_account_suspended(self):
        return self.account_status == AccountStatus.SUSPENDED

    @property
    def is_account_pending(self):
        return self.account_status == AccountStatus.PENDING

    # Token generation (works for both email verification & password reset)
    def get_token(self, salt):
        serializer = Serializer(current_app.config["SECRET_KEY"])
        return serializer.dumps({"user_id": self.id}, salt=salt)

    @staticmethod
    def verify_token(token, salt, expires_sec=1800):
        serializer = Serializer(current_app.config["SECRET_KEY"])
        try:
            data = serializer.loads(token, salt=salt, max_age=expires_sec)
            user_id = data["user_id"]
        except (BadData, KeyError, TypeError):
            return None
        return db.session.get(User, user_id)
