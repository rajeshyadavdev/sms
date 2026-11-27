from sqlalchemy import func

from app.admin.models import AuditLog, Department, FeeStructure
from app.auth.models import Role, Status, User
from app.core.base_repository import BaseRepository
from app.course.models import Course
from app.extensions import db
from app.student.models import LeaveRequest, LeaveStatus, Student, StudentFee
from app.teacher.models import Teacher


class AuditLogRepository(BaseRepository):
    model = AuditLog

    @classmethod
    def get_recent(cls, limit: int = 8):
        return AuditLog.query.order_by(AuditLog.created_at.desc()).limit(limit).all()

    @classmethod
    def get_paginated(cls, page: int = 1, per_page: int = 20):
        return AuditLog.query.order_by(AuditLog.created_at.desc()).paginate(
            page=page, per_page=per_page, error_out=False
        )


class DepartmentRepository(BaseRepository):
    model = Department

    @classmethod
    def get_all_ordered(cls):
        return Department.query.order_by(Department.code.asc()).all()


class FeeStructureRepository(BaseRepository):
    model = FeeStructure

    @classmethod
    def get_all_ordered(cls):
        return FeeStructure.query.order_by(FeeStructure.grade_level.asc()).all()


class AdminDashboardRepository:
    @staticmethod
    def get_kpi_data() -> dict:
        total_students = Student.query.count()
        total_teachers = Teacher.query.count()
        total_courses = Course.query.count()
        pending_users = User.query.filter_by(
            status=Status.PENDING
        ).count()
        pending_leaves = LeaveRequest.query.filter_by(status=LeaveStatus.PENDING).all()

        total_billed = db.session.query(
            func.coalesce(func.sum(StudentFee.amount_due), 0.0)
        ).scalar()
        total_collected = db.session.query(
            func.coalesce(func.sum(StudentFee.amount_paid), 0.0)
        ).scalar()
        pending_fees = round(total_billed - total_collected, 2)

        return {
            "stats": {
                "students": total_students,
                "teachers": total_teachers,
                "courses": total_courses,
                "pending_users": pending_users,
                "pending_leaves_count": len(pending_leaves),
                "total_collected": total_collected,
                "pending_fees": pending_fees,
            },
            "pending_leaves": pending_leaves,
        }
