from urllib.parse import urlsplit

from flask import (
    Blueprint,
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

from app.auth.forms import (
    ChangePasswordForm,
    EmailActionForm,
    LoginForm,
    RegisterForm,
    ResetPasswordForm,
    UpdateProfileForm,
)
from app.auth.services import AuthError, AuthService

auth_bp = Blueprint("auth", __name__,url_prefix="/auth")


@auth_bp.route("/register", methods=["GET", "POST"])
def register():
    if current_user.is_authenticated:
        return redirect(url_for("main.home"))

    form = RegisterForm()
    if form.validate_on_submit():
        try:
            user, email_sent = AuthService.register_user(
                username=form.username.data,
                email=form.email.data,
                password=form.password.data,
            )
            if user.is_admin:
                flash("Registration successful! Please login.", "info")
            else:
                if email_sent:
                    flash(
                        "Registration successful! Please check your email to activate your account.",
                        "info",
                    )
                else:
                    flash(
                        "Account created, but we could not send the verification email right now. Please try resending it below.",
                        "warning",
                    )
            return redirect(url_for("auth.login"))
        except AuthError as exc:
            flash(str(exc), "danger")

    return render_template("auth/register.html", form=form)


@auth_bp.route("/activate-account/<token>", methods=["GET"])
def activate_account(token):
    if current_user.is_authenticated:
        return redirect(url_for("main.home"))

    try:
        newly_activated = AuthService.activate_account(token)
        if newly_activated:
            flash("Your account has been activated! You can now log in.", "success")
        else:
            flash("Your account is already activated. Please log in.", "info")
    except AuthError as exc:
        flash(str(exc), "danger")

    return redirect(url_for("auth.login"))


@auth_bp.route("/login", methods=["GET", "POST"])
def login():
    if current_user.is_authenticated:
        return redirect(url_for("main.home"))

    form = LoginForm()
    if form.validate_on_submit():
        try:
            login_input = form.username.data.strip().lower()
            password = form.password.data
            remember = form.remember_me.data
            user = AuthService.authenticate(login_input, password)
            login_user(user, remember)
            flash("Welcome back!", "success")

            next_page = request.args.get("next")
            if not next_page or urlsplit(next_page).netloc != "":
                next_page = url_for("main.home")
            return redirect(next_page)
        except AuthError as exc:
            flash(str(exc), exc.category)
            return redirect(url_for("auth.login"))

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
        try:
            AuthService.update_profile(
                user=current_user,
                new_username=form.username.data,
                avatar_file=form.avatar.data,
            )
            flash("Profile picture and account details updated!", "success")
            return redirect(url_for("auth.get_current_user"))
        except AuthError as exc:
            flash(str(exc), exc.category)
    elif request.method == "GET":
        form.username.data = current_user.username

    return render_template(
        "auth/me.html",
        form=form,
        title="Account & Profile Picture",
        badge="My Account",
        endpoint="/me",
    )


@auth_bp.route("/resend-verification", methods=["GET", "POST"])
def resend_verification():
    if current_user.is_authenticated:
        return redirect(url_for("main.home"))

    form = EmailActionForm()
    if form.validate_on_submit():
        try:
            result = AuthService.resend_verification(form.email.data)
            if result == "ALREADY_ACTIVE":
                flash(
                    "Your account verification is already done, Please login!", "info"
                )
                return redirect(url_for("auth.login"))
            if result == "NOT_FOUND":
                flash("You must register with valid email and username!", "info")
                return redirect(url_for("auth.register"))

            flash("A new activation link has been sent to your email.", "success")
            return redirect(url_for("auth.login"))
        except AuthError as exc:
            flash(str(exc), "danger")
            return redirect(url_for("auth.resend_verification"))

    return render_template(
        "auth/email_request.html",
        form=form,
        title="Resend Verification Email",
        heading="Resend Activation Link",
        description="Enter the email address you registered with and we will send you a new account activation link.",
        submit_text="Send Activation Link",
        form_action=url_for("auth.resend_verification"),
    )


@auth_bp.route("/forgot-password", methods=["GET", "POST"])
def forgot_password():
    if current_user.is_authenticated:
        return redirect(url_for("main.home"))

    form = EmailActionForm()
    if form.validate_on_submit():
        AuthService.request_password_reset(form.email.data)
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

    try:
        AuthService.verify_reset_token(token)
    except AuthError as exc:
        flash(str(exc), exc.category)
        return redirect(url_for("auth.forgot_password"))

    form = ResetPasswordForm()
    if form.validate_on_submit():
        try:
            AuthService.reset_password(token, form.password.data)
            flash("Your password has been updated! You can now log in.", "success")
            return redirect(url_for("auth.login"))
        except AuthError as exc:
            flash(str(exc), exc.category)
            return redirect(url_for("auth.forgot_password"))

    return render_template("auth/reset_password.html", form=form, token=token)


@auth_bp.route("/change-password", methods=["GET", "POST"])
@login_required
def change_password():
    form = ChangePasswordForm()
    if form.validate_on_submit():
        try:
            AuthService.change_password(
                user=current_user,
                current_password=form.current_password.data,
                new_password=form.new_password.data,
            )
            flash("Your password has been updated successfully!", "success")
            return redirect(url_for("main.home"))
        except AuthError as exc:
            flash(str(exc), exc.category)

    return render_template("auth/change_password.html", form=form)
