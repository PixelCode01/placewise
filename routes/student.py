import os
from flask import Blueprint, render_template, request, redirect, url_for, flash, current_app
from flask_login import login_required, current_user
from functools import wraps
from werkzeug.utils import secure_filename
from database import get_db

student_bp = Blueprint('student', __name__)

ALLOWED_EXTENSIONS = {'pdf', 'doc', 'docx'}


def allowed_file(filename):
    return '.' in filename and filename.rsplit('.', 1)[1].lower() in ALLOWED_EXTENSIONS


def student_required(f):
    @wraps(f)
    @login_required
    def decorated(*args, **kwargs):
        if current_user.role != 'student':
            flash('Access denied.', 'danger')
            return redirect(url_for('auth.login'))
        db = get_db()
        student = db.execute(
            'SELECT is_active, is_blacklisted FROM student WHERE id = ?',
            (current_user.id,)
        ).fetchone()
        if not student:
            flash('Student account not found.', 'danger')
            return redirect(url_for('auth.logout'))
        if student['is_blacklisted']:
            flash('Your account has been blacklisted. Contact admin.', 'danger')
            return redirect(url_for('auth.logout'))
        if not student['is_active']:
            flash('Your account is deactivated. Contact admin.', 'danger')
            return redirect(url_for('auth.logout'))
        return f(*args, **kwargs)
    return decorated


@student_bp.route('/dashboard')
@student_required
def dashboard():
    db = get_db()
    student = db.execute('SELECT * FROM student WHERE id = ?', (current_user.id,)).fetchone()

    # open drives
    approved_drives = db.execute('''
        SELECT pd.*, c.company_name,
        (SELECT COUNT(*) FROM application WHERE drive_id = pd.id) as app_count
        FROM placement_drive pd
        JOIN company c ON pd.company_id = c.id
        WHERE pd.status = 'approved'
          AND c.approval_status = 'approved'
          AND c.is_active = 1
          AND c.is_blacklisted = 0
        ORDER BY pd.created_at DESC
    ''').fetchall()

    # my applications
    my_applications = db.execute('''
        SELECT a.*, pd.job_title, c.company_name, pd.package, pd.location, pd.status as drive_status
        FROM application a
        JOIN placement_drive pd ON a.drive_id = pd.id
        JOIN company c ON pd.company_id = c.id
        WHERE a.student_id = ?
        ORDER BY a.application_date DESC
    ''', (current_user.id,)).fetchall()

    applied_drive_ids = [a['drive_id'] for a in my_applications]

    total_applied = len(my_applications)
    shortlisted = sum(1 for a in my_applications if a['status'] == 'shortlisted')
    selected = sum(1 for a in my_applications if a['status'] == 'selected')
    notifications = db.execute(
        '''
        SELECT id, title, message, is_read, link, created_at
        FROM notification
        WHERE user_id = ? AND user_role = 'student'
        ORDER BY created_at DESC
        LIMIT 5
        ''',
        (current_user.id,)
    ).fetchall()

    return render_template('student/dashboard.html',
                           student=student,
                           drives=approved_drives,
                           applications=my_applications,
                           applied_drive_ids=applied_drive_ids,
                           total_applied=total_applied,
                           shortlisted=shortlisted,
                           selected=selected,
                           notifications=notifications)


