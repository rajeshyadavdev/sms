# 🎓 EduFlow — Campus & School Management System

**EduFlow** is a full-stack, role-based School & Campus Management System built with **Flask**, **SQLAlchemy**, **Tailwind CSS v4**, and **PostgreSQL / SQLite**. It unifies student enrollment, faculty workflows, attendance tracking, assignment submissions & grading, CGPA transcripts, fee ledgers, leave approvals, and real-time in-app notifications in a single responsive portal with Light/Dark mode.

---

## ✨ Key Features

### 🛡️ Role-Based Access Control (RBAC)
* **Administrator (`ADMIN`)**: System-wide KPI analytics, user role promotion & account status control, department & fee structure CRUD, student leave request approvals, bulk CSV student onboarding, and immutable audit logs.
* **Faculty / Teacher (`TEACHER`)**: Faculty profile, assigned course dashboard, class rosters, one-click bulk daily attendance sheets, and assignment creation & submission grading (auto-synced to student transcripts).
* **Student (`STUDENT`)**: Personal profile & avatar upload, guardian management, course enrollment/dropping, weekly timetable with active-day highlighting, attendance percentage tracker, printable CGPA transcript, fee ledger & payments, leave applications, and assignment uploads.
* **General Portal**: Searchable course catalog, pinned campus noticeboard, and live unread notification feed.

---

## 🏗️ System Architecture & Workflow Diagrams

### 1. High-Level Application Architecture
```mermaid
flowchart TB
    Client["Browser (Tailwind CSS v4 + Dark Mode)"]

    subgraph FlaskApp["EduFlow Flask Application"]
        AuthBP["auth_bp (/login, /register, /me)"]
        MainBP["main_bp (/, /courses, /notices, /notifications)"]
        AdminBP["admin_bp (/admin/*)"]
        TeacherBP["teacher_bp (/teachers/*)"]
        StudentBP["student_bp (/students/*)"]
        NotifService["Notification & Audit Service"]
        ErrorHandlers["Error Handlers (403, 404, 413, 500)"]
    end

    DB[("SQLite (Dev) / PostgreSQL (Prod)")]
    Media[("Local / Docker Volume Storage\n(Avatars & Assignments)")]

    Client <-->|HTTP / Jinja2 + CSRF| AuthBP & MainBP & AdminBP & TeacherBP & StudentBP
    AdminBP & TeacherBP & StudentBP --> NotifService
    AuthBP & MainBP & AdminBP & TeacherBP & StudentBP <--> DB
    AuthBP & StudentBP <--> Media
```

---

### 2. Database Entity-Relationship Diagram (ERD)
```mermaid
erDiagram
    USERS ||--o| STUDENTS : "has profile"
    USERS ||--o| TEACHERS : "has profile"
    USERS ||--o{ NOTIFICATIONS : "receives"
    USERS ||--o{ NOTICES : "posts"
    USERS ||--o{ AUDIT_LOGS : "performs"

    TEACHERS ||--o{ COURSES : "teaches"
    COURSES ||--o{ ENROLLMENTS : "has"
    STUDENTS ||--o{ ENROLLMENTS : "enrolls in"

    COURSES ||--o{ TIMETABLE_SLOTS : "scheduled in"
    COURSES ||--o{ ATTENDANCE_RECORDS : "tracked in"
    STUDENTS ||--o{ ATTENDANCE_RECORDS : "has"

    COURSES ||--o{ GRADE_RECORDS : "evaluated in"
    STUDENTS ||--o{ GRADE_RECORDS : "earns"

    COURSES ||--o{ ASSIGNMENTS : "publishes"
    ASSIGNMENTS ||--o{ ASSIGNMENT_SUBMISSIONS : "receives"
    STUDENTS ||--o{ ASSIGNMENT_SUBMISSIONS : "submits"

    STUDENTS ||--o{ STUDENT_FEES : "billed"
    STUDENTS ||--o{ LEAVE_REQUESTS : "applies for"

    USERS {
        int id PK
        string username UK
        string email UK
        string password_hash
        enum role "ADMIN | TEACHER | STUDENT"
        enum status "ACTIVE | PENDING | SUSPENDED"
        string image_file
        datetime created_at
    }

    STUDENTS {
        int id PK
        int user_id FK
        string roll_number UK
        string admission_number UK
        string grade_level
        string section
        string first_name
        string last_name
        date date_of_birth
        enum gender
        string guardian_name
        string guardian_phone
    }

    TEACHERS {
        int id PK
        int user_id FK
        string employee_id UK
        string first_name
        string last_name
        string department
        string designation
        string qualification
        date joining_date
    }

    COURSES {
        int id PK
        string code UK
        string name
        int credits
        string grade_level
        int teacher_id FK
        boolean is_active
    }

    ENROLLMENTS {
        int id PK
        int student_id FK
        int course_id FK
        enum status "ENROLLED | DROPPED | COMPLETED"
    }

    ASSIGNMENTS {
        int id PK
        int course_id FK
        string title
        datetime due_date
        float max_marks
    }

    ASSIGNMENT_SUBMISSIONS {
        int id PK
        int assignment_id FK
        int student_id FK
        string file_path
        float marks_awarded
        datetime submitted_at
    }

    ATTENDANCE_RECORDS {
        int id PK
        int student_id FK
        int course_id FK
        date date
        enum status "PRESENT | ABSENT | LATE | EXCUSED"
    }

    GRADE_RECORDS {
        int id PK
        int student_id FK
        int course_id FK
        string term
        enum assessment_type
        float marks_obtained
        float max_marks
    }

    STUDENT_FEES {
        int id PK
        int student_id FK
        string invoice_number UK
        float amount_due
        float amount_paid
        date due_date
        enum status "PAID | PENDING | OVERDUE"
    }

    LEAVE_REQUESTS {
        int id PK
        int student_id FK
        enum leave_type
        date start_date
        date end_date
        enum status "PENDING | APPROVED | REJECTED"
    }

    NOTIFICATIONS {
        int id PK
        int user_id FK
        string title
        string message
        string link
        boolean is_read
    }
```

