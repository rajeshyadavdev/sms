import cloudinary
from flask import Flask
from flask_login import current_user

from app.core.errors import register_error_handlers
from app.extensions import csrf, db, login_manager, mail, migrate
from config import config


def create_app(config_name="development"):
    app = Flask(__name__)
    app.config.from_object(config[config_name])
    config[config_name].init_app(app)

    # Initialize Extensions
    db.init_app(app)
    migrate.init_app(app, db)
    login_manager.init_app(app)
    mail.init_app(app)
    csrf.init_app(app)
    register_error_handlers(app)

    # Initialize Cloudinary if configured
    if app.config.get("CLOUD_NAME"):
        cloudinary.config(
            cloud_name=app.config["CLOUD_NAME"],
            api_key=app.config["CLOUD_API_KEY"],
            api_secret=app.config["CLOUD_API_SECRET"],
            secure=app.config["CLOUD_SECURE"],
        )

    # Import models so SQLAlchemy & Flask-Migrate register all tables
    from app.admin.models import AuditLog, Department, FeeStructure  # noqa: F401
    from app.auth import User
    from app.course import Course, Enrollment  # noqa: F401
    from app.main.models import Notice, Notification  # noqa: F401
    from app.student import Student  # noqa: F401
    from app.student.models import (  # noqa: F401
        Assignment,
        AttendanceRecord,
        GradeRecord,
        LeaveRequest,
        StudentFee,
        TimetableSlot,
    )
    from app.teacher.models import Teacher  # noqa: F401

    @app.context_processor
    def inject_unread_notifications():
        if current_user.is_authenticated:
            count = Notification.query.filter_by(
                user_id=current_user.id, is_read=False
            ).count()
            return {"unread_notifications_count": count}
        return {"unread_notifications_count": 0}

    @login_manager.user_loader
    def load_user(user_id):
        try:
            return db.session.get(User, int(user_id))
        except (TypeError, ValueError):
            return None

    # Register Blueprints
    from app.admin.routes import admin_bp
    from app.auth.routes import auth_bp
    from app.main.routes import main_bp
    from app.student.routes import student_bp
    from app.teacher.routes import teacher_bp

    app.register_blueprint(auth_bp)
    app.register_blueprint(main_bp)
    app.register_blueprint(student_bp)
    app.register_blueprint(teacher_bp)
    app.register_blueprint(admin_bp)

    return app
