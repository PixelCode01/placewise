from flask import Blueprint, render_template, request, redirect, url_for, flash
from flask_login import login_required, current_user
from functools import wraps
from database import get_db
from routes.auth import normalize_website

admin_bp = Blueprint('admin', __name__)


def admin_required(f):
    @wraps(f)
    @login_required
    def decorated(*args, **kwargs):
        if current_user.role != 'admin':
            flash('Access denied. Admin only.', 'danger')
            return redirect(url_for('auth.login'))
        return f(*args, **kwargs)
    return decorated


@admin_bp.route('/dashboard')
@admin_required
def dashboard():
    db = get_db()
    total_students = db.execute('SELECT COUNT(*) as cnt FROM student').fetchone()['cnt']
    total_companies = db.execute('SELECT COUNT(*) as cnt FROM company').fetchone()['cnt']
    total_drives = db.execute('SELECT COUNT(*) as cnt FROM placement_drive').fetchone()['cnt']
    total_applications = db.execute('SELECT COUNT(*) as cnt FROM application').fetchone()['cnt']
    pending_companies = db.execute("SELECT COUNT(*) as cnt FROM company WHERE approval_status = 'pending'").fetchone()['cnt']
    pending_drives = db.execute("SELECT COUNT(*) as cnt FROM placement_drive WHERE status = 'pending'").fetchone()['cnt']
    approved_companies = db.execute("SELECT COUNT(*) as cnt FROM company WHERE approval_status = 'approved'").fetchone()['cnt']
    selected_students = db.execute("SELECT COUNT(*) as cnt FROM application WHERE status = 'selected'").fetchone()['cnt']

    recent_applications = db.execute('''
        SELECT a.id, s.name as student_name, pd.job_title, c.company_name, a.status, a.application_date
        FROM application a
        JOIN student s ON a.student_id = s.id
        JOIN placement_drive pd ON a.drive_id = pd.id
        JOIN company c ON pd.company_id = c.id
        ORDER BY a.application_date DESC LIMIT 10
    ''').fetchall()

    return render_template('admin/dashboard.html',
                           total_students=total_students,
                           total_companies=total_companies,
                           total_drives=total_drives,
                           total_applications=total_applications,
                           pending_companies=pending_companies,
                           pending_drives=pending_drives,
                           approved_companies=approved_companies,
                           selected_students=selected_students,
                           recent_applications=recent_applications)


# company management

@admin_bp.route('/companies')
@admin_required
def companies():
    db = get_db()
    search = request.args.get('search', '').strip()
    status_filter = request.args.get('status', '')

    query = 'SELECT * FROM company WHERE 1=1'
    params = []

    if search:
        query += ' AND (company_name LIKE ? OR email LIKE ? OR industry LIKE ? OR CAST(id AS TEXT) LIKE ?)'
        params.extend(['%' + search + '%'] * 4)
    if status_filter:
        query += ' AND approval_status = ?'
        params.append(status_filter)

    query += ' ORDER BY created_at DESC'
    companies_list = db.execute(query, params).fetchall()
    return render_template('admin/companies.html', companies=companies_list, search=search, status_filter=status_filter)


@admin_bp.route('/company/<int:company_id>/approve', methods=['POST'])
@admin_required
def approve_company(company_id):
    db = get_db()
    db.execute("UPDATE company SET approval_status = 'approved' WHERE id = ?", (company_id,))
    db.commit()
    flash('Company approved successfully.', 'success')
    return redirect(url_for('admin.companies'))


@admin_bp.route('/company/<int:company_id>/reject', methods=['POST'])
@admin_required
def reject_company(company_id):
    db = get_db()
    db.execute("UPDATE company SET approval_status = 'rejected' WHERE id = ?", (company_id,))
    db.commit()
    flash('Company rejected.', 'info')
    return redirect(url_for('admin.companies'))


@admin_bp.route('/company/<int:company_id>/blacklist', methods=['POST'])
@admin_required
def blacklist_company(company_id):
    db = get_db()
    company = db.execute('SELECT is_blacklisted FROM company WHERE id = ?', (company_id,)).fetchone()
    if company:
        new_status = 0 if company['is_blacklisted'] else 1
        db.execute('UPDATE company SET is_blacklisted = ? WHERE id = ?', (new_status, company_id))
        db.commit()
        if new_status:
            flash('Company has been blacklisted.', 'warning')
        else:
            flash('Company has been removed from blacklist.', 'success')
    return redirect(url_for('admin.companies'))


