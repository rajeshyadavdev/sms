from flask_login import current_user
from flask_wtf import FlaskForm
from flask_wtf.file import FileAllowed, FileField
from wtforms import (
    BooleanField,
    EmailField,
    PasswordField,
    StringField,
    SubmitField,
    ValidationError,
)
from wtforms.validators import DataRequired, Email, EqualTo, Length

from app.auth.models import User


class RegisterForm(FlaskForm):
    username = StringField(
        "Username", validators=[DataRequired(message="Username is required.")]
    )
    email = EmailField(
        "Email Address",
        validators=[DataRequired(message="Email is required."), Email()],
    )
    password = PasswordField(
        "Password", validators=[DataRequired(message="Password is required.")]
    )
    confirm_password = PasswordField(
        "Confirm Paasword",
        validators=[DataRequired(EqualTo("password", message="Passwords must match."))],
    )
    submit = SubmitField("Register")

    # Custom validator to check if username is already taken
    def validate_username(self, username):
        user = User.query.filter_by(username=username.data).first()
        if user:
            raise ValidationError(
                "That username is already taken. Please choose another."
            )
        else:
            pass

    # Custom validator to check if email is already registered
    def validate_email(self, email):
        user = User.query.filter_by(email=email.data).first()
        if user:
            raise ValidationError("That email is already registered.")
        else:
            pass


class LoginForm(FlaskForm):
    username = StringField(
        "Username", validators=[DataRequired(message="Username is required.")]
    )
    password = PasswordField(
        "Password", validators=[DataRequired(message="Password is required.")]
    )
    remember_me = BooleanField("Remember Me")
    submit = SubmitField("Sign In")


class EmailActionForm(FlaskForm):
    email = StringField(
        "Email Address",
        validators=[
            DataRequired(message="Please enter your email address."),
            Email(message="Please enter a valid email address."),
        ],
    )
    submit = SubmitField("Send Link")


class ResetPasswordForm(FlaskForm):
    password = PasswordField(
        "New Password",
        validators=[
            DataRequired(message="Please enter a new password."),
            Length(min=8, message="Password must be at least 8 characters long."),
        ],
    )
    confirm_password = PasswordField(
        "Confirm New Password",
        validators=[
            DataRequired(message="Please confirm your new password."),
            EqualTo("password", message="Passwords must match."),
        ],
    )
    submit = SubmitField("Reset Password")


class ChangePasswordForm(FlaskForm):
    current_password = PasswordField(
        "Current Password",
        validators=[DataRequired(message="Please enter your current password.")],
    )
    new_password = PasswordField(
        "New Password",
        validators=[
            DataRequired(message="Please enter a new password."),
            Length(min=8, message="Password must be at least 8 characters long."),
        ],
    )
    confirm_password = PasswordField(
        "Confirm New Password",
        validators=[
            DataRequired(message="Please confirm your new password."),
            EqualTo("new_password", message="Passwords must match."),
        ],
    )
    submit = SubmitField("Update Password")


class UpdateProfileForm(FlaskForm):
    username = StringField(
        "Username", validators=[DataRequired(), Length(min=2, max=20)]
    )
    avatar = FileField(
        "Profile Picture",
        validators=[
            FileAllowed(["jpg", "jpeg", "png", "webp"], "Images only (JPG, PNG, WEBP)!")
        ],
    )
    submit = SubmitField("Save Profile")

    def validate_username(self, field):
        val = field.data.strip()
        if val != current_user.username and User.query.filter_by(username=val).first():
            raise ValidationError("That username is already taken.")
