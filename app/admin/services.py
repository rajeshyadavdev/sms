from datetime import UTC, datetime

from sqlalchemy.exc import IntegrityError

from app.admin.models import AuditLog, Department, FeeStructure
from app.admin.repositories import (
    AdminDashboardRepository,
    AuditLogRepository,
    DepartmentRepository,
    FeeStructureRepository,
)
from app.auth.models import Role, Status, User
from app.course.models import Course
from app.extensions import db
from app.main.services import NotificationService
from app.student.models import LeaveRequest, LeaveStatus
from app.teacher.models import Teacher


class AdminError(Exception):
    def __init__(self, message: str, category: str = "danger"):
        super().__init__(message)
        self.category = category


class AdminService:
    @staticmethod
    def log_action(
        actor_id: int,
        action: str,
        target: str | None = None,
        details: str | None = None,
    ) -> None:
        AuditLogRepository.add(
            AuditLog(
                actor_id=actor_id,
                action=action,
                target=target,
                details=details,
            )
        )

    # 1. Dashboard & Audit Logs
    @staticmethod
    def get_dashboard_overview() -> dict:
        data = AdminDashboardRepository.get_kpi_data()
        data["recent_logs"] = AuditLogRepository.get_recent(limit=8)
        return data

    @staticmethod
    def get_paginated_audit_logs(page: int = 1, per_page: int = 20):
        return AuditLogRepository.get_paginated(page=page, per_page=per_page)

    # 2. Student Leave Approval / Rejection
    @staticmethod
    def review_leave_request(
        actor_id: int,
        leave_id: int,
        decision: str,
        remarks: str | None,
        review_link: str = "/students/me/leave-requests",
    ) -> LeaveRequest:
        leave = db.session.get(LeaveRequest, leave_id)
        if not leave:
            raise LookupError("Leave request not found.")

        if decision not in ("APPROVED", "REJECTED"):
            raise AdminError("Invalid leave decision.", category="danger")

        leave.status = LeaveStatus[decision]
        leave.reviewed_by_id = actor_id
        leave.admin_remarks = (remarks or "").strip() or None

        AdminService.log_action(
            actor_id=actor_id,
            action=f"LEAVE_{decision}",
            target=f"Student {leave.student.roll_number}",
            details=f"{leave.leave_type.value} ({leave.start_date} to {leave.end_date})",
        )
        NotificationService.notify_user(
            user_id=leave.student.user_id,
            title=f"Leave Request {decision.title()}",
            message=(
                f"Your {leave.leave_type.value.lower()} leave "
                f"({leave.start_date.strftime('%d %b')} – {leave.end_date.strftime('%d %b')}) "
                f"was {decision.lower()}."
            ),
            link=review_link,
        )
        db.session.commit()
        return leave

    # 3. User Management & Role Promotion
    @staticmethod
    def list_users(role_filter: str = ""):
        query = User.query.order_by(User.created_at.desc())
        if role_filter in Role.__members__:
            query = query.filter_by(role=Role[role_filter])
        return query.all()

    @staticmethod
    def update_user_access(
        actor_id: int, user_id: int, new_role: str, new_status: str
    ) -> tuple[User, list[str]]:
        user = db.session.get(User, user_id)
        if not user:
            raise LookupError("User not found.")

        if user.id == actor_id and new_role != Role.ADMIN.name:
            raise AdminError(
                "You cannot remove your own Admin role.", category="warning"
            )

        changes = []
        if new_role in Role.__members__ and user.role.name != new_role:
            user.role = Role[new_role]
            changes.append(f"role -> {new_role}")

            if new_role == Role.TEACHER.name and not user.teacher_profile:
                db.session.add(
                    Teacher(
                        user_id=user.id,
                        employee_id=f"EMP-{datetime.now(UTC).year}-{user.id:03d}",
                        first_name=user.username.capitalize(),
                        last_name="Faculty",
                        department="General",
                    )
                )
                changes.append("created Teacher profile")

        if new_status in Status.__members__ and user.status.name != new_status:
            user.status = Status[new_status]
            changes.append(f"status -> {new_status}")

        if changes:
            AdminService.log_action(
                actor_id=actor_id,
                action="USER_UPDATED",
                target=f"{user.username} ({user.email})",
                details=", ".join(changes),
            )
            db.session.commit()

        return user, changes

    # 4. Departments CRUD
    @staticmethod
    def list_departments():
        return DepartmentRepository.get_all_ordered()

    @staticmethod
    def create_department(
        actor_id: int,
        code: str,
        name: str,
        head_of_dept: str | None,
        description: str | None,
    ) -> Department:
        code = (code or "").strip().upper()
        name = (name or "").strip()
        if not code or not name:
            raise AdminError("Department code and name are required.")

        dept = Department(
            code=code,
            name=name,
            head_of_dept=(head_of_dept or "").strip() or None,
            description=(description or "").strip() or None,
        )
        try:
            DepartmentRepository.add(dept)
            AdminService.log_action(
                actor_id, "DEPARTMENT_CREATED", target=f"{code} - {name}"
            )
            db.session.commit()
            return dept
        except IntegrityError:
            db.session.rollback()
            raise AdminError("Department code or name already exists.")

    @staticmethod
    def delete_department(actor_id: int, dept_id: int) -> str:
        dept = DepartmentRepository.get_by_id(dept_id)
        if not dept:
            raise LookupError("Department not found.")
        label = f"{dept.code} - {dept.name}"
        DepartmentRepository.delete(dept)
        AdminService.log_action(actor_id, "DEPARTMENT_DELETED", target=label)
        db.session.commit()
        return label

    # 5. Fee Structures CRUD
    @staticmethod
    def list_fee_structures():
        return FeeStructureRepository.get_all_ordered()

    @staticmethod
    def create_fee_structure(
        actor_id: int,
        name: str,
        grade_level: str,
        amount: float,
        academic_session: str = "2026-27",
        frequency: str = "Term-wise",
    ) -> FeeStructure:
        name = (name or "").strip()
        grade_level = (grade_level or "").strip()
        if not name or not grade_level or amount <= 0:
            raise AdminError(
                "Please provide a valid fee name, grade level, and amount."
            )

        fs = FeeStructure(
            name=name,
            grade_level=grade_level,
            academic_session=(academic_session or "2026-27").strip(),
            amount=amount,
            frequency=(frequency or "Term-wise").strip(),
        )
        FeeStructureRepository.add(fs)
        AdminService.log_action(
            actor_id,
            "FEE_STRUCTURE_CREATED",
            target=f"{name} ({grade_level})",
            details=f"₹{amount:,.2f}",
        )
        db.session.commit()
        return fs

    @staticmethod
    def update_fee_structure(
        actor_id: int,
        structure_id: int,
        name: str,
        grade_level: str,
        amount: float,
        academic_session: str = "2026-27",
        frequency: str = "Term-wise",
    ) -> FeeStructure:
        structure = FeeStructureRepository.get_by_id(structure_id)
        if not structure:
            raise LookupError("Fee structure not found.")

        name = (name or "").strip()
        grade_level = (grade_level or "").strip()
        if not name or not grade_level or amount <= 0:
            raise AdminError(
                "Please provide a valid title, grade level, and positive amount."
            )

        structure.name = name
        structure.grade_level = grade_level
        structure.academic_session = (academic_session or "2026-27").strip()
        structure.frequency = (frequency or "Term-wise").strip()
        structure.amount = amount

        AdminService.log_action(
            actor_id,
            "FEE_STRUCTURE_UPDATED",
            target=f"{name} ({grade_level})",
            details=f"₹{amount:,.2f}",
        )
        db.session.commit()
        return structure

    @staticmethod
    def delete_fee_structure(actor_id: int, structure_id: int) -> str:
        structure = FeeStructureRepository.get_by_id(structure_id)
        if not structure:
            raise LookupError("Fee structure not found.")
        label = f"{structure.name} ({structure.grade_level})"
        FeeStructureRepository.delete(structure)
        AdminService.log_action(actor_id, "FEE_STRUCTURE_DELETED", target=label)
        db.session.commit()
        return label

    # 6. Course Edit & Delete
    @staticmethod
    def get_course_edit_context(course_id: int):
        course = db.session.get(Course, course_id)
        if not course:
            raise LookupError("Course not found.")
        teachers = Teacher.query.order_by(Teacher.first_name.asc()).all()
        return course, teachers

    @staticmethod
    def update_course(
        actor_id: int,
        course_id: int,
        code: str,
        name: str,
        credits: int = 3,
        grade_level: str = None,
        teacher_id: int = None,
        description: str = None,
        is_active: bool = True,
    ) -> Course:
        course = db.session.get(Course, course_id)
        if not course:
            raise LookupError("Course not found.")

        code = (code or "").strip().upper()
        name = (name or "").strip()
        if not code or not name:
            raise AdminError("Course code and name are required.")
        try:
            course.code = code
            course.name = name
            course.description = (description or "").strip() or None
            course.grade_level = (grade_level or "").strip() or None
            course.teacher_id = teacher_id or None
            course.credits = credits or 3
            course.is_active = is_active
            AdminService.log_action(
                actor_id, "COURSE_UPDATED", target=f"{course.code} - {course.name}"
            )
            db.session.commit()
            return course
        except IntegrityError:
            db.session.rollback()
        raise AdminError("Another course already uses that course code.")

    @staticmethod
    def delete_course(actor_id: int, course_id: int) -> str:
        course = db.session.get(Course, course_id)
        if not course:
            raise LookupError("Course not found.")
        label = f"{course.code} - {course.name}"
        db.session.delete(course)
        AdminService.log_action(actor_id, "COURSE_DELETED", target=label)
        db.session.commit()
        return label
