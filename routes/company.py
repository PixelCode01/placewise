from flask import Blueprint, render_template, request, redirect, url_for, flash
from flask_login import login_required, current_user
from functools import wraps
from database import get_db
from routes.auth import normalize_website

company_bp = Blueprint('company', __name__)


def company_required(f):
    @wraps(f)
    @login_required
    def decorated(*args, **kwargs):
        if current_user.role != 'company':
            flash('Access denied.', 'danger')
            return redirect(url_for('auth.login'))
        db = get_db()
        company = db.execute(
            'SELECT approval_status, is_active, is_blacklisted FROM company WHERE id = ?',
            (current_user.id,)
        ).fetchone()
        if not company:
            flash('Company account not found.', 'danger')
            return redirect(url_for('auth.logout'))
        if company['is_blacklisted']:
            flash('Your account has been blacklisted. Contact admin.', 'danger')
            return redirect(url_for('auth.logout'))
        if not company['is_active']:
            flash('Your account is deactivated. Contact admin.', 'danger')
            return redirect(url_for('auth.logout'))
        if company['approval_status'] != 'approved':
            flash('Your company account is not approved for access.', 'warning')
            return redirect(url_for('auth.logout'))
        return f(*args, **kwargs)
    return decorated


@company_bp.route('/dashboard')
@company_required
def dashboard():
    db = get_db()
    company = db.execute('SELECT * FROM company WHERE id = ?', (current_user.id,)).fetchone()
    drives = db.execute('''
        SELECT pd.*,
        (SELECT COUNT(*) FROM application WHERE drive_id = pd.id) as applicant_count
        FROM placement_drive pd
        WHERE pd.company_id = ?
        ORDER BY pd.created_at DESC
    ''', (current_user.id,)).fetchall()

    total_drives = len(drives)
    total_applicants = sum(d['applicant_count'] for d in drives)
    active_drives = sum(1 for d in drives if d['status'] == 'approved')

    return render_template('company/dashboard.html',
                           company=company,
                           drives=drives,
                           total_drives=total_drives,
                           total_applicants=total_applicants,
                           active_drives=active_drives)


@company_bp.route('/profile', methods=['GET', 'POST'])
@company_required
def profile():
    db = get_db()
    if request.method == 'POST':
        company_name = request.form.get('company_name', '').strip()
        hr_name = request.form.get('hr_name', '').strip()
        hr_contact = request.form.get('hr_contact', '').strip()
        website = normalize_website(request.form.get('website', ''))
        industry = request.form.get('industry', '').strip()
        description = request.form.get('description', '').strip()
        address = request.form.get('address', '').strip()

        if not company_name:
            flash('Company name cannot be empty.', 'danger')
        else:
            db.execute('''
                UPDATE company SET company_name=?, hr_name=?, hr_contact=?, website=?,
                industry=?, description=?, address=? WHERE id=?
            ''', (company_name, hr_name, hr_contact, website, industry, description, address, current_user.id))
            db.commit()
            flash('Profile updated.', 'success')
            return redirect(url_for('company.profile'))

    company = db.execute('SELECT * FROM company WHERE id = ?', (current_user.id,)).fetchone()
    return render_template('company/profile.html', company=company)


@company_bp.route('/create-drive', methods=['GET', 'POST'])
@company_required
def create_drive():
    db = get_db()
    # cant create drive unless approved
    company = db.execute('SELECT approval_status FROM company WHERE id = ?', (current_user.id,)).fetchone()
    if company['approval_status'] != 'approved':
        flash('Your company needs to be approved by admin before creating drives.', 'warning')
        return redirect(url_for('company.dashboard'))

    if request.method == 'POST':
        job_title = request.form.get('job_title', '').strip()
        job_description = request.form.get('job_description', '').strip()
        required_skills = request.form.get('required_skills', '').strip()
        experience_required = request.form.get('experience_required', '').strip()
        package = request.form.get('package', '').strip()
        location = request.form.get('location', '').strip()
        job_type = request.form.get('job_type', 'Full-time').strip()
        eligibility_criteria = request.form.get('eligibility_criteria', '').strip()
        min_cgpa = request.form.get('min_cgpa', '0')
        eligible_departments = request.form.get('eligible_departments', '').strip()
        deadline = request.form.get('application_deadline', '').strip()
        drive_date = request.form.get('drive_date', '').strip()
        max_positions = request.form.get('max_positions', '1')

        if not job_title:
            flash('Job title is required.', 'danger')
            return render_template('company/create_drive.html')

        try:
            min_cgpa_val = float(min_cgpa) if min_cgpa else 0.0
        except ValueError:
            min_cgpa_val = 0.0

        try:
            max_pos = int(max_positions) if max_positions else 1
        except ValueError:
            max_pos = 1

        db.execute('''
            INSERT INTO placement_drive
            (company_id, job_title, job_description, required_skills, experience_required, package, location, job_type,
             eligibility_criteria, min_cgpa, eligible_departments, application_deadline,
             drive_date, max_positions, status)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, 'pending')
        ''', (current_user.id, job_title, job_description, required_skills, experience_required, package, location, job_type,
              eligibility_criteria, min_cgpa_val, eligible_departments, deadline, drive_date, max_pos))
        db.commit()

        flash('Placement drive created and sent for admin approval.', 'success')
        return redirect(url_for('company.dashboard'))

    return render_template('company/create_drive.html')


