import re
from unittest.mock import patch

from sqlalchemy import select

from app.auth.models import Role, Status, User
from app.auth.services import AuthService
from app.extensions import db


# ---------------------------------------------------------------------------
# 1. REGISTRATION TESTS (/auth/register)
# ---------------------------------------------------------------------------
@patch("app.extensions.mail.send")
def test_register_success_sends_email(mock_mail, client, app):
    res = client.post(
        "/auth/register",
        data={
            "username": "newstudent",
            "email": "newstudent@example.com",
            "password": "Password123",
            "confirm_password": "Password123",
        },
        follow_redirects=True,
    )
    assert res.status_code == 200
    assert (
        b"Registration successful! Please check your email to activate your account."
        in res.data
    )

    mock_mail.assert_called_once()
    msg = mock_mail.call_args[0][0]
    assert msg.recipients == ["newstudent@example.com"]

    with app.app_context():
        user = db.session.scalar(
            select(User).where(User.email == "newstudent@example.com")
        )
        assert user is not None
        assert user.password_hash != "Password123"





@patch.object(AuthService, "register_user")
def test_register_email_failure_still_creates_user(mock_register, client):
    fake_user = User(
        username="mailfailstudent",
        email="mailfail@example.com",
        role=Role.STUDENT,
    )
    mock_register.return_value = (fake_user, False)

    res = client.post(
        "/auth/register",
        data={
            "username": "mailfailstudent",
            "email": "mailfail@example.com",
            "password": "Password123",
            "confirm_password": "Password123",
        },
        follow_redirects=True,
    )
    mock_register.assert_called_once()
    assert res.status_code == 200
    assert (
        b"Account created, but we could not send the verification email right now."
        in res.data
    )


@patch("app.extensions.mail.send")
def test_register_duplicate_email_fails(mock_mail, client):
    res = client.post(
        "/auth/register",
        data={
            "username": "another_student",
            "email": "student@test.com",  # Already exists in conftest.py
            "password": "Password123",
            "confirm_password": "Password123",
        },
        follow_redirects=True,
    )
    assert res.status_code == 200
    mock_mail.assert_not_called()


def test_register_redirects_if_already_logged_in(client, auth):
    auth.login("student_test", "student123")
    res = client.get("/auth/register", follow_redirects=False)
    assert res.status_code == 302


# ---------------------------------------------------------------------------
# 2. ACCOUNT ACTIVATION TESTS (/auth/activate-account/<token>)
# ---------------------------------------------------------------------------
@patch("app.extensions.mail.send")
def test_activate_account_valid_and_already_active(mock_mail, client, app):
    client.post(
        "/auth/register",
        data={
            "username": "verifyme",
            "email": "verifyme@example.com",
            "password": "Password123",
            "confirm_password": "Password123",
        },
    )
    msg = mock_mail.call_args[0][0]
    match = re.search(r"(/auth/activate-account/[^\s\"'<]+)", msg.body)
    assert match is not None
    activation_url = match.group(1)

    # First click activates account
    res1 = client.get(activation_url, follow_redirects=True)
    assert res1.status_code == 200
    assert b"Your account has been activated! You can now log in." in res1.data

    with app.app_context():
        user = db.session.scalar(
            select(User).where(User.email == "verifyme@example.com")
        )
        assert user.status == Status.ACTIVE

    # Second click shows already activated message
    res2 = client.get(activation_url, follow_redirects=True)
    assert res2.status_code == 200
    assert b"Your account is already activated. Please log in." in res2.data


def test_activate_account_invalid_token(client):
    res = client.get("/auth/activate-account/invalid-fake-token", follow_redirects=True)
    assert res.status_code == 200
    assert b"Your account has been activated!" not in res.data


# ---------------------------------------------------------------------------
# 3. RESEND VERIFICATION TESTS (/auth/resend-verification)
# ---------------------------------------------------------------------------
@patch("app.extensions.mail.send")
def test_resend_verification_flows(mock_mail, client):
    # Case 1: Already active user from conftest.py
    res_active = client.post(
        "/auth/resend-verification",
        data={"email": "student@test.com"},
        follow_redirects=True,
    )
    assert (
        b"Your account verification is already done, Please login!" in res_active.data
    )
    mock_mail.assert_not_called()

    # Case 2: Non-existent email
    res_not_found = client.post(
        "/auth/resend-verification",
        data={"email": "nobody@example.com"},
        follow_redirects=True,
    )
    assert b"You must register with valid email and username!" in res_not_found.data
    mock_mail.assert_not_called()

    # Case 3: Inactive registered user
    client.post(
        "/auth/register",
        data={
            "username": "unverified",
            "email": "unverified@example.com",
            "password": "Password123",
            "confirm_password": "Password123",
        },
    )
    mock_mail.reset_mock()

    res_sent = client.post(
        "/auth/resend-verification",
        data={"email": "unverified@example.com"},
        follow_redirects=True,
    )
    assert b"A new activation link has been sent to your email." in res_sent.data
    mock_mail.assert_called_once()


