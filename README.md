# PlaceWise

[![Tests](https://github.com/PixelCode01/placewise/actions/workflows/tests.yml/badge.svg)](https://github.com/PixelCode01/placewise/actions/workflows/tests.yml)

A campus placement portal built with Flask and SQLite. The placement office
(admin) approves recruiters and their job drives, companies review applicants,
and students apply to drives they're eligible for and track where each
application stands.

![Admin dashboard](docs/screenshots/admin-dashboard.png)

## Features

**Admin**
- approve or reject company sign-ups, one at a time or in bulk
- approve drives before students can see them
- search students and companies, edit profiles, deactivate or blacklist accounts
- reports: selected students by department and company

**Company**
- register and wait for approval, then create, edit, close or delete drives
- see applicants for each drive with CGPA, department and resume
- move applications through *applied → shortlisted → selected / rejected*;
  the student gets a notification each time

**Student**
- register with a resume (PDF/DOC/DOCX, max 5 MB)
- browse approved drives with search, job-type filter and sorting
- apply once per drive; CGPA cut-offs and deadlines are checked on the server
- dashboard and history showing the status of every application

| Student: browsing drives | Company: reviewing applicants |
| --- | --- |
| ![Drives](docs/screenshots/student-drives.png) | ![Drive applicants](docs/screenshots/company-drive.png) |

## How it's built

- **Flask** with one blueprint per role (`routes/admin.py`, `company.py`,
  `student.py`, `auth.py`) and a decorator per role that re-checks the account
  on every request, so deactivating or blacklisting someone takes effect
  immediately, even mid-session.
- **SQLite** through the standard `sqlite3` module, no ORM. The schema is in
  `database.py`: `admin`, `company`, `student`, `placement_drive`,
  `application` and `notification`. A `UNIQUE(student_id, drive_id)`
  constraint backs up the "apply once" rule.
- **Flask-Login** for sessions. One login form serves all three roles, and the
  session id is stored as `id:role` since each role has its own table.
- **CSRF protection** on every form via Flask-WTF.
- Passwords are hashed with Werkzeug. Resumes are stored under
  `static/uploads/` but served through a route that only lets the student, the
  admin, or a company the student applied to download them.
- Templates use Jinja and Bootstrap 5.

## Running it locally

```bash
python3 -m venv venv
source venv/bin/activate
pip install -r requirements.txt
python seed_demo.py   # optional: sample companies, drives and students
python app.py
```

Open http://127.0.0.1:5000.

| Role | Login | Password |
| --- | --- | --- |
| Admin | `admin` | `admin123` |
| Company (demo data) | `hr@northwind.test` | `demo123` |
| Student (demo data) | `aarav@student.test` | `demo123` |

The database (`placement.db`) is created on first start. Change the admin
password with `python reset_admin.py`.

## Configuration

| Variable | Default | Notes |
| --- | --- | --- |
| `SECRET_KEY` | random per process | set this in production, otherwise every restart logs everyone out |
| `PLACEWISE_DB` | `./placement.db` | path to the SQLite file |
| `FLASK_DEBUG` | off | `1` enables the debugger |

For a WSGI host (PythonAnywhere, gunicorn) point it at `app:app`; tables are
created on import.

## Tests

```bash
pip install pytest
pytest
```

The tests run the full flow through Flask's test client: registration,
approvals, applying, CGPA and deadline checks, role access, deactivation and
CSRF.