@company_bp.route('/drive/<int:drive_id>/edit', methods=['GET', 'POST'])
@company_required
def edit_drive(drive_id):
    db = get_db()
    drive = db.execute('SELECT * FROM placement_drive WHERE id = ? AND company_id = ?',
                       (drive_id, current_user.id)).fetchone()
    if not drive:
        flash('Drive not found.', 'danger')
        return redirect(url_for('company.dashboard'))

    if request.method == 'POST':
        job_title = request.form.get('job_title', '').strip()
        job_description = request.form.get('job_description', '').strip()
        required_skills = request.form.get('required_skills', '').strip()
        experience_required = request.form.get('experience_required', '').strip()
        package = request.form.get('package', '').strip()
        location = request.form.get('location', '').strip()
        job_type = request.form.get('job_type', 'Full-time').strip()
        eligibility_criteria = request.form.get('eligibility_criteria', '').strip()
        min_cgpa = request.form.get('min_cgpa', '0')
        eligible_departments = request.form.get('eligible_departments', '').strip()
        deadline = request.form.get('application_deadline', '').strip()
        drive_date = request.form.get('drive_date', '').strip()
        max_positions = request.form.get('max_positions', '1')

        try:
            min_cgpa_val = float(min_cgpa) if min_cgpa else 0.0
        except ValueError:
            min_cgpa_val = 0.0
        try:
            max_pos = int(max_positions) if max_positions else 1
        except ValueError:
            max_pos = 1

        db.execute('''
            UPDATE placement_drive SET job_title=?, job_description=?, required_skills=?, experience_required=?, package=?, location=?,
            job_type=?, eligibility_criteria=?, min_cgpa=?, eligible_departments=?,
            application_deadline=?, drive_date=?, max_positions=?, status='pending' WHERE id=? AND company_id=?
        ''', (job_title, job_description, required_skills, experience_required, package, location, job_type,
              eligibility_criteria, min_cgpa_val, eligible_departments, deadline, drive_date, max_pos,
              drive_id, current_user.id))
        db.commit()
        flash('Drive updated and sent for admin review.', 'success')
        return redirect(url_for('company.view_drive', drive_id=drive_id))

    return render_template('company/edit_drive.html', drive=drive)


@company_bp.route('/drive/<int:drive_id>/delete', methods=['POST'])
@company_required
def delete_drive(drive_id):
    db = get_db()
    db.execute('DELETE FROM application WHERE drive_id = ?', (drive_id,))
    db.execute('DELETE FROM placement_drive WHERE id = ? AND company_id = ?', (drive_id, current_user.id))
    db.commit()
    flash('Drive deleted.', 'info')
    return redirect(url_for('company.dashboard'))


@company_bp.route('/drive/<int:drive_id>/close', methods=['POST'])
@company_required
def close_drive(drive_id):
    db = get_db()
    db.execute("UPDATE placement_drive SET status = 'closed' WHERE id = ? AND company_id = ?",
               (drive_id, current_user.id))
    db.commit()
    flash('Drive closed.', 'info')
    return redirect(url_for('company.dashboard'))


@company_bp.route('/drive/<int:drive_id>')
@company_required
def view_drive(drive_id):
    db = get_db()
    drive = db.execute('SELECT * FROM placement_drive WHERE id = ? AND company_id = ?',
                       (drive_id, current_user.id)).fetchone()
    if not drive:
        flash('Drive not found.', 'danger')
        return redirect(url_for('company.dashboard'))

    applications = db.execute('''
        SELECT a.*, s.name as student_name, s.email as student_email,
               s.roll_number, s.department, s.cgpa, s.phone, s.resume_path
        FROM application a
        JOIN student s ON a.student_id = s.id
        WHERE a.drive_id = ?
        ORDER BY a.application_date DESC
    ''', (drive_id,)).fetchall()

    return render_template('company/view_drive.html', drive=drive, applications=applications)


@company_bp.route('/application/<int:app_id>/update-status', methods=['POST'])
@company_required
def update_application_status(app_id):
    db = get_db()
    new_status = request.form.get('status', '')
    if new_status not in ('shortlisted', 'selected', 'rejected'):
        flash('Invalid status.', 'danger')
        return redirect(url_for('company.dashboard'))

    # verify this is our application
    app_row = db.execute('''
        SELECT a.drive_id, a.student_id, a.status as current_status, pd.job_title, c.company_name, pd.status as drive_status
        FROM application a
        JOIN placement_drive pd ON a.drive_id = pd.id
        JOIN company c ON pd.company_id = c.id
        WHERE a.id = ? AND pd.company_id = ?
    ''', (app_id, current_user.id)).fetchone()

    if not app_row:
        flash('Application not found.', 'danger')
        return redirect(url_for('company.dashboard'))
    if app_row['drive_status'] != 'approved':
        flash('You can update applications only for approved drives.', 'warning')
        return redirect(url_for('company.view_drive', drive_id=app_row['drive_id']))
    if app_row['current_status'] == new_status:
        flash('Application already has this status.', 'info')
        return redirect(url_for('company.view_drive', drive_id=app_row['drive_id']))

    db.execute('UPDATE application SET status = ? WHERE id = ?', (new_status, app_id))
    db.execute(
        '''
        INSERT INTO notification (user_id, user_role, title, message, link)
        VALUES (?, 'student', ?, ?, ?)
        ''',
        (
            app_row['student_id'],
            'Application update',
            f"{app_row['company_name']} updated your application for {app_row['job_title']} to {new_status}.",
            url_for('student.applications')
        )
    )
    db.commit()
    flash(f'Application status updated to {new_status}.', 'success')
    return redirect(url_for('company.view_drive', drive_id=app_row['drive_id']))
