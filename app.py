import os
from flask import Flask, redirect, url_for, flash, g
from flask_login import LoginManager
from database import init_db, get_db

app = Flask(__name__)
app.config['SECRET_KEY'] = os.environ.get('SECRET_KEY', 'placewisekey')
app.config['UPLOAD_FOLDER'] = os.path.join(os.path.dirname(__file__), 'static', 'uploads')
app.config['MAX_CONTENT_LENGTH'] = 5 * 1024 * 1024  # 5mb

# create upload folder if not there
os.makedirs(app.config['UPLOAD_FOLDER'], exist_ok=True)

login_manager = LoginManager()
login_manager.init_app(app)
login_manager.login_view = 'auth.login'
login_manager.login_message = 'Please log in to access this page.'
login_manager.login_message_category = 'warning'


# user object for flask-login session
class User:
    def __init__(self, id, username, role, is_active=True):
        self.id = id
        self.username = username
        self.role = role
        self._is_active = is_active

    def is_authenticated(self):
        return True

    def is_active(self):
        return self._is_active

    def is_anonymous(self):
        return False

    def get_id(self):
        return str(self.id) + ':' + self.role


@login_manager.user_loader
def load_user(user_id):
    parts = user_id.split(':')
    if len(parts) != 2:
        return None
    uid, role = int(parts[0]), parts[1]
    db = get_db()

    if role == 'admin':
        row = db.execute('SELECT id, username, is_active FROM admin WHERE id = ?', (uid,)).fetchone()
        if row:
            return User(row['id'], row['username'], 'admin', bool(row['is_active']))
    elif role == 'company':
        row = db.execute('SELECT id, company_name, is_active FROM company WHERE id = ?', (uid,)).fetchone()
        if row:
            return User(row['id'], row['company_name'], 'company', bool(row['is_active']))
    elif role == 'student':
        row = db.execute('SELECT id, name, is_active FROM student WHERE id = ?', (uid,)).fetchone()
        if row:
            return User(row['id'], row['name'], 'student', bool(row['is_active']))

    return None


@login_manager.unauthorized_handler
def unauthorized():
    flash('You need to log in first.', 'warning')
    return redirect(url_for('auth.login'))


from routes.auth import auth_bp
from routes.admin import admin_bp
from routes.company import company_bp
from routes.student import student_bp

app.register_blueprint(auth_bp)
app.register_blueprint(admin_bp, url_prefix='/admin')
app.register_blueprint(company_bp, url_prefix='/company')
app.register_blueprint(student_bp, url_prefix='/student')


@app.route('/')
def index():
    return redirect(url_for('auth.login'))

@app.route('/uploads/<filename>')
def uploaded_file(filename):
    from flask import send_from_directory
    return send_from_directory(app.config['UPLOAD_FOLDER'], filename)

@app.route('/favicon.ico')
def favicon():
    import urllib.parse
    return app.response_class(b"", content_type="image/x-icon")


@app.teardown_appcontext
def close_connection(exception):
    db = g.pop('db', None)
    if db is not None:
        db.close()


if __name__ == '__main__':
    with app.app_context():
        init_db()
    app.run(debug=os.environ.get('FLASK_DEBUG') == '1', port=5000)
