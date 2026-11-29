import secrets
import smtplib
import threading

import cloudinary.uploader
from cloudinary.exceptions import Error as CloudinaryError
from flask import current_app, url_for
from flask_mail import Message

from app.extensions import mail


def _send_in_background(app, msg):
    # Email alag thread me jayega, isliye request nahi rukegi
    with app.app_context():
        try:
            mail.send(msg)
            current_app.logger.info(f"Email sent to {msg.recipients}")
        except (smtplib.SMTPException, OSError) as e:
            # Email fail bhi hua to app nahi giregi
            current_app.logger.error(f"Email failed: {e}")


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
    # Purana avatar Cloudinary se delete karein
    if old_avatar and "res.cloudinary.com" in old_avatar:
        try:
            # URL se public_id nikalna (e.g., 'sms_avatars/a1b2c3d4...')
            public_id = "sms_avatars/" + old_avatar.rsplit("/", 1)[-1].split(".")[0]
            cloudinary.uploader.destroy(public_id)
        except CloudinaryError as e:
            # Agar delete fail bhi ho toh naya upload rukna nahi chahiye
            current_app.logger.error(f"Cloudinary upload failed: {e}")

    random_hex = secrets.token_hex(8)

    # Cloudinary par upload aur auto-resize (256x256)
    upload_result = cloudinary.uploader.upload(
        form_picture,
        folder="sms_avatars",
        public_id=random_hex,
        overwrite=True,
        resource_type="image",
        transformation=[
            {
                "width": 300,
                "height": 300,
                "crop": "fill",
                "gravity": "face:center",
                "quality": "auto",
                "fetch_format": "auto",
            }
        ],
    )

    return upload_result.get("secure_url")
