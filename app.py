from flask import Flask, render_template, request, jsonify, redirect, url_for, session, flash
from flask_sqlalchemy import SQLAlchemy
from werkzeug.security import generate_password_hash, check_password_hash
from flask_login import LoginManager, UserMixin, login_user, login_required, logout_user, current_user
from datetime import datetime
import os

app = Flask(__name__)
app.config['SECRET_KEY'] = 'your-secret-key-change-in-production'
app.config['SQLALCHEMY_DATABASE_URI'] = 'sqlite:///placement_management.db'
app.config['SQLALCHEMY_TRACK_MODIFICATIONS'] = False

db = SQLAlchemy(app)
login_manager = LoginManager()
login_manager.init_app(app)
login_manager.login_view = 'login'

# Database Models
class User(UserMixin, db.Model):
    __tablename__ = 'users'
    id = db.Column(db.Integer, primary_key=True)
    username = db.Column(db.String(50), unique=True, nullable=False)
    email = db.Column(db.String(100), unique=True, nullable=False)
    password_hash = db.Column(db.String(255), nullable=False)
    user_type = db.Column(db.String(20), default='student')
    created_at = db.Column(db.DateTime, default=datetime.utcnow)

class Student(db.Model):
    __tablename__ = 'students'
    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey('users.id'), nullable=False)
    full_name = db.Column(db.String(100), nullable=False)
    student_id = db.Column(db.String(50), unique=True, nullable=False)
    course = db.Column(db.String(100))
    year = db.Column(db.Integer)
    cgpa = db.Column(db.Numeric(3, 2))
    phone = db.Column(db.String(20))
    address = db.Column(db.Text)
    skills = db.Column(db.Text)

class Company(db.Model):
    __tablename__ = 'companies'
    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(100), nullable=False)
    email = db.Column(db.String(100), unique=True, nullable=False)
    phone = db.Column(db.String(20))
    address = db.Column(db.Text)
    website = db.Column(db.String(200))
    description = db.Column(db.Text)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)

class JobPosting(db.Model):
    __tablename__ = 'job_postings'
    id = db.Column(db.Integer, primary_key=True)
    company_id = db.Column(db.Integer, db.ForeignKey('companies.id'), nullable=False)
    title = db.Column(db.String(200), nullable=False)
    description = db.Column(db.Text)
    requirements = db.Column(db.Text)
    location = db.Column(db.String(100))
    salary_range = db.Column(db.String(50))
    job_type = db.Column(db.String(50))
    posted_date = db.Column(db.DateTime, default=datetime.utcnow)
    deadline = db.Column(db.Date)
    status = db.Column(db.String(20), default='active')
    company = db.relationship('Company', backref='job_postings')

class Application(db.Model):
    __tablename__ = 'applications'
    id = db.Column(db.Integer, primary_key=True)
    student_id = db.Column(db.Integer, db.ForeignKey('students.id'), nullable=False)
    job_posting_id = db.Column(db.Integer, db.ForeignKey('job_postings.id'), nullable=False)
    applied_date = db.Column(db.DateTime, default=datetime.utcnow)
    status = db.Column(db.String(20), default='pending')
    resume_path = db.Column(db.String(255))
    cover_letter = db.Column(db.Text)
    student = db.relationship('Student', backref='applications')
    job_posting = db.relationship('JobPosting', backref='applications')

@login_manager.user_loader
def load_user(user_id):
    return User.query.get(int(user_id))

# Routes
@app.route('/')
def index():
    if current_user.is_authenticated:
        return redirect(url_for('dashboard'))
    return redirect(url_for('login'))

@app.route('/login', methods=['GET', 'POST'])
def login():
    if request.method == 'POST':
        data = request.get_json()
        username = data.get('username')
        password = data.get('password')
        
        user = User.query.filter_by(username=username).first()
        
        if user and check_password_hash(user.password_hash, password):
            login_user(user)
            return jsonify({'success': True, 'message': 'Login successful', 'user_type': user.user_type})
        else:
            return jsonify({'success': False, 'message': 'Invalid username or password'})
    
    return render_template('login.html')

