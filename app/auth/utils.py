import os
import secrets
import threading

from flask import current_app, url_for
from flask_mail import Message
from PIL import Image

from app.extensions import mail


def _send_in_background(app, msg):
    # Email alag thread me jayega, isliye request nahi rukegi
    with app.app_context():
        try:
            mail.send(msg)
            print(f"Email sent to {msg.recipients}")
        except Exception as e:
            # Email fail bhi hua to app nahi giregi
            print(f"Email failed: {e}")


def _send_token_email(user, subject, salt, endpoint, body_intro, expires_text):
    token = user.get_token(salt=salt)
    link = url_for(endpoint, token=token, _external=True)

    msg = Message(
        subject=subject,
        sender=current_app.config["MAIL_DEFAULT_SENDER"],
        recipients=[user.email],
    )
    msg.body = (
        f"Hi {user.username},\n\n"
        f"{body_intro}\n"
        f"{link}\n\n"
        f"This link will expire in {expires_text}.\n"
        f"If you did not make this request, please ignore this email."
    )
    # Yahi asli jugaad hai - mail.send() seedha nahi, thread me chalega
    thread = threading.Thread(
        target=_send_in_background, args=(current_app._get_current_object(), msg)
    )
    thread.daemon = True
    thread.start()


def send_account_verification_email(user):
    _send_token_email(
        user=user,
        subject="Verify Your Account",
        salt="account-verify",
        endpoint="auth.activate_account",
        body_intro="Click the link below to activate your account:",
        expires_text="1 hour",
    )


def send_password_reset_email(user):
    _send_token_email(
        user=user,
        subject="Password Reset Request",
        salt="password-reset",
        endpoint="auth.reset_password",
        body_intro="To reset your password, visit the following link:",
        expires_text="30 minutes",
    )


def save_avatar(form_picture, old_avatar=None):
    random_hex = secrets.token_hex(8)
    _, f_ext = os.path.splitext(form_picture.filename)
    ext = f_ext.lower()
    picture_fn = random_hex + ext

    upload_dir = os.path.join(current_app.root_path, "static", "uploads", "avatars")
    os.makedirs(upload_dir, exist_ok=True)
    picture_path = os.path.join(upload_dir, picture_fn)

    img = Image.open(form_picture)
    if ext in (".jpg", ".jpeg") and img.mode in ("RGBA", "P"):
        img = img.convert("RGB")
    img.thumbnail((256, 256))
    img.save(picture_path)

    # Remove previous custom avatar so disk stays clean
    if old_avatar and old_avatar != "default.jpg":
        old_path = os.path.join(upload_dir, old_avatar)
        if os.path.exists(old_path):
            os.remove(old_path)

    return picture_fn
