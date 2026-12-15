import os
import sys
import tempfile

import pytest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)

# app.py creates the database on import, so point it somewhere disposable first
os.environ.setdefault("PLACEWISE_DB", os.path.join(tempfile.mkdtemp(), "import.db"))

import database  # noqa: E402
from app import app as flask_app  # noqa: E402


@pytest.fixture
def app(tmp_path, monkeypatch):
    monkeypatch.setattr(database, "DATABASE", str(tmp_path / "test.db"))
    flask_app.config.update(
        TESTING=True,
        WTF_CSRF_ENABLED=False,
        UPLOAD_FOLDER=str(tmp_path / "uploads"),
    )
    os.makedirs(flask_app.config["UPLOAD_FOLDER"], exist_ok=True)
    database.init_db()
    yield flask_app
    flask_app.config["WTF_CSRF_ENABLED"] = True


@pytest.fixture
def client(app):
    return app.test_client()


def login(client, role, email, password):
    return client.post(
        "/login",
        data={"role": role, "email": email, "password": password},
        follow_redirects=True,
    )


def register_student(client, email="asha@example.com", roll="CS101", cgpa="8.2"):
    return client.post(
        "/register/student",
        data={
            "name": "Asha",
            "email": email,
            "password": "secret123",
            "confirm_password": "secret123",
            "roll_number": roll,
            "department": "CSE",
            "year_of_study": "4",
            "cgpa": cgpa,
        },
        follow_redirects=True,
    )


def register_company(client, email="hr@acme.test"):
    return client.post(
        "/register/company",
        data={
            "company_name": "Acme",
            "email": email,
            "password": "secret123",
            "confirm_password": "secret123",
            "hr_name": "Ravi",
        },
        follow_redirects=True,
    )
