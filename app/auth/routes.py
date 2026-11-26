from urllib.parse import urlsplit

from flask import (
    Blueprint,
    current_app,
    flash,
    jsonify,
    redirect,
    render_template,
    request,
    url_for,
)
from flask_login import (
    current_user,
    login_required,
    login_user,
    logout_user,
)
from sqlalchemy.exc import IntegrityError

from app.auth.forms import (
    ChangePasswordForm,
    EmailActionForm,
    LoginForm,
    RegisterForm,
    ResetPasswordForm,
    UpdateProfileForm,
)
from app.auth.models import AccountStatus, User, UserRole
from app.core.utils import (
    save_avatar,
    send_account_verification_email,
    send_password_reset_email,
)
from app.extensions import db

auth_bp = Blueprint("auth", __name__)


@auth_bp.route("/register", methods=["GET", "POST"])
def register():
    if current_user.is_authenticated:
        return redirect(url_for("main.home"))

    form = RegisterForm()
    if form.validate_on_submit():
        username = form.username.data
        email = form.email.data
        password = form.password.data
        # Check if submitted email matches ADMIN_EMAIL from config
        admin_email = (current_app.config.get("ADMIN_EMAIL") or "").strip().lower()
        role = UserRole.ADMIN if admin_email and email == admin_email else UserRole.USER
        user = User(
            username=username,
            email=email,
            role=role,
            account_status=AccountStatus.PENDING,
        )
        user.set_password(password)
        try:
            db.session.add(user)
            db.session.commit()
        except IntegrityError:
            db.session.rollback()
            flash("Username or email already exists.", "danger")
            return render_template("auth/register.html", form=form)

        # User is now saved; send email inside its own try/except
        try:
            send_account_verification_email(user)
            flash(
                "Registration successful! Please check your email to activate your account.",
                "info",
            )
        except Exception as e:
            current_app.logger.error(f"Verification email failed for {user.email}: {e}")
            flash(
                "Account created, but we could not send the verification email right now. Please try resending it below.",
                "warning",
            )

        return redirect(url_for("auth.login"))
    return render_template("auth/register.html", form=form)


@auth_bp.route("/login", methods=["GET", "POST"])
def login():
    if current_user.is_authenticated:
        return redirect(url_for("main.home"))

    form = LoginForm()
    if form.validate_on_submit():
        username = form.username.data
        password = form.password.data

        # Fixed query: filter by the username column
        user = User.query.filter_by(username=username).first()

        if user and user.check_password(password):
            if user.account_status == AccountStatus.PENDING:
                flash(
                    "Please activate your account using the link sent to your email.",
                    "warning",
                )
                return redirect(url_for("auth.login"))

            login_user(user, remember=form.remember_me.data)
            flash("Welcome back!", "success")

            # Safely redirect to the 'next' page if one exists, otherwise home
            next_page = request.args.get("next")
            if not next_page or urlsplit(next_page).netloc != "":
                next_page = url_for("main.home")
            return redirect(next_page)
        else:
            flash("Invalid username or password.", "danger")

    return render_template("auth/login.html", form=form)


@auth_bp.route("/logout", methods=["POST"])
@login_required
def logout():
    logout_user()
    if request.accept_mimetypes.best == "application/json":
        return jsonify({"message": "Logged out successfully"})
    flash("You have been logged out.", "info")
    return redirect(url_for("auth.login"))


@auth_bp.route("/me", methods=["GET", "POST"])
@login_required
def get_current_user():
    if request.accept_mimetypes.best == "application/json":
        return jsonify(
            {
                "id": current_user.id,
                "username": current_user.username,
                "email": current_user.email,
                "role": current_user.role.value,
                "avatar_url": current_user.image_file,
            }
        )

    form = UpdateProfileForm()
    if form.validate_on_submit():
        if form.avatar.data and form.avatar.data.filename:
            current_user.image_file = save_avatar(
                form.avatar.data, old_avatar=current_user.image_file
            )

        current_user.username = form.username.data.strip()
        db.session.commit()
        flash("Profile picture and account details updated!", "success")
        return redirect(url_for("auth.get_current_user"))

    elif request.method == "GET":
        form.username.data = current_user.username

    return render_template(
        "auth/me.html",
        form=form,
        title="Account & Profile Picture",
        badge="My Account",
        endpoint="/me",
    )


