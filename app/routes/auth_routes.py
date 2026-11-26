from flask import (
    Blueprint,
    flash,
    jsonify,
    redirect,
    render_template,
    request,
    session,
    url_for,
)

from app.extensions import db
from app.models import User

auth_bp = Blueprint("auth", __name__)


@auth_bp.route("/register", methods=["GET", "POST"])
def register():
    if request.method == "POST":
        full_name = request.form.get("full_name")
        username = request.form.get("username")
        email = request.form.get("email")
        password = request.form.get("password")
        user = User.query.filter_by(email=email).first()
        print(user)
        if user.email == email:
            flash("This email is already registered!")
        if user.username == username:
            flash("This username is already taken!")

        new_user = User(name=full_name, username=username, email=email)
        new_user.set_password(password)
        db.session.add(new_user)
        db.session.commit()
        flash("Registeration successfull, please login!")
        return redirect(url_for("auth.login"))
    return render_template(
        "register.html",
        title="Account Register",
        badge="Auth",
        endpoint="GET / POST /auth/register",
    )


@auth_bp.route("/login", methods=["GET", "POST"])
def login():
    if request.method == "POST":
        email = request.form.get("email")
        password = request.form.get("password")
        user = User.query.filter_by(email=email).first()

        if user and user.check_password(password):
            session["user_id"] = user.id
            session["role"] = user.role
            flash(f"Welcome back, {user.name} ({user.role.upper()})!")
            return redirect(url_for("auth.get_current_user"))

        flash("Invalid email or password.")
        return redirect(url_for("auth.login"))

    return render_template(
        "login.html",
        title="Account Sign In",
        badge="Auth",
        endpoint="GET / POST /auth/login",
    )


@auth_bp.route("/me", methods=["GET"])
def get_current_user():
    user_id = session.get("user_id")
    u = User.query.get(user_id) if user_id else User.query.first()
    return render_template(
        "detail_view.html",
        title="Current User Profile",
        badge="Auth",
        endpoint="GET /auth/me",
        tag=u.role.upper(),
        heading=u.name,
        subheading=u.email,
        fields=[
            {"label": "User ID", "value": u.id},
            {"label": "Account Status", "value": u.status},
        ],
    )


@auth_bp.route("/logout", methods=["GET", "POST"])
def logout():
    session.clear()
    flash("You have been logged out.")
    return redirect(url_for("auth.login"))


@auth_bp.route("/activate-account", methods=["POST"])
def activate_account():
    return jsonify({"message": "Account activated"})


@auth_bp.route("/refresh", methods=["POST"])
def refresh_token():
    return jsonify({"message": "Session refreshed"})


@auth_bp.route("/forgot-password", methods=["POST"])
def forgot_password():
    return jsonify({"message": "Reset link sent"})


@auth_bp.route("/reset-password", methods=["POST"])
def reset_password():
    return jsonify({"message": "Password reset complete"})


@auth_bp.route("/change-password", methods=["PUT", "PATCH"])
def change_password():
    return jsonify({"message": "Password updated"})


@auth_bp.route("/verify-email", methods=["POST"])
def verify_email():
    return jsonify({"message": "Email verified"})


@auth_bp.route("/resend-verification", methods=["POST"])
def resend_verification():
    return jsonify({"message": "Verification resent"})