# ---------------------------------------------------------------------------
# 4. LOGIN & LOGOUT TESTS (/auth/login, /auth/logout)
# ---------------------------------------------------------------------------
def test_login_with_username_and_email(auth):
    # Wrong password
    bad_res = auth.login("student_test", "WrongPassword")
    assert bad_res.status_code == 200
    assert b"Welcome back!" not in bad_res.data

    # Valid login with username (case-insensitive & whitespace-trimmed)
    user_res = auth.login("  STUDENT_TEST  ", "student123")
    assert user_res.status_code == 200
    assert b"Welcome back!" in user_res.data
    auth.logout()

    # Valid login with email
    email_res = auth.login("student@test.com", "student123")
    assert email_res.status_code == 200
    assert b"Welcome back!" in email_res.data


def test_login_prevents_open_redirect(client):
    res = client.post(
        "/auth/login?next=https://evil-site.com",
        data={"username": "student_test", "password": "student123"},
        follow_redirects=False,
    )
    assert res.status_code == 302
    assert "evil-site.com" not in res.headers["Location"]


def test_logout_html_and_json(client, auth):
    # HTML Logout
    auth.login("student_test", "student123")
    res_html = auth.logout()
    assert res_html.status_code == 200
    assert b"You have been logged out." in res_html.data

    # JSON Logout
    auth.login("student_test", "student123")
    res_json = client.post("/auth/logout", headers={"Accept": "application/json"})
    assert res_json.status_code == 200
    assert res_json.get_json() == {"message": "Logged out successfully"}


# ---------------------------------------------------------------------------
# 5. PROFILE / CURRENT USER TESTS (/auth/me)
# ---------------------------------------------------------------------------
def test_me_requires_login(client):
    res = client.get("/auth/me", follow_redirects=False)
    assert res.status_code == 302
    assert "/auth/login" in res.headers["Location"]


def test_me_json_and_profile_update(client, auth):
    auth.login("student_test", "student123")

    # JSON response
    json_res = client.get("/auth/me", headers={"Accept": "application/json"})
    assert json_res.status_code == 200
    data = json_res.get_json()
    assert data["username"] == "student_test"
    assert data["email"] == "student@test.com"
    assert data["role"] == "student"

    # HTML POST update username
    post_res = client.post(
        "/auth/me",
        data={"username": "updated_student"},
        follow_redirects=True,
    )
    assert post_res.status_code == 200
    assert b"Profile picture and account details updated!" in post_res.data


# ---------------------------------------------------------------------------
# 6. FORGOT & RESET PASSWORD TESTS (/auth/forgot-password, /auth/reset-password/<token>)
# ---------------------------------------------------------------------------
@patch("app.extensions.mail.send")
def test_forgot_and_reset_password_flow(mock_mail, client, auth):
    # 1. Request password reset
    res_forgot = client.post(
        "/auth/forgot-password",
        data={"email": "student@test.com"},
        follow_redirects=True,
    )
    assert res_forgot.status_code == 200
    assert (
        b"If an account exists with that email, a password reset link has been sent."
        in res_forgot.data
    )
    mock_mail.assert_called_once()

    # 2. Extract reset link from email
    msg = mock_mail.call_args[0][0]
    match = re.search(r"(/auth/reset-password/[^\s\"'<]+)", msg.body)
    assert match is not None
    reset_url = match.group(1)

    # 3. Submit new password
    res_reset = client.post(
        reset_url,
        data={
            "password": "NewPassword456",
            "confirm_password": "NewPassword456",
        },
        follow_redirects=True,
    )
    assert res_reset.status_code == 200
    assert b"Your password has been updated! You can now log in." in res_reset.data

    # 4. Log in with the new password
    login_res = auth.login("student_test", "NewPassword456")
    assert b"Welcome back!" in login_res.data


def test_reset_password_invalid_token(client):
    res = client.get("/auth/reset-password/invalid-token", follow_redirects=True)
    assert res.status_code == 200
    assert b"Reset Your Password" in res.data


# ---------------------------------------------------------------------------
# 7. CHANGE PASSWORD TESTS (/auth/change-password)
# ---------------------------------------------------------------------------


def test_change_password_flow(client, auth):
    auth.login("student_test", "student123")
    res = client.post(
        "/auth/change-password",
        data={
            "current_password": "student123",
            "new_password": "BrandNewPassword789",
            "confirm_password": "BrandNewPassword789",  # Adjust if form uses confirm_new_password
        },
        follow_redirects=True,
    )
    assert res.status_code == 200
    assert b"Your password has been updated successfully!" in res.data
