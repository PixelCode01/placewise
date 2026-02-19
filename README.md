# PlaceWise - Placement Portal Application

A Flask-based Placement Portal for managing campus recruitment. Supports three roles: Admin, Company, and Student — with proper role-based access, approval workflows, and a relational SQLite database.

## How to Run

```bash
# create virtual environment
python3 -m venv venv
source venv/bin/activate

# install dependencies
pip install -r requirements.txt

# run the app
python app.py
```

Open http://127.0.0.1:5000 in your browser.

## Default Admin Login

- **Username:** admin
- **Password:** admin123

Companies and students can register from the login page.

## Tech Stack

- **Backend:** Flask, Flask-Login, Flask-WTF
- **Frontend:** Jinja2, HTML, CSS, Bootstrap 5
- **Database:** SQLite (created programmatically)

## Features

- Admin: approve/reject companies & drives, search, blacklist, deactivate, delete users
- Company: register, manage profile, create/edit/close drives, shortlist/select/reject students
- Student: register, update profile with resume upload, browse approved drives, apply, track status, view history
- Duplicate application prevention, CGPA-based eligibility check
- Role-based access control on all routes