@admin_bp.route('/company/<int:company_id>/toggle-active', methods=['POST'])
@admin_required
def toggle_company_active(company_id):
    db = get_db()
    company = db.execute('SELECT is_active FROM company WHERE id = ?', (company_id,)).fetchone()
    if company:
        new_val = 0 if company['is_active'] else 1
        db.execute('UPDATE company SET is_active = ? WHERE id = ?', (new_val, company_id))
        db.commit()
        flash('Company status updated.', 'info')
    return redirect(url_for('admin.companies'))


@admin_bp.route('/company/<int:company_id>/delete', methods=['POST'])
@admin_required
def delete_company(company_id):
    db = get_db()
    # also delete related stuff
    db.execute('''
        DELETE FROM application WHERE drive_id IN
        (SELECT id FROM placement_drive WHERE company_id = ?)
    ''', (company_id,))
    db.execute('DELETE FROM placement_drive WHERE company_id = ?', (company_id,))
    db.execute('DELETE FROM company WHERE id = ?', (company_id,))
    db.commit()
    flash('Company and related data deleted.', 'info')
    return redirect(url_for('admin.companies'))


@admin_bp.route('/company/<int:company_id>')
@admin_required
def view_company(company_id):
    db = get_db()
    company = db.execute('SELECT * FROM company WHERE id = ?', (company_id,)).fetchone()
    if not company:
        flash('Company not found.', 'danger')
        return redirect(url_for('admin.companies'))
    drives = db.execute('SELECT * FROM placement_drive WHERE company_id = ? ORDER BY created_at DESC', (company_id,)).fetchall()
    return render_template('admin/view_company.html', company=company, drives=drives)


@admin_bp.route('/company/<int:company_id>/edit', methods=['GET', 'POST'])
@admin_required
def edit_company(company_id):
    db = get_db()
    company = db.execute('SELECT * FROM company WHERE id = ?', (company_id,)).fetchone()
    if not company:
        flash('Company not found.', 'danger')
        return redirect(url_for('admin.companies'))

    if request.method == 'POST':
        company_name = request.form.get('company_name', '').strip()
        email = request.form.get('email', '').strip()
        hr_name = request.form.get('hr_name', '').strip()
        hr_contact = request.form.get('hr_contact', '').strip()
        website = normalize_website(request.form.get('website', ''))
        industry = request.form.get('industry', '').strip()
        description = request.form.get('description', '').strip()
        address = request.form.get('address', '').strip()
        approval_status = request.form.get('approval_status', 'pending').strip()

        if not company_name or not email:
            flash('Company name and email are required.', 'danger')
            return render_template('admin/edit_company.html', company=company)

        existing = db.execute(
            'SELECT id FROM company WHERE email = ? AND id != ?',
            (email, company_id)
        ).fetchone()
        if existing:
            flash('Another company already uses this email.', 'danger')
            return render_template('admin/edit_company.html', company=company)

        db.execute(
            '''
            UPDATE company
            SET company_name = ?, email = ?, hr_name = ?, hr_contact = ?, website = ?,
                industry = ?, description = ?, address = ?, approval_status = ?
            WHERE id = ?
            ''',
            (company_name, email, hr_name, hr_contact, website, industry, description, address, approval_status, company_id)
        )
        db.commit()
        flash('Company updated successfully.', 'success')
        return redirect(url_for('admin.view_company', company_id=company_id))

    return render_template('admin/edit_company.html', company=company)


# student management

@admin_bp.route('/students')
@admin_required
def students():
    db = get_db()
    search = request.args.get('search', '').strip()

    query = 'SELECT * FROM student WHERE 1=1'
    params = []

    if search:
        query += ' AND (name LIKE ? OR email LIKE ? OR roll_number LIKE ? OR phone LIKE ? OR CAST(id AS TEXT) LIKE ?)'
        params.extend(['%' + search + '%'] * 5)

    query += ' ORDER BY created_at DESC'
    students_list = db.execute(query, params).fetchall()
    return render_template('admin/students.html', students=students_list, search=search)


@admin_bp.route('/student/<int:student_id>')
@admin_required
def view_student(student_id):
    db = get_db()
    student = db.execute('SELECT * FROM student WHERE id = ?', (student_id,)).fetchone()
    if not student:
        flash('Student not found.', 'danger')
        return redirect(url_for('admin.students'))
    applications = db.execute('''
        SELECT a.*, pd.job_title, c.company_name, pd.package
        FROM application a
        JOIN placement_drive pd ON a.drive_id = pd.id
        JOIN company c ON pd.company_id = c.id
        WHERE a.student_id = ?
        ORDER BY a.application_date DESC
    ''', (student_id,)).fetchall()
    return render_template('admin/view_student.html', student=student, applications=applications)