@app.route('/register', methods=['GET', 'POST'])
def register():
    if request.method == 'POST':
        data = request.get_json()
        username = data.get('username')
        email = data.get('email')
        password = data.get('password')
        user_type = data.get('user_type', 'student')
        
        if User.query.filter_by(username=username).first():
            return jsonify({'success': False, 'message': 'Username already exists'})
        
        if User.query.filter_by(email=email).first():
            return jsonify({'success': False, 'message': 'Email already exists'})
        
        user = User(
            username=username,
            email=email,
            password_hash=generate_password_hash(password),
            user_type=user_type
        )
        db.session.add(user)
        db.session.commit()
        
        return jsonify({'success': True, 'message': 'Registration successful'})
    
    return render_template('register.html')

@app.route('/logout')
@login_required
def logout():
    logout_user()
    return redirect(url_for('login'))

@app.route('/dashboard')
@login_required
def dashboard():
    user_type = current_user.user_type
    
    if user_type == 'student':
        student = Student.query.filter_by(user_id=current_user.id).first()
        if not student:
            return render_template('complete_profile.html', user_type=user_type)
        applications = Application.query.filter_by(student_id=student.id).all()
        return render_template('student_dashboard.html', student=student, applications=applications)
    elif user_type == 'admin':
        students_count = Student.query.count()
        companies_count = Company.query.count()
        jobs_count = JobPosting.query.count()
        applications_count = Application.query.count()
        return render_template('admin_dashboard.html', 
                             students_count=students_count,
                             companies_count=companies_count,
                             jobs_count=jobs_count,
                             applications_count=applications_count)
    else:
        return render_template('dashboard.html', user_type=user_type)

@app.route('/api/complete-profile', methods=['POST'])
@login_required
def complete_profile():
    if current_user.user_type != 'student':
        return jsonify({'success': False, 'message': 'Only students can complete profile'})
    
    data = request.get_json()
    student = Student(
        user_id=current_user.id,
        full_name=data.get('full_name'),
        student_id=data.get('student_id'),
        course=data.get('course'),
        year=data.get('year'),
        cgpa=data.get('cgpa'),
        phone=data.get('phone'),
        address=data.get('address'),
        skills=data.get('skills')
    )
    
    try:
        db.session.add(student)
        db.session.commit()
        return jsonify({'success': True, 'message': 'Profile completed successfully'})
    except Exception as e:
        db.session.rollback()
        return jsonify({'success': False, 'message': str(e)})

@app.route('/api/jobs', methods=['GET'])
@login_required
def get_jobs():
    jobs = JobPosting.query.filter_by(status='active').all()
    jobs_data = []
    for job in jobs:
        company = Company.query.get(job.company_id)
        jobs_data.append({
            'id': job.id,
            'title': job.title,
            'company': company.name if company else 'Unknown',
            'location': job.location,
            'job_type': job.job_type,
            'salary_range': job.salary_range,
            'deadline': job.deadline.strftime('%Y-%m-%d') if job.deadline else None,
            'description': job.description,
            'requirements': job.requirements
        })
    return jsonify(jobs_data)

@app.route('/api/apply', methods=['POST'])
@login_required
def apply_job():
    if current_user.user_type != 'student':
        return jsonify({'success': False, 'message': 'Only students can apply'})
    
    student = Student.query.filter_by(user_id=current_user.id).first()
    if not student:
        return jsonify({'success': False, 'message': 'Please complete your profile first'})
    
    data = request.get_json()
    job_id = data.get('job_id')
    cover_letter = data.get('cover_letter', '')
    
    # Check if already applied
    existing = Application.query.filter_by(student_id=student.id, job_posting_id=job_id).first()
    if existing:
        return jsonify({'success': False, 'message': 'You have already applied for this job'})
    
    application = Application(
        student_id=student.id,
        job_posting_id=job_id,
        cover_letter=cover_letter,
        status='pending'
    )
    
    try:
        db.session.add(application)
        db.session.commit()
        return jsonify({'success': True, 'message': 'Application submitted successfully'})
    except Exception as e:
        db.session.rollback()
        return jsonify({'success': False, 'message': str(e)})