@student_bp.route('/profile', methods=['GET', 'POST'])
@student_required
def profile():
    db = get_db()
    if request.method == 'POST':
        name = request.form.get('name', '').strip()
        phone = request.form.get('phone', '').strip()
        department = request.form.get('department', '').strip()
        year = request.form.get('year_of_study', '')
        cgpa = request.form.get('cgpa', '')
        skills = request.form.get('skills', '').strip()
        address = request.form.get('address', '').strip()

        try:
            year_int = int(year) if year else None
        except ValueError:
            year_int = None
        try:
            cgpa_float = float(cgpa) if cgpa else None
        except ValueError:
            cgpa_float = None

        # resume upload
        resume_path = None
        if 'resume' in request.files:
            file = request.files['resume']
            if file and file.filename and allowed_file(file.filename):
                filename = secure_filename(f"resume_{current_user.id}_{file.filename}")
                filepath = os.path.join(current_app.config['UPLOAD_FOLDER'], filename)
                file.save(filepath)
                resume_path = filename

        if resume_path:
            db.execute('''
                UPDATE student SET name=?, phone=?, department=?, year_of_study=?,
                cgpa=?, skills=?, address=?, resume_path=? WHERE id=?
            ''', (name, phone, department, year_int, cgpa_float, skills, address, resume_path, current_user.id))
        else:
            db.execute('''
                UPDATE student SET name=?, phone=?, department=?, year_of_study=?,
                cgpa=?, skills=?, address=? WHERE id=?
            ''', (name, phone, department, year_int, cgpa_float, skills, address, current_user.id))

        db.commit()
        flash('Profile updated.', 'success')
        return redirect(url_for('student.profile'))

    student = db.execute('SELECT * FROM student WHERE id = ?', (current_user.id,)).fetchone()
    return render_template('student/profile.html', student=student)


@student_bp.route('/drives')
@student_required
def drives():
    db = get_db()
    search = request.args.get('search', '').strip()
    job_type = request.args.get('job_type', '').strip()
    sort_by = request.args.get('sort', '').strip()

    query = '''
        SELECT pd.*, c.company_name,
        (SELECT COUNT(*) FROM application WHERE drive_id = pd.id) as app_count
        FROM placement_drive pd
        JOIN company c ON pd.company_id = c.id
        WHERE pd.status = 'approved'
          AND c.approval_status = 'approved'
          AND c.is_active = 1
          AND c.is_blacklisted = 0
    '''
    params = []
    
    if search:
        query += ' AND (pd.job_title LIKE ? OR c.company_name LIKE ? OR pd.location LIKE ? OR pd.required_skills LIKE ?)'
        params.extend(['%' + search + '%'] * 4)
        
    if job_type:
        query += ' AND pd.job_type = ?'
        params.append(job_type)
        
    if sort_by == 'cgpa_asc':
        query += ' ORDER BY pd.min_cgpa ASC'
    elif sort_by == 'deadline_asc':
        query += ' ORDER BY pd.application_deadline ASC'
    elif sort_by == 'package_desc':
        query += ' ORDER BY CAST(pd.package AS REAL) DESC'
    else:
        query += ' ORDER BY pd.created_at DESC'

    drives_list = db.execute(query, params).fetchall()

    # already applied drives
    applied = db.execute('SELECT drive_id FROM application WHERE student_id = ?',
                         (current_user.id,)).fetchall()
    applied_ids = [r['drive_id'] for r in applied]

    return render_template('student/drives.html', drives=drives_list, applied_ids=applied_ids, 
                           search=search, job_type=job_type, sort=sort_by)


@student_bp.route('/drive/<int:drive_id>')
@student_required
def view_drive(drive_id):
    db = get_db()
    drive = db.execute('''
        SELECT pd.*, c.company_name, c.website, c.industry
        FROM placement_drive pd
        JOIN company c ON pd.company_id = c.id
        WHERE pd.id = ? AND pd.status = 'approved'
          AND c.approval_status = 'approved'
          AND c.is_active = 1
          AND c.is_blacklisted = 0
    ''', (drive_id,)).fetchone()

    if not drive:
        flash('Drive not found or not yet approved.', 'danger')
        return redirect(url_for('student.drives'))

    # already applied?
    existing = db.execute('SELECT id FROM application WHERE student_id = ? AND drive_id = ?',
                          (current_user.id, drive_id)).fetchone()
    has_applied = existing is not None

    return render_template('student/view_drive.html', drive=drive, has_applied=has_applied)