@auth_bp.route("/activate-account/<token>", methods=["GET"])
def activate_account(token):
    if current_user.is_authenticated:
        return redirect(url_for("main.home"))
    # Uses the verify_token method you added to User
    user = User.verify_token(token, salt="account-verify", expires_sec=3600)
    if not user:
        flash("The activation link is invalid or has expired.", "danger")
        return redirect(url_for("auth.login"))

    if user.account_status == AccountStatus.ACTIVE:
        flash("Your account is already activated. Please log in.", "info")
    else:
        user.account_status = AccountStatus.ACTIVE
        db.session.commit()
        flash("Your account has been activated! You can now log in.", "success")

    return redirect(url_for("auth.login"))


@auth_bp.route("/resend-verification", methods=["GET", "POST"])
def resend_verification():
    if current_user.is_authenticated:
        return redirect(url_for("main.home"))

    # Simple form with just an EmailField + SubmitField
    form = EmailActionForm()
    if form.validate_on_submit():
        email = form.email.data.strip().lower()
        user = User.query.filter_by(email=email).first()

        # Only send if user exists and is still PENDING
        if user and user.account_status == AccountStatus.PENDING:
            try:
                send_account_verification_email(user)
            except Exception as e:
                current_app.logger.error(f"Resend email failed for {email}: {e}")
                flash(
                    "Could not send email right now. Please check mail settings or try again later.",
                    "danger",
                )
                return redirect(url_for("auth.resend_verification"))
        elif user and user.account_status == AccountStatus.ACTIVE:
            flash("Your account verification is already done, Please login!", "info")
            return redirect(url_for("auth.login"))
        else:
            # Generic message prevents attackers from guessing registered emails
            flash(
                "You must register with valid email and username!",
                "info",
            )
            return redirect(url_for("auth.register"))

    return render_template(
        "auth/email_request.html",
        form=form,
        title="Resend Verification Email",
        heading="Resend Activation Link",
        description="Enter the email address you registered with and we will send you a new account activation link.",
        submit_text="Send Activation Link",
        form_action=url_for("auth.resend_verification"),
    )


@auth_bp.route("/refresh", methods=["POST"])
def refresh_token():
    return jsonify({"message": "Session refreshed"})


@auth_bp.route("/forgot-password", methods=["GET", "POST"])
def forgot_password():
    if current_user.is_authenticated:
        return redirect(url_for("main.home"))

    form = EmailActionForm()
    if form.validate_on_submit():
        email = form.email.data.strip().lower()
        user = User.query.filter_by(email=email).first()
        if user:
            try:
                send_password_reset_email(user)
            except Exception as e:
                current_app.logger.error(
                    f"Password reset email failed for {email}: {e}"
                )
        flash(
            "If an account exists with that email, a password reset link has been sent.",
            "info",
        )
        return redirect(url_for("auth.login"))

    return render_template(
        "auth/email_request.html",
        form=form,
        title="Forgot Password",
        heading="Reset Your Password",
        description="Enter your registered email address and we will send you a link to reset your password.",
        submit_text="Send Reset Link",
        form_action=url_for("auth.forgot_password"),
    )


@auth_bp.route("/reset-password/<token>", methods=["GET", "POST"])
def reset_password(token):
    if current_user.is_authenticated:
        return redirect(url_for("main.home"))

    # Verify token (30-minute expiration)
    user = User.verify_token(token, salt="password-reset", expires_sec=1800)
    if not user:
        flash("That password reset link is invalid or has expired.", "danger")
        return redirect(url_for("auth.forgot_password"))

    form = ResetPasswordForm()
    if form.validate_on_submit():
        user.set_password(form.password.data)

        # If a PENDING user resets their password via their own email inbox,
        # they have proven email ownership—so activate them automatically!
        if user.account_status == AccountStatus.PENDING:
            user.account_status = AccountStatus.ACTIVE

        db.session.commit()
        flash("Your password has been updated! You can now log in.", "success")
        return redirect(url_for("auth.login"))

    return render_template("auth/reset_password.html", form=form, token=token)


@auth_bp.route("/change-password", methods=["GET", "POST"])
@login_required
def change_password():
    form = ChangePasswordForm()
    if form.validate_on_submit():
        if not current_user.check_password(form.current_password.data):
            flash("Current password is incorrect.", "danger")
            return render_template("auth/change_password.html", form=form)

        if form.current_password.data == form.new_password.data:
            flash(
                "New password must be different from your current password.", "warning"
            )
            return render_template("auth/change_password.html", form=form)

        current_user.set_password(form.new_password.data)
        db.session.commit()
        flash("Your password has been updated successfully!", "success")
        return redirect(url_for("main.home"))

    return render_template("auth/change_password.html", form=form)


@auth_bp.route("/verify-email", methods=["POST"])
def verify_email():
    return jsonify({"message": "Email verified"})
