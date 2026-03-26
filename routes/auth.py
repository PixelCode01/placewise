import os
import re
from flask import Blueprint, render_template, request, redirect, url_for, flash, current_app
from flask_login import login_user, logout_user, login_required, current_user
from werkzeug.security import generate_password_hash, check_password_hash
from werkzeug.utils import secure_filename
from database import get_db

auth_bp = Blueprint('auth', __name__)
ALLOWED_EXTENSIONS = {'pdf', 'doc', 'docx'}


def allowed_file(filename):
    return '.' in filename and filename.rsplit('.', 1)[1].lower() in ALLOWED_EXTENSIONS


def normalize_website(url):
    url = (url or '').strip()
    if url and not re.match(r'^[a-zA-Z][a-zA-Z0-9+.-]*://', url):
        url = 'https://' + url
    return url


@auth_bp.route('/login', methods=['GET', 'POST'])
def login():
    if current_user.is_authenticated:
        return _redirect_dashboard(current_user.role)

    if request.method == 'POST':
        role = request.form.get('role', '')
        email = request.form.get('email', '').strip()
        password = request.form.get('password', '')

        if not email or not password or not role:
            flash('All fields are required.', 'danger')
            return render_template('auth/login.html')

        # print(f"login attempt: {email} as {role}")  # debugging
        db = get_db()

        if role == 'admin':
            user_row = db.execute(
                'SELECT * FROM admin WHERE username = ? OR email = ?',
                (email, email)
            ).fetchone()
            if user_row and check_password_hash(user_row['password'], password):
                from app import User
                u = User(user_row['id'], user_row['username'], 'admin', bool(user_row['is_active']))
                login_user(u)
                flash('Welcome back, Admin!', 'success')
                return redirect(url_for('admin.dashboard'))
            else:
                flash('Invalid admin credentials.', 'danger')

        elif role == 'company':
            user_row = db.execute(
                'SELECT * FROM company WHERE email = ?', (email,)
            ).fetchone()
            if user_row and check_password_hash(user_row['password'], password):
                if user_row['approval_status'] != 'approved':
                    flash('Your registration is still pending admin approval.', 'warning')
                    return render_template('auth/login.html')
                if user_row['is_blacklisted']:
                    flash('Your account has been blacklisted. Contact admin.', 'danger')
                    return render_template('auth/login.html')
                if not user_row['is_active']:
                    flash('Your account is deactivated. Contact admin.', 'danger')
                    return render_template('auth/login.html')
                from app import User
                u = User(user_row['id'], user_row['company_name'], 'company', True)
                login_user(u)
                flash('Logged in successfully.', 'success')
                return redirect(url_for('company.dashboard'))
            else:
                flash('Invalid email or password.', 'danger')

        elif role == 'student':
            user_row = db.execute(
                'SELECT * FROM student WHERE email = ?', (email,)
            ).fetchone()
            if user_row and check_password_hash(user_row['password'], password):
                if user_row['is_blacklisted']:
                    flash('Your account has been blacklisted. Contact admin.', 'danger')
                    return render_template('auth/login.html')
                if not user_row['is_active']:
                    flash('Your account is deactivated. Contact admin.', 'danger')
                    return render_template('auth/login.html')
                from app import User
                u = User(user_row['id'], user_row['name'], 'student', True)
                login_user(u)
                flash('Logged in successfully.', 'success')
                return redirect(url_for('student.dashboard'))
            else:
                flash('Invalid email or password.', 'danger')
        else:
            flash('Please select a valid role.', 'danger')

    return render_template('auth/login.html')