@admin_bp.route('/student/<int:student_id>/edit', methods=['GET', 'POST'])
@admin_required
def edit_student(student_id):
    db = get_db()
    student = db.execute('SELECT * FROM student WHERE id = ?', (student_id,)).fetchone()
    if not student:
        flash('Student not found.', 'danger')
        return redirect(url_for('admin.students'))

    if request.method == 'POST':
        name = request.form.get('name', '').strip()
        email = request.form.get('email', '').strip()
        roll_number = request.form.get('roll_number', '').strip()
        phone = request.form.get('phone', '').strip()
        department = request.form.get('department', '').strip()
        year = request.form.get('year_of_study', '').strip()
        cgpa = request.form.get('cgpa', '').strip()
        skills = request.form.get('skills', '').strip()
        address = request.form.get('address', '').strip()

        if not name or not email:
            flash('Student name and email are required.', 'danger')
            return render_template('admin/edit_student.html', student=student)

        email_exists = db.execute(
            'SELECT id FROM student WHERE email = ? AND id != ?',
            (email, student_id)
        ).fetchone()
        roll_exists = None
        if roll_number:
            roll_exists = db.execute(
                'SELECT id FROM student WHERE roll_number = ? AND id != ?',
                (roll_number, student_id)
            ).fetchone()
        if email_exists or roll_exists:
            flash('Student email or roll number already exists.', 'danger')
            return render_template('admin/edit_student.html', student=student)

        try:
            year_int = int(year) if year else None
        except ValueError:
            year_int = None
        try:
            cgpa_float = float(cgpa) if cgpa else None
        except ValueError:
            cgpa_float = None

        db.execute(
            '''
            UPDATE student
            SET name = ?, email = ?, roll_number = ?, phone = ?, department = ?,
                year_of_study = ?, cgpa = ?, skills = ?, address = ?
            WHERE id = ?
            ''',
            (name, email, roll_number, phone, department, year_int, cgpa_float, skills, address, student_id)
        )
        db.commit()
        flash('Student updated successfully.', 'success')
        return redirect(url_for('admin.view_student', student_id=student_id))

    return render_template('admin/edit_student.html', student=student)


@admin_bp.route('/student/<int:student_id>/blacklist', methods=['POST'])
@admin_required
def blacklist_student(student_id):
    db = get_db()
    student = db.execute('SELECT is_blacklisted FROM student WHERE id = ?', (student_id,)).fetchone()
    if student:
        new_status = 0 if student['is_blacklisted'] else 1
        db.execute('UPDATE student SET is_blacklisted = ? WHERE id = ?', (new_status, student_id))
        db.commit()
        if new_status:
            flash('Student has been blacklisted.', 'warning')
        else:
            flash('Student removed from blacklist.', 'success')
    return redirect(url_for('admin.students'))


@admin_bp.route('/student/<int:student_id>/toggle-active', methods=['POST'])
@admin_required
def toggle_student_active(student_id):
    db = get_db()
    student = db.execute('SELECT is_active FROM student WHERE id = ?', (student_id,)).fetchone()
    if student:
        new_val = 0 if student['is_active'] else 1
        db.execute('UPDATE student SET is_active = ? WHERE id = ?', (new_val, student_id))
        db.commit()
        flash('Student status updated.', 'info')
    return redirect(url_for('admin.students'))


@admin_bp.route('/student/<int:student_id>/delete', methods=['POST'])
@admin_required
def delete_student(student_id):
    db = get_db()
    db.execute('DELETE FROM application WHERE student_id = ?', (student_id,))
    db.execute('DELETE FROM student WHERE id = ?', (student_id,))
    db.commit()
    flash('Student and related data deleted.', 'info')
    return redirect(url_for('admin.students'))


# drives

@admin_bp.route('/drives')
@admin_required
def drives():
    db = get_db()
    status_filter = request.args.get('status', '')
    query = '''
        SELECT pd.*, c.company_name,
        (SELECT COUNT(*) FROM application WHERE drive_id = pd.id) as app_count
        FROM placement_drive pd
        JOIN company c ON pd.company_id = c.id
        WHERE 1=1
    '''
    params = []
    if status_filter:
        query += ' AND pd.status = ?'
        params.append(status_filter)
    query += ' ORDER BY pd.created_at DESC'
    drives_list = db.execute(query, params).fetchall()
    return render_template('admin/drives.html', drives=drives_list, status_filter=status_filter)


