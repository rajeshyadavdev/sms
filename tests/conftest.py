import os
import sys
from datetime import date

# Ensure project root is on sys.path so `from app import create_app` always resolves
sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..")))

import pytest

from app import create_app
from app.auth.models import Role, Status, User
from app.course.models import Course
from app.extensions import db
from app.student.models import Gender, GradeLevel, GuardianRelation, Section, Student
from app.teacher.models import Teacher


@pytest.fixture
def app():
    app = create_app("testing")

    with app.app_context():
        db.create_all()

        # 1. Create Test Users (Admin, Teacher, Student)
        admin = User(
            username="admin_test",
            email="admin@test.com",
            role=Role.ADMIN,
            status=Status.ACTIVE,
        )
        admin.set_password("admin123")

        t_user = User(
            username="teacher_test",
            email="teacher@test.com",
            role=Role.TEACHER,
            status=Status.ACTIVE,
        )
        t_user.set_password("teacher123")

        s_user = User(
            username="student_test",
            email="student@test.com",
            role=Role.STUDENT,
            status=Status.ACTIVE,
        )
        s_user.set_password("student123")

        db.session.add_all([admin, t_user, s_user])
        db.session.flush()

        # 2. Create Teacher & Student Profiles
        teacher = Teacher(
            user_id=t_user.id,
            employee_id="EMP-T01",
            first_name="Test",
            last_name="Teacher",
            department="CSE",
        )
        student = Student(
            user_id=s_user.id,
            roll_number="STU-T01",
            admission_number="ADM-T01",
            admission_date=date.today(),
            grade_level=GradeLevel.CLASS_10,
            section=Section.SECTION_A,
            first_name="Test",
            last_name="Student",
            date_of_birth=date(2010, 5, 1),
            gender=Gender.MALE,
            guardian_name="Parent Test",
            guardian_relation=GuardianRelation.FATHER,
            guardian_phone="9876543210",
        )
        db.session.add_all([teacher, student])
        db.session.flush()

        # 3. Create Sample Course assigned to Test Teacher
        course = Course(
            code="CS-101",
            name="Intro to CS",
            credits=4,
            teacher_id=teacher.id,
            is_active=True,
        )
        db.session.add(course)
        db.session.commit()

        yield app

        db.session.remove()
        db.drop_all()


@pytest.fixture
def client(app):
    return app.test_client()


class AuthActions:
    def __init__(self, client):
        self._client = client

    def login(self, username, password):
        return self._client.post(
            "/auth/login",
            data={"username": username, "password": password},
            follow_redirects=True,
        )

    def logout(self):
        return self._client.post("/auth/logout", follow_redirects=True)


@pytest.fixture
def auth(client):
    return AuthActions(client)
