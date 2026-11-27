from flask import current_app
from sqlalchemy.exc import IntegrityError

from app.auth.models import Role, Status, User
from app.auth.repositories import UserRepository
from app.auth.utils import (
    save_avatar,
    send_account_verification_email,
    send_password_reset_email,
)
from app.extensions import db


class AuthError(Exception):
    """Domain exception raised for authentication/account rule violations."""

    def __init__(self, message: str, category: str = "danger"):
        super().__init__(message)
        self.category = category


class AuthService:
    @staticmethod
    def register_user(username: str, email: str, password: str) -> tuple[User, bool]:
        """Creates a user and sends verification email. Returns (user, email_sent)."""
        username = username.strip()
        email = email.strip().lower()

        if UserRepository.get_by_username(username):
            raise AuthError("That username is already taken.")
        if UserRepository.get_by_email(email):
            raise AuthError("An account with that email already exists.")

        admin_email = (current_app.config.get("ADMIN_EMAIL") or "").strip().lower()
        role = Role.ADMIN if admin_email and email == admin_email else Role.USER

        user = User(
            username=username,
            email=email,
            role=role,
            account_status=Status.PENDING,
        )
        user.set_password(password)

        try:
            UserRepository.add(user)
            db.session.commit()
        except IntegrityError:
            db.session.rollback()
            raise AuthError("Username or email already exists.")

        email_sent = True
        try:
            send_account_verification_email(user)
        except Exception as exc:
            email_sent = False
            current_app.logger.error(
                f"Verification email failed for {user.email}: {exc}"
            )

        return user, email_sent

    @staticmethod
    def activate_account(token: str) -> bool:
        """Activates account from token. Returns True if newly activated, False if already active."""
        user = User.verify_token(token, salt="account-verify", expires_sec=3600)
        if not user:
            raise AuthError("The activation link is invalid or has expired.")

        if user.status == Status.ACTIVE:
            return False

        user.account_status = Status.ACTIVE
        db.session.commit()
        return True

    @staticmethod
    def resend_verification(email: str) -> str:
        """
        Resends verification email if pending.
        Returns a status code: 'SENT', 'ALREADY_ACTIVE', or 'NOT_FOUND'.
        """
        email = email.strip().lower()
        user = UserRepository.get_by_email(email)

        if not user:
            return "NOT_FOUND"

        if user.account_status == Status.ACTIVE:
            return "ALREADY_ACTIVE"

        try:
            send_account_verification_email(user)
        except Exception as exc:
            current_app.logger.error(f"Resend email failed for {email}: {exc}")
            raise AuthError(
                "Could not send email right now. Please check mail settings or try again later."
            )

        return "SENT"

    @staticmethod
    def authenticate(username: str, password: str) -> User:
        user = UserRepository.get_by_username(username)
        if not user or not user.check_password(password):
            raise AuthError("Invalid username or password.", category="danger")
        if user.status == Status.PENDING:
            raise AuthError(
                "Please activate your account using the link sent to your email.",
                category="warning",
            )
        if user.status == Status.SUSPENDED:
            raise AuthError(
                "Your account has been suspended. Contact administration.",
                category="danger",
            )
        return user

    @staticmethod
    def update_profile(user: User, new_username: str, avatar_file=None) -> User:
        new_username = new_username.strip()
        existing = UserRepository.get_by_username(new_username)
        if existing and existing.id != user.id:
            raise AuthError("That username is already taken.")

        if avatar_file and getattr(avatar_file, "filename", ""):
            user.image_file = save_avatar(avatar_file, old_avatar=user.image_file)

        user.username = new_username
        db.session.commit()
        return user

    @staticmethod
    def change_password(user: User, current_password: str, new_password: str) -> None:
        if not user.check_password(current_password):
            raise AuthError("Current password is incorrect.", category="danger")
        if current_password == new_password:
            raise AuthError(
                "New password must be different from your current password.",
                category="warning",
            )
        user.set_password(new_password)
        db.session.commit()

    @staticmethod
    def request_password_reset(email: str) -> None:
        email = email.strip().lower()
        user = UserRepository.get_by_email(email)
        if not user:
            return
        try:
            send_password_reset_email(user)
        except Exception as exc:
            current_app.logger.error(f"Password reset email failed for {email}: {exc}")

    @staticmethod
    def verify_reset_token(token: str) -> User:
        user = User.verify_token(token, salt="password-reset", expires_sec=1800)
        if not user:
            raise AuthError("That password reset link is invalid or has expired.", category="danger")
        return user

    @staticmethod
    def reset_password(token: str, new_password: str) -> User:
        user = AuthService.verify_reset_token(token)
        user.set_password(new_password)

        if user.account_status == Status.PENDING:
            user.account_status = Status.ACTIVE

        db.session.commit()
        return user
