"""Fill an empty database with sample companies, drives, students and applications.

    python seed_demo.py

Every demo account uses the password "demo123". Run it against a fresh
database; it refuses to touch one that already has students in it.
"""
import random
import sqlite3
from datetime import date, timedelta

from werkzeug.security import generate_password_hash

from database import DATABASE, init_db

PASSWORD = generate_password_hash("demo123")

COMPANIES = [
    ("Northwind Analytics", "hr@northwind.test", "Data & Analytics", "Bengaluru"),
    ("Bluepeak Systems", "careers@bluepeak.test", "Cloud Infrastructure", "Hyderabad"),
    ("Kestrel Fintech", "talent@kestrel.test", "Financial Services", "Mumbai"),
    ("Orbit Mobility", "jobs@orbit.test", "Automotive Software", "Pune"),
]

# company index, title, package, min cgpa, departments, skills, status
DRIVES = [
    (0, "Data Analyst", "8 LPA", 7.0, "CSE, IT, ECE", "SQL, Python, Power BI", "approved"),
    (0, "ML Engineer Intern", "45k/month", 8.0, "CSE, IT", "Python, scikit-learn, pandas", "approved"),
    (1, "Associate Cloud Engineer", "10 LPA", 7.5, "CSE, IT", "Linux, AWS, Docker", "approved"),
    (2, "Backend Developer", "12 LPA", 7.0, "CSE, IT", "Java, Spring Boot, PostgreSQL", "approved"),
    (2, "Risk Analyst", "9 LPA", 6.5, "CSE, IT, ME, ECE", "Excel, statistics", "pending"),
    (3, "Embedded Software Trainee", "7 LPA", 6.5, "ECE, EEE", "C, RTOS, CAN", "approved"),
]

FIRST = ["Aarav", "Diya", "Kabir", "Meera", "Rohan", "Isha", "Vikram", "Ananya",
         "Arjun", "Sneha", "Nikhil", "Priya", "Farhan", "Neha", "Siddharth", "Tara"]
LAST = ["Sharma", "Iyer", "Reddy", "Nair", "Gupta", "Khan", "Das", "Menon"]
DEPARTMENTS = ["CSE", "IT", "ECE", "EEE", "ME"]


def main():
    init_db()
    db = sqlite3.connect(DATABASE)
    db.execute("PRAGMA foreign_keys = ON")

    if db.execute("SELECT COUNT(*) FROM student").fetchone()[0]:
        print("Database already has students, not seeding.")
        return

    rng = random.Random(7)
    today = date.today()

    company_ids = []
    for name, email, industry, city in COMPANIES:
        cur = db.execute(
            """INSERT INTO company (company_name, email, password, hr_name, industry, address,
                                    website, approval_status)
               VALUES (?, ?, ?, ?, ?, ?, ?, 'approved')""",
            (name, email, PASSWORD, "Hiring Team", industry, city,
             f"https://{email.split('@')[1]}"),
        )
        company_ids.append(cur.lastrowid)
    db.execute(
        """INSERT INTO company (company_name, email, password, industry, approval_status)
           VALUES ('Lumen Retail', 'hr@lumen.test', ?, 'E-commerce', 'pending')""",
        (PASSWORD,),
    )

    drive_ids = []
    for i, (c, title, package, cgpa, depts, skills, status) in enumerate(DRIVES):
        cur = db.execute(
            """INSERT INTO placement_drive (company_id, job_title, job_description, required_skills,
                   package, location, min_cgpa, eligible_departments, application_deadline,
                   drive_date, max_positions, status)
               VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)""",
            (company_ids[c], title, f"{title} role at {COMPANIES[c][0]}.", skills, package,
             COMPANIES[c][3], cgpa, depts, (today + timedelta(days=10 + i * 3)).isoformat(),
             (today + timedelta(days=20 + i * 3)).isoformat(), rng.randint(2, 6), status),
        )
        drive_ids.append((cur.lastrowid, cgpa, status))

    student_ids = []
    for n in range(16):
        name = f"{FIRST[n]} {LAST[n % len(LAST)]}"
        dept = DEPARTMENTS[n % len(DEPARTMENTS)]
        cgpa = round(rng.uniform(6.2, 9.6), 2)
        cur = db.execute(
            """INSERT INTO student (name, email, password, roll_number, department,
                                    year_of_study, cgpa, skills)
               VALUES (?, ?, ?, ?, ?, 4, ?, ?)""",
            (name, f"{FIRST[n].lower()}@student.test", PASSWORD, f"21{dept}{100 + n}",
             dept, cgpa, "Python, SQL"),
        )
        student_ids.append((cur.lastrowid, cgpa))

    statuses = ["applied", "applied", "shortlisted", "selected", "rejected"]
    for sid, cgpa in student_ids:
        open_drives = [d for d in drive_ids if d[2] == "approved" and cgpa >= d[1]]
        for drive_id, _, _ in rng.sample(open_drives, k=min(len(open_drives), rng.randint(1, 3))):
            db.execute(
                "INSERT INTO application (student_id, drive_id, status) VALUES (?, ?, ?)",
                (sid, drive_id, rng.choice(statuses)),
            )

    db.commit()
    db.close()
    print(f"Seeded {len(COMPANIES) + 1} companies, {len(DRIVES)} drives, {len(student_ids)} students.")
    print("Log in as admin/admin123, hr@northwind.test/demo123 or aarav@student.test/demo123.")


if __name__ == "__main__":
    main()