@auth_bp.route('/register/student', methods=['GET', 'POST'])
def register_student():
    if current_user.is_authenticated:
        return _redirect_dashboard(current_user.role)

    if request.method == 'POST':
        name = request.form.get('name', '').strip()
        email = request.form.get('email', '').strip()
        password = request.form.get('password', '')
        confirm = request.form.get('confirm_password', '')
        roll_number = request.form.get('roll_number', '').strip()
        phone = request.form.get('phone', '').strip()
        department = request.form.get('department', '').strip()
        year = request.form.get('year_of_study', '')
        cgpa = request.form.get('cgpa', '')
        resume_path = None

        errors = []
        if not name:
            errors.append('Name is required.')
        if not email or not re.match(r'^[^@]+@[^@]+\.[^@]+$', email):
            errors.append('Valid email is required.')
        if len(password) < 6:
            errors.append('Password must be at least 6 characters.')
        if password != confirm:
            errors.append('Passwords do not match.')
        if not roll_number:
            errors.append('Roll number is required.')

        if errors:
            for e in errors:
                flash(e, 'danger')
            return render_template('auth/register_student.html')

        db = get_db()
        existing = db.execute('SELECT id FROM student WHERE email = ? OR roll_number = ?',
                              (email, roll_number)).fetchone()
        if existing:
            flash('A student with this email or roll number already exists.', 'danger')
            return render_template('auth/register_student.html')

        hashed_pw = generate_password_hash(password)
        try:
            year_int = int(year) if year else None
        except ValueError:
            year_int = None
        try:
            cgpa_float = float(cgpa) if cgpa else None
        except ValueError:
            cgpa_float = None

        if 'resume' in request.files:
            file = request.files['resume']
            if file and file.filename:
                if not allowed_file(file.filename):
                    flash('Resume must be a PDF, DOC, or DOCX file.', 'danger')
                    return render_template('auth/register_student.html')
                filename = secure_filename(f"{roll_number or email}_resume_{file.filename}")
                filepath = os.path.join(current_app.config['UPLOAD_FOLDER'], filename)
                file.save(filepath)
                resume_path = filename

        db.execute('''
            INSERT INTO student (name, email, password, roll_number, phone, department, year_of_study, cgpa, resume_path)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
        ''', (name, email, hashed_pw, roll_number, phone, department, year_int, cgpa_float, resume_path))
        db.commit()

        flash('Registration successful! You can now log in.', 'success')
        return redirect(url_for('auth.login'))

    return render_template('auth/register_student.html')


@auth_bp.route('/register/company', methods=['GET', 'POST'])
def register_company():
    if current_user.is_authenticated:
        return _redirect_dashboard(current_user.role)

    if request.method == 'POST':
        company_name = request.form.get('company_name', '').strip()
        email = request.form.get('email', '').strip()
        password = request.form.get('password', '')
        confirm = request.form.get('confirm_password', '')
        hr_name = request.form.get('hr_name', '').strip()
        hr_contact = request.form.get('hr_contact', '').strip()
        website = normalize_website(request.form.get('website', ''))
        industry = request.form.get('industry', '').strip()
        description = request.form.get('description', '').strip()
        address = request.form.get('address', '').strip()

        errors = []
        if not company_name:
            errors.append('Company name is required.')
        if not email or not re.match(r'^[^@]+@[^@]+\.[^@]+$', email):
            errors.append('Valid email is required.')
        if len(password) < 6:
            errors.append('Password must be at least 6 characters.')
        if password != confirm:
            errors.append('Passwords do not match.')

        if errors:
            for e in errors:
                flash(e, 'danger')
            return render_template('auth/register_company.html')

        db = get_db()
        existing = db.execute('SELECT id FROM company WHERE email = ?', (email,)).fetchone()
        if existing:
            flash('A company with this email already exists.', 'danger')
            return render_template('auth/register_company.html')

        hashed_pw = generate_password_hash(password)
        db.execute('''
            INSERT INTO company (company_name, email, password, hr_name, hr_contact, website, industry, description, address)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
        ''', (company_name, email, hashed_pw, hr_name, hr_contact, website, industry, description, address))
        db.commit()

        flash('Registration submitted! Please wait for admin approval before logging in.', 'info')
        return redirect(url_for('auth.login'))

    return render_template('auth/register_company.html')


@auth_bp.route('/logout')
@login_required
def logout():
    logout_user()
    flash('You have been logged out.', 'info')
    return redirect(url_for('auth.login'))


def _redirect_dashboard(role):
    if role == 'admin':
        return redirect(url_for('admin.dashboard'))
    elif role == 'company':
        return redirect(url_for('company.dashboard'))
    elif role == 'student':
        return redirect(url_for('student.dashboard'))
    return redirect(url_for('auth.login'))
