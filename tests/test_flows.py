from datetime import date, timedelta

import database
from conftest import login, register_company, register_student


def query(sql, *args):
    import sqlite3

    db = sqlite3.connect(database.DATABASE)
    db.row_factory = sqlite3.Row
    try:
        return db.execute(sql, args).fetchall()
    finally:
        db.close()


def logout(client):
    client.get("/logout", follow_redirects=True)


def approved_company_with_drive(client, min_cgpa="7.0", deadline=None):
    """Register a company, approve it, create a drive and approve that too."""
    register_company(client)
    company_id = query("SELECT id FROM company")[0]["id"]

    login(client, "admin", "admin", "admin123")
    client.post(f"/admin/company/{company_id}/approve")
    logout(client)

    login(client, "company", "hr@acme.test", "secret123")
    deadline = deadline or (date.today() + timedelta(days=7)).isoformat()
    client.post(
        "/company/create-drive",
        data={
            "job_title": "Backend Intern",
            "min_cgpa": min_cgpa,
            "application_deadline": deadline,
            "max_positions": "2",
        },
    )
    logout(client)
    drive_id = query("SELECT id FROM placement_drive")[0]["id"]

    login(client, "admin", "admin", "admin123")
    client.post(f"/admin/drive/{drive_id}/approve")
    logout(client)
    return drive_id


def test_default_admin_can_log_in(client):
    response = login(client, "admin", "admin", "admin123")
    assert b"Invalid admin credentials" not in response.data
    assert client.get("/admin/dashboard").status_code == 200


def test_wrong_password_is_rejected(client):
    response = login(client, "admin", "admin", "nope")
    assert b"Invalid admin credentials" in response.data


def test_company_cannot_log_in_before_approval(client):
    register_company(client)
    response = login(client, "company", "hr@acme.test", "secret123")
    assert b"pending admin approval" in response.data
    assert client.get("/company/dashboard").status_code == 302


def test_duplicate_student_registration(client):
    register_student(client)
    response = register_student(client)
    assert b"already exists" in response.data
    assert len(query("SELECT id FROM student")) == 1


def test_student_can_apply_once(client):
    drive_id = approved_company_with_drive(client)
    register_student(client)
    login(client, "student", "asha@example.com", "secret123")

    client.post(f"/student/drive/{drive_id}/apply", follow_redirects=True)
    client.post(f"/student/drive/{drive_id}/apply", follow_redirects=True)

    assert len(query("SELECT id FROM application")) == 1


def test_cgpa_requirement_is_enforced(client):
    drive_id = approved_company_with_drive(client, min_cgpa="9.0")
    register_student(client, cgpa="8.0")
    login(client, "student", "asha@example.com", "secret123")

    response = client.post(f"/student/drive/{drive_id}/apply", follow_redirects=True)
    assert b"minimum CGPA" in response.data
    assert query("SELECT id FROM application") == []


def test_cannot_apply_after_deadline(client):
    yesterday = (date.today() - timedelta(days=1)).isoformat()
    drive_id = approved_company_with_drive(client, deadline=yesterday)
    register_student(client)
    login(client, "student", "asha@example.com", "secret123")

    response = client.post(f"/student/drive/{drive_id}/apply", follow_redirects=True)
    assert b"deadline" in response.data
    assert query("SELECT id FROM application") == []


def test_roles_cannot_open_each_others_pages(client):
    register_student(client)
    login(client, "student", "asha@example.com", "secret123")
    assert client.get("/admin/dashboard").status_code == 302
    assert client.get("/company/dashboard").status_code == 302


def test_deactivated_student_loses_existing_session(client):
    register_student(client)
    login(client, "student", "asha@example.com", "secret123")
    assert client.get("/student/dashboard").status_code == 200

    sqlite_db = __import__("sqlite3").connect(database.DATABASE)
    sqlite_db.execute("UPDATE student SET is_active = 0")
    sqlite_db.commit()
    sqlite_db.close()

    assert client.get("/student/dashboard").status_code == 302
    # resumes are served outside the role decorators, so this relies on
    # flask-login seeing is_active == False
    assert client.get("/uploads/whatever.pdf").status_code in (302, 401)


def test_post_without_csrf_token_is_rejected(app):
    app.config["WTF_CSRF_ENABLED"] = True
    client = app.test_client()
    response = client.post("/login", data={"role": "admin", "email": "admin", "password": "admin123"})
    assert response.status_code == 400


def test_pages_render_for_each_role(client):
    drive_id = approved_company_with_drive(client)
    register_student(client)

    pages = {
        ("admin", "admin", "admin123"): [
            "/admin/dashboard", "/admin/companies", "/admin/students",
            "/admin/drives", "/admin/applications", "/admin/reports",
            f"/admin/drive/{drive_id}",
        ],
        ("company", "hr@acme.test", "secret123"): [
            "/company/dashboard", "/company/profile", "/company/create-drive",
            f"/company/drive/{drive_id}",
        ],
        ("student", "asha@example.com", "secret123"): [
            "/student/dashboard", "/student/profile", "/student/drives",
            f"/student/drive/{drive_id}", "/student/applications", "/student/history",
        ],
    }
    for (role, user, password), urls in pages.items():
        login(client, role, user, password)
        for url in urls:
            response = client.get(url)
            assert response.status_code == 200, (role, url)
            if b"<form method=\"POST\"" in response.data:
                assert b'name="csrf_token"' in response.data, url
        logout(client)