@app.route('/api/companies', methods=['GET'])
@login_required
def get_companies():
    companies = Company.query.all()
    companies_data = [{
        'id': c.id,
        'name': c.name,
        'email': c.email,
        'phone': c.phone,
        'website': c.website,
        'description': c.description
    } for c in companies]
    return jsonify(companies_data)

@app.route('/api/companies', methods=['POST'])
@login_required
def add_company():
    if current_user.user_type != 'admin':
        return jsonify({'success': False, 'message': 'Only admins can add companies'})
    
    data = request.get_json()
    company = Company(
        name=data.get('name'),
        email=data.get('email'),
        phone=data.get('phone'),
        address=data.get('address'),
        website=data.get('website'),
        description=data.get('description')
    )
    
    try:
        db.session.add(company)
        db.session.commit()
        return jsonify({'success': True, 'message': 'Company added successfully'})
    except Exception as e:
        db.session.rollback()
        return jsonify({'success': False, 'message': str(e)})

@app.route('/api/jobs', methods=['POST'])
@login_required
def add_job():
    if current_user.user_type != 'admin':
        return jsonify({'success': False, 'message': 'Only admins can add jobs'})
    
    data = request.get_json()
    deadline = datetime.strptime(data.get('deadline'), '%Y-%m-%d').date() if data.get('deadline') else None
    
    job = JobPosting(
        company_id=data.get('company_id'),
        title=data.get('title'),
        description=data.get('description'),
        requirements=data.get('requirements'),
        location=data.get('location'),
        salary_range=data.get('salary_range'),
        job_type=data.get('job_type'),
        deadline=deadline
    )
    
    try:
        db.session.add(job)
        db.session.commit()
        return jsonify({'success': True, 'message': 'Job posting added successfully'})
    except Exception as e:
        db.session.rollback()
        return jsonify({'success': False, 'message': str(e)})

@app.route('/api/applications', methods=['GET'])
@login_required
def get_applications():
    if current_user.user_type == 'student':
        student = Student.query.filter_by(user_id=current_user.id).first()
        if not student:
            return jsonify([])
        applications = Application.query.filter_by(student_id=student.id).all()
    else:
        applications = Application.query.all()
    
    apps_data = []
    for app in applications:
        job = JobPosting.query.get(app.job_posting_id)
        company = Company.query.get(job.company_id) if job else None
        student = Student.query.get(app.student_id)
        apps_data.append({
            'id': app.id,
            'job_title': job.title if job else 'Unknown',
            'company': company.name if company else 'Unknown',
            'student_name': student.full_name if student else 'Unknown',
            'student_id': student.student_id if student else 'Unknown',
            'applied_date': app.applied_date.strftime('%Y-%m-%d'),
            'status': app.status,
            'cover_letter': app.cover_letter
        })
    return jsonify(apps_data)

@app.route('/api/update-application-status', methods=['POST'])
@login_required
def update_application_status():
    if current_user.user_type != 'admin':
        return jsonify({'success': False, 'message': 'Only admins can update application status'})
    
    data = request.get_json()
    application = Application.query.get(data.get('application_id'))
    if application:
        application.status = data.get('status')
        db.session.commit()
        return jsonify({'success': True, 'message': 'Status updated successfully'})
    return jsonify({'success': False, 'message': 'Application not found'})

if __name__ == '__main__':
    with app.app_context():
        db.create_all()
    app.run(debug=True, port=5000)