---

### 3. Assignment & Auto-Notification Sequence Diagram
```mermaid
sequenceDiagram
    actor Teacher
    participant App as Flask Portal
    participant DB as Database
    actor Student

    Teacher->>App: POST /teachers/courses/{id}/assignments
    App->>DB: Save Assignment & query enrolled Students
    App->>DB: Insert Notification for each Student
    App-->>Teacher: Flash "Assignment posted"

    Student->>App: Opens Portal (Header Bell Badge = 1)
    Student->>App: GET /notifications/{id}/open
    App->>DB: Mark Notification is_read = True
    App-->>Student: Redirect to /students/assignments/{id}/submit

    Student->>App: POST /students/assignments/{id}/submit
    App->>DB: Save AssignmentSubmission
    Teacher->>App: POST /teachers/submissions/{id}/grade
    App->>DB: Update marks, sync GradeRecord, & notify Student
```

---

## 🖼️ Screenshots

> *Create a `docs/screenshots/` folder in your repo, drop your PNG/JPG captures inside, and keep these image links intact!*

### 1. Overview & Authentication

| Campus Overview (Dark Mode) | Login & Account Profile |
| :---: | :---: |
| ![Campus Overview](docs/screenshots/overview.png) | ![Login & Profile](docs/screenshots/profile.png) |

### 2. Student Portal

| Weekly Timetable & Courses | Assignments & Transcript |
| :---: | :---: |
| ![Student Timetable](docs/screenshots/student_timetable.png) | ![Student Transcript](docs/screenshots/student_transcript.png) |

### 3. Faculty / Teacher Portal

| Assigned Courses & Roster | Bulk Attendance & Grading |
| :---: | :---: |
| ![Teacher Courses](docs/screenshots/teacher_courses.png) | ![Bulk Attendance](docs/screenshots/teacher_attendance.png) |

### 4. Administration Portal

| Admin Dashboard & Leave Approvals | User Management & Fee Structures |
| :---: | :---: |
| ![Admin Dashboard](docs/screenshots/admin_dashboard.png) | ![User Management](docs/screenshots/admin_users.png) |

---

## 📂 Project Structure

```text
sms/
├── app/
│   ├── __init__.py              # Application factory, blueprint registration & context processors
│   ├── extensions.py            # SQLAlchemy (with naming convention), Migrate, LoginManager, CSRF
│   ├── admin/                   # Admin models (Department, FeeStructure, AuditLog) & routes
│   ├── auth/                    # Authentication, User model, avatar upload & password reset
│   ├── core/                    # Global error handlers (403, 404, 413, 500)
│   ├── course/                  # Course catalog model
│   ├── main/                    # Overview, Notices, Notifications & notification helpers
│   ├── student/                 # Student, Enrollment, Timetable, Attendance, Grades, Fees, Leave
│   ├── teacher/                 # Teacher profile, rosters, bulk attendance & assignment grading
│   ├── static/
│   │   ├── src/input.css        # Tailwind CSS v4 source directives
│   │   ├── css/output.css       # Compiled & minified production stylesheet
│   │   └── uploads/             # Avatars & assignment submissions
│   └── templates/               # Jinja2 templates & responsive macros (_sidebar.html, _header.html)
├── migrations/                  # Alembic database migrations
├── tests/                       # Pytest fixtures, RBAC tests, workflow & route smoke tests
├── config.py                    # Development, Testing & Production configurations
├── seed.py                      # Idempotent database seeder for demo accounts & academic data
├── run.py                       # Application entry point
├── Dockerfile                   # Multi-worker Gunicorn production image
├── docker-compose.yml           # Web + PostgreSQL 16 service orchestration
└── requirements.txt             # Python dependencies
```

---

## 🚀 Local Setup & Installation

### 1. Clone & Create Virtual Environment
```bash
git clone https://github.com<your-username>/eduflow-sms.git
cd eduflow-sms
python3 -m venv venv
source venv/bin/activate
pip install -r requirements.txt
```

### 2. Configure Environment Variables
```bash
cp .env.example .env
# Edit .env and set a secure SECRET_KEY
```

### 3. Initialize Database & Seed Sample Data
```bash
flask --app run db upgrade
python seed.py
```

### 4. Build Tailwind CSS (Optional for Template Edits)
```bash
tailwindcss -i ./app/static/src/input.css -o ./app/static/css/output.css --minify
```
