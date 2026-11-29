import enum
from datetime import UTC, datetime

from flask import current_app, url_for
from flask_login import UserMixin
from itsdangerous import URLSafeTimedSerializer as Serializer
from itsdangerous.exc import BadData
from werkzeug.security import check_password_hash, generate_password_hash


from app.extensions import db


class Role(enum.Enum):
    USER = "user"
    STUDENT = "student"
    TEACHER = "teacher"
    ADMIN = "admin"


class Status(enum.Enum):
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
        db.Enum(Role), nullable=False, default=Role.USER, server_default="USER"
    )

    status = db.Column(
        db.Enum(Status),
        nullable=False,
        default=Status.ACTIVE,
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

    from flask import url_for

    @property
    def avatar_url(self):
        # Agar Cloudinary ka full URL save hai toh seedha wahi return karein
        if self.image_file and self.image_file.startswith(("http://", "https://")):
            return self.image_file

        # Warna purana local default.jpg path return karein
        return url_for(
            "static", filename=f"uploads/avatars/{self.image_file or 'default.jpg'}"
        )

    # Role helper properties for routes and Jinja2 templates
    @property
    def is_user(self):
        return self.role == Role.USER

    @property
    def is_student(self):
        return self.role == Role.STUDENT

    @property
    def is_teacher(self):
        return self.role == Role.TEACHER

    @property
    def is_admin(self):
        return self.role == Role.ADMIN

    @property
    def is_account_active(self):
        return self.status == Status.ACTIVE

    @property
    def is_account_suspended(self):
        return self.status == Status.SUSPENDED

    @property
    def is_account_pending(self):
        return self.status == Status.PENDING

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