@student_bp.route('/drive/<int:drive_id>/apply', methods=['POST'])
@student_required
def apply_drive(drive_id):
    db = get_db()

    # check drive is open
    drive = db.execute(
        '''
        SELECT pd.*
        FROM placement_drive pd
        JOIN company c ON pd.company_id = c.id
        WHERE pd.id = ?
          AND pd.status = 'approved'
          AND c.approval_status = 'approved'
          AND c.is_active = 1
          AND c.is_blacklisted = 0
        ''',
        (drive_id,)
    ).fetchone()
    if not drive:
        flash('This drive is not available for applications.', 'danger')
        return redirect(url_for('student.drives'))

    # no double applying
    existing = db.execute('SELECT id FROM application WHERE student_id = ? AND drive_id = ?',
                          (current_user.id, drive_id)).fetchone()
    if existing:
        flash('You have already applied for this drive.', 'warning')
        return redirect(url_for('student.drives'))

    # cgpa check
    student = db.execute('SELECT department, cgpa FROM student WHERE id = ?', (current_user.id,)).fetchone()
    if drive['min_cgpa']:
        if student['cgpa'] is None:
            flash("Please update your profile with your CGPA before applying.", 'danger')
            return redirect(url_for('student.view_drive', drive_id=drive_id))
        elif student['cgpa'] < float(drive['min_cgpa']):
            flash(f"You do not meet the minimum CGPA requirement of {drive['min_cgpa']}.", 'danger')
            return redirect(url_for('student.view_drive', drive_id=drive_id))

    # deadline check
    from datetime import datetime
    if drive['application_deadline']:
        try:
            deadline = datetime.strptime(drive['application_deadline'], "%Y-%m-%d").date()
            if datetime.now().date() > deadline:
                flash("The deadline for this placement drive has passed.", 'danger')
                return redirect(url_for('student.view_drive', drive_id=drive_id))
        except ValueError:
            flash("Invalid deadline format in drive. Contact admin.", 'danger')
            return redirect(url_for('student.view_drive', drive_id=drive_id))

    # department check
    if drive['eligible_departments']:
        if not student['department']:
            flash("Please update your department in profile before applying.", 'danger')
            return redirect(url_for('student.view_drive', drive_id=drive_id))
        allowed_deps = [d.strip().lower() for d in drive['eligible_departments'].split(',')]
        if student['department'].lower() not in allowed_deps and 'any' not in allowed_deps and 'all' not in allowed_deps:
            flash(f"Your department ({student['department']}) is not eligible for this drive.", 'danger')
            return redirect(url_for('student.view_drive', drive_id=drive_id))

    db.execute('''
        INSERT INTO application (student_id, drive_id, status)
        VALUES (?, ?, 'applied')
    ''', (current_user.id, drive_id))
    db.commit()
    flash('Application submitted successfully!', 'success')
    return redirect(url_for('student.applications'))


@student_bp.route('/applications')
@student_required
def applications():
    db = get_db()
    db.execute(
        "UPDATE notification SET is_read = 1 WHERE user_id = ? AND user_role = 'student'",
        (current_user.id,)
    )
    db.commit()
    apps = db.execute('''
        SELECT a.*, pd.job_title, pd.package, pd.location, pd.job_type,
               c.company_name, pd.status as drive_status
        FROM application a
        JOIN placement_drive pd ON a.drive_id = pd.id
        JOIN company c ON pd.company_id = c.id
        WHERE a.student_id = ?
        ORDER BY a.application_date DESC
    ''', (current_user.id,)).fetchall()
    return render_template('student/applications.html', applications=apps)


@student_bp.route('/history')
@student_required
def history():
    db = get_db()
    history_rows = db.execute('''
        SELECT a.status, a.application_date, pd.job_title, pd.package, pd.drive_date,
               pd.status as drive_status, c.company_name
        FROM application a
        JOIN placement_drive pd ON a.drive_id = pd.id
        JOIN company c ON pd.company_id = c.id
        WHERE a.student_id = ?
        ORDER BY a.application_date DESC
    ''', (current_user.id,)).fetchall()
    return render_template('student/history.html', history=history_rows)