@admin_bp.route('/drive/<int:drive_id>/approve', methods=['POST'])
@admin_required
def approve_drive(drive_id):
    db = get_db()
    db.execute("UPDATE placement_drive SET status = 'approved' WHERE id = ?", (drive_id,))
    db.commit()
    flash('Placement drive approved.', 'success')
    return redirect(url_for('admin.drives'))


@admin_bp.route('/drive/<int:drive_id>/reject', methods=['POST'])
@admin_required
def reject_drive(drive_id):
    db = get_db()
    db.execute("UPDATE placement_drive SET status = 'rejected' WHERE id = ?", (drive_id,))
    db.commit()
    flash('Placement drive rejected.', 'info')
    return redirect(url_for('admin.drives'))


@admin_bp.route('/drive/<int:drive_id>')
@admin_required
def view_drive(drive_id):
    db = get_db()
    drive = db.execute('''
        SELECT pd.*, c.company_name
        FROM placement_drive pd
        JOIN company c ON pd.company_id = c.id
        WHERE pd.id = ?
    ''', (drive_id,)).fetchone()
    if not drive:
        flash('Drive not found.', 'danger')
        return redirect(url_for('admin.drives'))
    applications = db.execute('''
        SELECT a.*, s.name as student_name, s.email as student_email, s.roll_number, s.department, s.cgpa
        FROM application a
        JOIN student s ON a.student_id = s.id
        WHERE a.drive_id = ?
        ORDER BY a.application_date DESC
    ''', (drive_id,)).fetchall()
    return render_template('admin/view_drive.html', drive=drive, applications=applications)


# all applications

@admin_bp.route('/applications')
@admin_required
def applications():
    db = get_db()
    status_filter = request.args.get('status', '')
    query = '''
        SELECT a.*, s.name as student_name, s.roll_number, pd.job_title, c.company_name
        FROM application a
        JOIN student s ON a.student_id = s.id
        JOIN placement_drive pd ON a.drive_id = pd.id
        JOIN company c ON pd.company_id = c.id
        WHERE 1=1
    '''
    params = []
    if status_filter:
        query += ' AND a.status = ?'
        params.append(status_filter)
    query += ' ORDER BY a.application_date DESC'
    apps = db.execute(query, params).fetchall()
    return render_template('admin/applications.html', applications=apps, status_filter=status_filter)


@admin_bp.route('/companies/bulk-action', methods=['POST'])
@admin_required
def bulk_company_action():
    db = get_db()
    action = request.form.get('action')
    company_ids = request.form.getlist('company_ids')
    
    if not company_ids:
        flash('No companies selected.', 'warning')
        return redirect(url_for('admin.companies'))
        
    if action == 'approve':
        placeholders = ','.join(['?'] * len(company_ids))
        db.execute(f"UPDATE company SET approval_status = 'approved' WHERE id IN ({placeholders})", company_ids)
        db.commit()
        flash(f'Successfully approved {len(company_ids)} companies.', 'success')
    elif action == 'reject':
        placeholders = ','.join(['?'] * len(company_ids))
        db.execute(f"UPDATE company SET approval_status = 'rejected' WHERE id IN ({placeholders})", company_ids)
        db.commit()
        flash(f'Successfully rejected {len(company_ids)} companies.', 'info')
        
    return redirect(url_for('admin.companies'))


@admin_bp.route('/reports')
@admin_required
def reports():
    db = get_db()
    
    # Placed Students
    placed_students = db.execute('''
        SELECT s.name, s.roll_number, s.department, pd.job_title, pd.package, c.company_name
        FROM application a
        JOIN student s ON a.student_id = s.id
        JOIN placement_drive pd ON a.drive_id = pd.id
        JOIN company c ON pd.company_id = c.id
        WHERE a.status = 'selected'
        ORDER BY s.department, s.name
    ''').fetchall()
    
    # Selection by Department
    dept_stats = db.execute('''
        SELECT s.department, COUNT(a.id) as selected_count
        FROM application a
        JOIN student s ON a.student_id = s.id
        WHERE a.status = 'selected'
        GROUP BY s.department
        ORDER BY selected_count DESC
    ''').fetchall()
    
    return render_template('admin/reports.html', placed=placed_students, dept_stats=dept_stats)

@admin_bp.route('/change-password', methods=['POST'])
@admin_required
def change_password():
    from werkzeug.security import generate_password_hash
    db = get_db()
    new_password = request.form.get('new_password')
    if new_password:
        hashed = generate_password_hash(new_password)
        db.execute('UPDATE admin SET password = ? WHERE id = ?', (hashed, current_user.id))
        db.commit()
        flash('Password changed successfully', 'success')
    else:
        flash('Password cannot be empty', 'danger')
    return redirect(url_for('admin.dashboard'))
