# 🎓 EduFlow — Campus & Student Management System

**EduFlow** is a full-stack, role-based **Campus & Student Management System** built with **Flask**, **SQLAlchemy**, and **Tailwind CSS v4**. Designed around a strict **5-layer enterprise architecture** (`Models → Repositories → Services → Forms → Routes`), it unifies student enrollment, bulk CSV onboarding, weekly timetables, attendance tracking, assignment workflows, credit-weighted CGPA transcripts, leave approvals, and fee ledgers into a single responsive web application with Light & Dark mode support.

[![EduFlow CI](https://github.com/rajeshyadavdev/sms/actions/workflows/ci.yml/badge.svg)](https://github.com/rajeshyadavdev/sms/actions/workflows/ci.yml)
![Tests](https://img.shields.io/badge/tests-58%20passed-brightgreen)
![Python 3.13+](https://img.shields.io/badge/python-3.13%2B-3776AB?logo=python&logoColor=white)
![Flask 3](https://img.shields.io/badge/flask-3.x-000000?logo=flask&logoColor=white)
![Tailwind CSS v4](https://img.shields.io/badge/Tailwind_CSS-v4-38B2AC?logo=tailwind-css&logoColor=white)



---

## 📸 Application Screenshots

### 1. Campus Overview (Light & Dark Mode)

| Campus Overview — Light Mode | Campus Overview — Dark Mode |
| :---: | :---: |
| ![Campus Overview Light](docs/screenshots/01-home-light.png) | ![Campus Overview Dark](docs/screenshots/02-home-dark.png) |

### 2. Administration & Governance Portal

| Admin KPI Dashboard & Leave Queue | User Roles & Account Status Management |
| :---: | :---: |
| ![Admin Dashboard](docs/screenshots/03-admin-dashboard.png) | ![Admin Users RBAC](docs/screenshots/04-admin-users.png) |

### 3. Faculty & Teaching Portal

| Bulk Class Attendance Sheet | Assignment Review & Inline Grading |
| :---: | :---: |
| ![Teacher Attendance](docs/screenshots/05-teacher-attendance.png) | ![Teacher Grading](docs/screenshots/06-teacher-grading.png) |

### 4. Student Self-Service Portal

| Weekly Class Timetable | Official CGPA Academic Transcript |
| :---: | :---: |
| ![Student Timetable](docs/screenshots/07-student-timetable.png) | ![Student Transcript](docs/screenshots/08-student-transcript.png) |

---

## 🛠️ Tech Stack & Tools

| Layer / Domain | Technology / Library | Purpose |
| :--- | :--- | :--- |
| **Backend Framework** | Python 3.14, Flask 3 | Application factory (`create_app`), Blueprints, CLI seed commands, HTTP error handlers |
| **ORM & Database** | Flask-SQLAlchemy, SQLAlchemy 2, SQLite / PostgreSQL | Declarative models, Enum constraints, cascading relationships, transaction commits/rollbacks |
| **Migrations** | Flask-Migrate (Alembic) | Version-controlled schema migrations |
| **Authentication & Security** | Flask-Login, Flask-WTF, Werkzeug Security, `itsdangerous` | Session management, CSRF protection, password hashing, signed email verification & password-reset tokens |
| **Frontend & Styling** | Jinja2, Tailwind CSS v4 (`@tailwindcss/cli`) | Responsive mobile-first UI, `[data-theme="dark"]` dark mode, print-optimized official transcripts |
| **Automated Testing** | Pytest, Flask Test Client | 35 automated smoke, RBAC, CRUD, CSV import, grading, attendance, and finance integration tests |
---

## 🏗️ Layered Architecture & Request Flow

Every HTTP request travels strictly downward through five decoupled layers—**Routes never execute raw SQL queries**, and **Repositories never handle HTTP redirects or flash messages**:

```mermaid
flowchart TD
    Client["🌐 Browser / HTTP Client (HTML or JSON)"]
    Routes["🧭 Routes Layer (routes.py)\nBlueprint routing, RBAC guards, flash() & render_template()"]
    Forms["📋 Validation Layer (forms.py)\nFlask-WTF & WTForms field/file validation + CSRF"]
    Services["⚙️ Service Layer (services.py)\nBusiness rules, CGPA math, file uploads, notifications, audit logs"]
    Repos["🗄️ Repository Layer (repositories.py)\nReusable SQLAlchemy queries, pagination & filters"]
    Models["🧱 Domain Models (models.py)\nORM tables, Python Enums, hybrid properties & relationships"]
    DB[("💾 Relational Database\nSQLite / PostgreSQL")]

    Client <--> Routes
    Routes <--> Forms
    Routes <--> Services
    Services <--> Repos
    Repos <--> Models
    Models <--> DB
```

### Step-by-Step Execution Lifecycle
1. **HTTP Request & Security Middleware**: Flask validates the CSRF token (`Flask-WTF`) and resolves `current_user` (`Flask-Login`).
2. **Route Controller (`routes.py`)**: Enforces role-based access (`@login_required`, `is_admin`, `is_teacher`, or profile ownership), validates form inputs via `forms.py`, and delegates work to a static `@staticmethod` service method.
3. **Service Layer (`services.py`)**: Executes domain logic (computing credit-weighted CGPA, checking late submission deadlines, saving attachments, dispatching `NotificationService` alerts, and recording `AdminAuditLog` entries) within an atomic `db.session.commit()`.
4. **Repository Layer (`repositories.py`)**: Encapsulates all `db.session.execute(select(...))` queries, eager joins, and pagination.
5. **Response Rendering**: Returns either a server-rendered Jinja2 template (`base.html` + Tailwind v4 `output.css`) or a JSON payload (`Accept: application/json`).

---

## 🧬 Data Modeling & Entity-Relationship (ER) Diagram

```mermaid
erDiagram
    USER ||--o| STUDENT : "1:1 student_profile"
    USER ||--o| TEACHER : "1:1 teacher_profile"
    USER ||--o{ NOTIFICATION : "receives"
    USER ||--o{ NOTICE : "posts"
    USER ||--o{ ADMIN_AUDIT_LOG : "performs"

    TEACHER ||--o{ COURSE : "teaches"

    STUDENT ||--o{ ENROLLMENT : "enrolls via"
    COURSE ||--o{ ENROLLMENT : "has students"

    COURSE ||--o{ TIMETABLE_SLOT : "scheduled in"
    COURSE ||--o{ ASSIGNMENT : "publishes"
    ASSIGNMENT ||--o{ ASSIGNMENT_SUBMISSION : "collects"
    STUDENT ||--o{ ASSIGNMENT_SUBMISSION : "submits"

    STUDENT ||--o{ ATTENDANCE_RECORD : "has"
    COURSE ||--o{ ATTENDANCE_RECORD : "tracked for"

    STUDENT ||--o{ GRADE_RECORD : "earns"
    COURSE ||--o{ GRADE_RECORD : "graded in"

    STUDENT ||--o{ STUDENT_FEE : "billed"
    STUDENT ||--o{ LEAVE_REQUEST : "applies for"

    USER {
        int id PK
        string username UK
        string email UK
        string password_hash
        enum role "ADMIN | TEACHER | STUDENT"
        enum status "PENDING | ACTIVE | SUSPENDED"
        string avatar_file
    }

    STUDENT {
        int id PK
        int user_id FK
        string roll_number UK
        string admission_number UK
        string first_name
        string last_name
        string grade_level
        string section
        date date_of_birth
        enum gender "MALE | FEMALE | OTHER"
        string guardian_name
        string guardian_phone
    }

    TEACHER {
        int id PK
        int user_id FK
        string employee_id UK
        string first_name
        string last_name
        string department
        string designation
        date joining_date
    }

    COURSE {
        int id PK
        string code UK
        string name
        int credits
        string grade_level
        int teacher_id FK
        bool is_active
    }

    ENROLLMENT {
        int id PK
        int student_id FK
        int course_id FK
        enum status "ENROLLED | DROPPED | COMPLETED"
        datetime enrolled_at
    }

    ATTENDANCE_RECORD {
        int id PK
        int student_id FK
        int course_id FK
        date date
        enum status "PRESENT | ABSENT | LATE | EXCUSED"
        int marked_by_id FK
    }

    GRADE_RECORD {
        int id PK
        int student_id FK
        int course_id FK
        string term
        enum assessment_type "EXAM | QUIZ | ASSIGNMENT | PROJECT"
        float marks_obtained
        float max_marks
    }

    ASSIGNMENT {
        int id PK
        int course_id FK
        string title
        datetime due_date
        float max_marks
    }

    ASSIGNMENT_SUBMISSION {
        int id PK
        int assignment_id FK
        int student_id FK
        text submission_text
        string file_path
        enum status "SUBMITTED | LATE | GRADED"
        float marks_awarded
    }

    STUDENT_FEE {
        int id PK
        int student_id FK
        string invoice_number UK
        string title
        float amount_due
        float amount_paid
        date due_date
        enum status "PENDING | PARTIAL | PAID | OVERDUE"
    }

    LEAVE_REQUEST {
        int id PK
        int student_id FK
        enum leave_type "MEDICAL | PERSONAL | EVENT | OTHER"
        date start_date
        date end_date
        enum status "PENDING | APPROVED | REJECTED"
    }
```

### Core Model Relationships Summary
* **`User` ↔ `Student` / `Teacher` (`1:1`)**: Every login account belongs to `User` (`role` = `ADMIN`, `TEACHER`, or `STUDENT`) and links to at most one domain profile (`student_profile` or `teacher_profile`) with `cascade="all, delete-orphan"`.
* **`Student` ↔ `Course` (`M:N` via `Enrollment`)**: Managed through `Enrollment` with a unique constraint on `(student_id, course_id)` and soft status tracking (`ENROLLED`, `DROPPED`, `COMPLETED`).
* **`Teacher` → `Course` (`1:N`)**: A faculty member can teach multiple courses (`teacher.courses`); deleting a teacher sets `course.teacher_id = NULL` (`ondelete="SET NULL"`).
* **`Course` → `TimetableSlot` / `Assignment` (`1:N`)**: Courses own weekly schedule slots (`DayOfWeek` + start/end times) and coursework assignments.
* **`Assignment` + `Student` → `AssignmentSubmission` (`1:N`)**: Enforces one submission per `(assignment_id, student_id)`, automatically tagging late turn-ins (`SUBMITTED` vs. `LATE`) and locking edits once `GRADED`.
* **`Student` + `Course` → `AttendanceRecord` & `GradeRecord`**: Unique per `(student_id, course_id, date)` for attendance and `(student_id, course_id, term, assessment_type)` for grades. `GradeRecord` dynamically calculates `percentage`, `letter_grade` (`A+` through `F`), and `grade_points` (`10.0` scale) for CGPA transcripts.
---

## 📂 Project Structure

```text
sms/
├── docs/
│   └── screenshots/                # 8 Light & Dark mode application screenshots for README.md
│
├── app/
│   ├── __init__.py                 # Application factory, extensions, context processors & error handlers
│   ├── config.py                   # Environment-based Dev / Test / Prod configurations
│   ├── extensions.py               # SQLAlchemy, LoginManager, Migrate, CSRFProtect instances
│   ├── cli.py                      # Flask CLI commands (e.g., `flask seed` demo data generator)
│   │
│   ├── auth/                       # Authentication & Account Management Blueprint
│   │   ├── models.py               # User, UserRole, AccountStatus
│   │   ├── repositories.py         # User lookup & persistence queries
│   │   ├── services.py             # Registration, login, avatar upload, password reset & email tokens
│   │   ├── forms.py                # LoginForm, RegisterForm, UpdateProfileForm, ChangePasswordForm
│   │   └── routes.py               # /login, /register, /logout, /me, /change-password, /reset-password
│   │
│   ├── main/                       # Campus Overview, Catalog, Notices & Notifications Blueprint
│   │   ├── models.py               # Course, Notice, NoticeCategory, Notification
│   │   ├── repositories.py         # Catalog search, notice ordering, unread notification queries
│   │   ├── services.py             # PortalService & NotificationService
│   │   └── routes.py               # /, /courses, /notices, /notifications
│   │
│   ├── admin/                      # Administration & Governance Blueprint
│   │   ├── models.py               # Department, FeeStructure, AdminAuditLog
│   │   ├── repositories.py         # User filters, leave queue, audit log pagination
│   │   ├── services.py             # AdminService (KPIs, RBAC updates, leave decisions, audit logging)
│   │   └── routes.py               # /admin/dashboard, /admin/users, /admin/departments, /admin/fees, /admin/logs
│   │
│   ├── teacher/                    # Faculty Portal Blueprint
│   │   ├── models.py               # Teacher, TimetableSlot, DayOfWeek, Assignment, AssignmentSubmission
│   │   ├── repositories.py         # Faculty courses, active rosters, submissions queries
│   │   ├── services.py             # TeacherService (bulk attendance, assignment creation, grading)
│   │   ├── forms.py                # AssignmentForm
│   │   └── routes.py               # /teachers/me, /teachers/me/courses, /teachers/courses/<id>/*
│   │
│   ├── student/                    # Student Directory & Self-Service Portal Blueprint
│   │   ├── models.py               # Student, Enrollment, AttendanceRecord, GradeRecord, StudentFee, LeaveRequest
│   │   ├── repositories.py         # StudentDirectory, Enrollment, Academics, Finance & Leave repositories
│   │   ├── services.py             # StudentService (CRUD, CSV import, CGPA transcript, fees, submissions)
│   │   ├── forms.py                # StudentForm, EditStudentForm, BulkUploadForm, MarkAttendanceForm, GradeEntryForm, etc.
│   │   └── routes.py               # /students/*, /students/me/*, /students/<id>/*
│   │
│   ├── static/
│   │   ├── src/input.css           # Tailwind CSS v4 source entry (`@import "tailwindcss";`)
│   │   ├── css/output.css          # Compiled & minified production stylesheet
│   │   └── upload/                 # User avatars & student assignment attachments
│   │
│   └── templates/                  # 27 Responsive Jinja2 Templates (Light & Dark Mode)
│       ├── base.html               # Master layout shell, theme loader & print rules
│       ├── index.html              # Role-aware campus landing overview
│       ├── macros/                 # _sidebar.html, _header.html, _flash.html
│       ├── auth/                   # login.html, register.html, me.html, change_password.html, email_request.html, reset_password.html
│       ├── main/                   # courses.html, notices.html, notifications.html
│       ├── admin/                  # dashboard.html, users.html, departments.html, fee_structures.html, audit_logs.html, edit_*.html
│       ├── teachers/               # profile.html, courses.html, roster.html, attendance.html, assignments.html, submissions.html
│       ├── students/               # index.html, profile.html, edit.html, bulk.html, courses.html, timetable.html, attendance.html, grades.html, transcript.html, fees.html, leave_requests.html, assignments.html, submit_assignment.html
│       └── errors/                 # 403.html, 404.html, 500.html
│
├── tests/                          # Automated Pytest Suite (35 integration & smoke tests)
│   ├── conftest.py                 # App/client/auth fixtures & isolated test database setup
│   ├── test_app.py                 # Core auth, RBAC, leave approval & fee payment workflow tests
│   └── test_smoke_all_routes.py    # Comprehensive GET/POST route & CSV bulk import smoke tests
│
├── run.py                          # Application entry point
└── requirements.txt                # Python dependencies
```
---

## 🗺️ Complete Route Reference

### 1. Authentication & Account (`auth` Blueprint)

| Method(s) | Route | Access | Description |
| :--- | :--- | :--- | :--- |
| `GET, POST` | `/login` | Public | Authenticates user credentials and starts a session |
| `GET, POST` | `/register` | Public | Creates a new `STUDENT` account and sends an activation link |
| `POST` | `/logout` | Authenticated | Logs out the current user (CSRF-protected) |
| `GET` | `/verify-email/<token>` | Public | Activates a user account via signed verification token |
| `GET, POST` | `/resend-verification` | Public | Resends an email verification token |
| `GET, POST` | `/forgot-password` | Public | Dispatches a time-limited password reset token |
| `GET, POST` | `/reset-password/<token>` | Public | Validates reset token and sets a new password |
| `GET, POST` | `/me` | Authenticated | View and update username or profile avatar (`multipart/form-data`) |
| `GET, POST` | `/change-password` | Authenticated | Updates password after verifying current credentials |

### 2. Campus Overview, Catalog & Alerts (`main` Blueprint)

| Method(s) | Route | Access | Description |
| :--- | :--- | :--- | :--- |
| `GET` | `/` | Public / All | Role-aware campus dashboard with live counts, shortcuts & latest notices |
| `GET, POST` | `/courses` | Public (`POST`: Admin) | Searchable course catalog; Admins can create new courses |
| `GET, POST` | `/notices` | Public (`POST`: Admin/Teacher) | Campus noticeboard with pinned announcements & category badges |
| `POST` | `/notices/<int:notice_id>/delete` | Admin / Teacher | Deletes an announcement from the noticeboard |
| `GET` | `/notifications` | Authenticated | Personal activity feed (grades, assignments, fee invoices, leave decisions) |
| `POST` | `/notifications/mark-all-read` | Authenticated | Marks all unread notifications as read |
| `GET` | `/notifications/<int:notif_id>/open` | Authenticated | Marks a single notification read and redirects to its target resource |

### 3. Administration & Governance (`admin` Blueprint — `ADMIN` only)

| Method(s) | Route | Access | Description |
| :--- | :--- | :--- | :--- |
| `GET` | `/admin/dashboard` | Admin | Campus KPIs (students, faculty, collected/pending fees, approvals) & leave queue |
| `POST` | `/admin/leaves/<int:leave_id>/review` | Admin | Approves or rejects a student leave request with remarks & notification |
| `GET` | `/admin/users` | Admin | Lists all portal users with role filter pills (`ADMIN`, `TEACHER`, `STUDENT`) |
| `POST` | `/admin/users/<int:user_id>/access` | Admin | Updates a user's `role` and `status` (`ACTIVE`, `PENDING`, `SUSPENDED`) |
| `GET, POST` | `/admin/departments` | Admin | Lists and creates academic departments |
| `POST` | `/admin/departments/<int:dept_id>/delete` | Admin | Deletes an academic department |
| `GET, POST` | `/admin/fee-structures` | Admin | Manages grade-level fee templates (annual, term-wise, monthly, one-time) |
| `GET, POST` | `/admin/fee-structures/<int:structure_id>/edit` | Admin | Edits an existing fee structure template |
| `POST` | `/admin/fee-structures/<int:structure_id>/delete` | Admin | Deletes a fee structure template |
| `GET, POST` | `/admin/courses/<int:course_id>/edit` | Admin | Updates course details, credits, assigned teacher, or active status |
| `POST` | `/admin/courses/<int:course_id>/delete` | Admin | Deletes a course from the catalog |
| `GET` | `/admin/logs` | Admin | Paginated security audit trail of administrative actions |

### 4. Faculty Portal (`teacher` Blueprint — `TEACHER` / `ADMIN`)

| Method(s) | Route | Access | Description |
| :--- | :--- | :--- | :--- |
| `GET` | `/teachers/me` | Teacher | Displays logged-in faculty member's profile, qualification & teaching load |
| `GET` | `/teachers/me/courses` | Teacher / Admin | Lists courses assigned to the faculty member (all active courses for Admins) |
| `GET` | `/teachers/courses/<int:course_id>/roster` | Assigned Teacher / Admin | Displays enrolled students with quick links to attendance, marks & profiles |
| `GET, POST` | `/teachers/courses/<int:course_id>/attendance` | Assigned Teacher / Admin | Date-based bulk attendance sheet with one-click *Mark All Present* |
| `GET, POST` | `/teachers/courses/<int:course_id>/assignments` | Assigned Teacher / Admin | Lists course assignments and posts new assignments with due dates |
| `GET` | `/teachers/assignments/<int:assignment_id>/submissions` | Assigned Teacher / Admin | Reviews student text/file submissions for an assignment |
| `POST` | `/teachers/submissions/<int:submission_id>/grade` | Assigned Teacher / Admin | Awards marks & feedback, marks submission `GRADED`, and notifies the student |

### 5. Student Directory & Self-Service (`student` Blueprint — `/students`)

| Method(s) | Route | Access | Description |
| :--- | :--- | :--- | :--- |
| `GET, POST` | `/students/` | Admin / Teacher (`POST`: Admin) | Paginated, searchable student directory & inline enrollment form |
| `GET, POST` | `/students/bulk` | Admin | Bulk student onboarding via CSV upload with row-level error reporting |
| `GET` | `/students/bulk/sample.csv` | Admin | Downloads a pre-formatted CSV template for bulk student import |
| `GET` | `/students/me` | Student | Redirects or renders the logged-in student's profile |
| `GET` | `/students/<int:student_id>` | Owner / Teacher / Admin | Detailed student academic, personal & guardian profile |
| `GET, POST` | `/students/<int:student_id>/edit` | Admin | Updates student account, academic details & guardian contact |
| `POST` | `/students/<int:student_id>/delete` | Admin | Permanently deletes a student profile and associated login account |
| `GET, POST` | `/students/<int:student_id>/guardians` | Owner / Teacher / Admin | Views and updates primary emergency/guardian contact info |
| `GET, POST` | `/students/<int:student_id>/courses` | Owner / Teacher / Admin | Views enrolled courses & total credits; enrolls in available courses |
| `POST, DELETE` | `/students/<int:student_id>/courses/<int:course_id>[/drop]` | Owner / Admin | Drops an active course enrollment (supports HTML form & JSON API) |
| `GET` | `/students/me/timetable` | Student | Weekly Monday–Saturday class timetable highlighting today's schedule |
| `GET, POST` | `/students/<int:student_id>/attendance` | Owner / Teacher / Admin | Attendance KPI summary & history; Teachers/Admins can mark individual records |
| `GET, POST` | `/students/<int:student_id>/grades` (alias `/marks`) | Owner / Teacher / Admin | Assessment scores & percentages; Teachers/Admins can record/update marks |
| `GET` | `/students/<int:student_id>/transcript` | Owner / Teacher / Admin | Print-optimized official transcript with credit-weighted CGPA (`10.0` scale) |
| `GET, POST` | `/students/<int:student_id>/fees` | Owner / Admin (`POST`: Admin) | Student fee ledger summary & invoice history; Admins can issue new invoices |
| `POST` | `/students/<int:student_id>/fees/<int:fee_id>/pay` | Admin | Records full payment (`UPI`, `Card`, `Cash`) and marks invoice `PAID` |
| `GET, POST` | `/students/me/leave-requests` | Student | Submits new leave applications and tracks approval status |
| `POST` | `/students/me/leave-requests/<int:leave_id>/cancel` | Student | Cancels a pending leave request |
| `GET` | `/students/me/assignments` | Student | Lists all assignments across enrolled courses with overdue/graded badges |
| `GET, POST` | `/students/assignments/<int:assignment_id>/submit` | Student | Submits or updates assignment text and file attachments (until graded) |

---

## 🚀 Getting Started

### 1. Clone & Create Virtual Environment
```bash
git clone <your-repository-url>
cd sms
python3 -m venv venv
source venv/bin/activate
pip install -r requirements.txt
```

### 2. Build Production Tailwind CSS
```bash
tailwindcss -i ./app/static/src/input.css -o ./app/static/css/output.css --minify
```

### 3. Initialize Database & Seed Demo Data
```bash
flask db upgrade
flask seed
```

### 4. Run the Application & Test Suite
```bash
# Start development server
flask run

# Run full pytest suite (35 tests)
python -m pytest -v
```
