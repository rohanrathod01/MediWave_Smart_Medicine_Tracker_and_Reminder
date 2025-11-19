import sqlite3
import json
import uuid
import os
import re
from flask import Flask, jsonify, request, g, render_template, send_from_directory
from contextlib import closing
from flask_cors import CORS 
from datetime import datetime, timedelta
from werkzeug.utils import secure_filename
import hashlib

# --- Configuration ---
DATABASE = 'mediwave.db' # Renamed database file
app = Flask(__name__)
CORS(app) 
app.config['DEBUG'] = True
app.config['UPLOAD_FOLDER'] = 'uploads'
app.config['CERTIFICATE_FOLDER'] = 'uploads/certificates'
app.config['MAX_CONTENT_LENGTH'] = 16 * 1024 * 1024  # 16MB max file size

# Create upload directories if they don't exist
os.makedirs(app.config['CERTIFICATE_FOLDER'], exist_ok=True)

# Helper function for password hashing (mocking only)
def hash_password(password):
    # In a real app, use Flask-Bcrypt or similar for secure hashing
    return hashlib.sha256(password.encode()).hexdigest()

# --- Database Helper Functions ---

def connect_db():
    """Connects to the specific database."""
    rv = sqlite3.connect(DATABASE)
    rv.row_factory = sqlite3.Row
    return rv

def get_db():
    """Opens a new database connection if there is none yet for the current application context."""
    if not hasattr(g, 'sqlite_db'):
        g.sqlite_db = connect_db()
    return g.sqlite_db

@app.teardown_appcontext
def close_db(error):
    """Closes the database connection at the end of the request."""
    if hasattr(g, 'sqlite_db'):
        g.sqlite_db.close()

def init_db():
    """Initializes the database from the schema.sql file."""
    with app.app_context():
        db = get_db()
        try:
            with open('schema.sql', mode='r') as f:
                db.cursor().executescript(f.read())
            db.commit()
            print("Database initialized successfully from schema.sql.")
            create_demo_accounts(db)
        except Exception as e:
            print(f"Error initializing database: {e}")

def create_demo_accounts(db):
    """Create demo accounts if they don't exist"""
    # Demo accounts created here to ensure the latest schema is used.
    
    # 1. Demo Admin (for verification)
    admin_id = 'a1'
    if not db.execute('SELECT id FROM users WHERE email = ?', ('admin@mediwave.com',)).fetchone():
        db.execute("""
            INSERT INTO users (id, email, password_hash, role, full_name, city, state, is_verified, verification_status) 
            VALUES (?, ?, ?, ?, ?, ?, ?, 1, 'verified')
        """, (admin_id, 'admin@mediwave.com', 'mock_hash', 'admin', 'System Admin', 'Mumbai', 'MH'))
        print("Demo admin account created: admin@mediwave.com / password")

    # 2. Verified Doctor
    doctor_id = 'd1'
    if not db.execute('SELECT id FROM users WHERE email = ?', ('drsharma@example.com',)).fetchone():
        db.execute("""
            INSERT INTO users (id, email, password_hash, role, full_name, city, state, phone, 
                             specialization, qualifications, experience, consultation_fee, 
                             is_verified, verification_status, member_since)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
        """, (
            doctor_id, 'drsharma@example.com', 'mock_hash', 'doctor', 'Dr. Rajesh Sharma', 
            'Delhi', 'Delhi', '+91 9876543211', 
            'Cardiologist', 'MBBS, MD', 15, 800.00,
            True, 'verified', 2025
        ))
        # Schedule for d1
        db.execute("INSERT INTO doctor_schedule (id, doctor_id, day_of_week, start_time, end_time) VALUES (?, ?, ?, ?, ?)", 
                   (str(uuid.uuid4()), doctor_id, 1, '09:00', '13:00')) # Monday
        db.execute("INSERT INTO doctor_schedule (id, doctor_id, day_of_week, start_time, end_time) VALUES (?, ?, ?, ?, ?)", 
                   (str(uuid.uuid4()), doctor_id, 3, '14:00', '18:00')) # Wednesday
        print("Demo doctor (d1) created: drsharma@example.com / password")

    # 3. Pending Doctor (for verification test)
    pending_id = 'd4'
    if not db.execute('SELECT id FROM users WHERE email = ?', ('newdoc@example.com',)).fetchone():
        db.execute("""
            INSERT INTO users (id, email, password_hash, role, full_name, city, state, phone, 
                             specialization, qualifications, experience, consultation_fee, 
                             is_verified, verification_status, certificate_filename, member_since)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
        """, (
            pending_id, 'newdoc@example.com', 'mock_hash', 'doctor', 'Dr. Neha Singh', 
            'Bangalore', 'Karnataka', '+91 9876543212', 
            'Pediatrician', 'MBBS, DCH', 8, 600.00,
            False, 'under_review', 'certificate_d4.pdf', 2025
        ))
        print("Demo pending doctor (d4) created: newdoc@example.com / password")
        
    # 4. Demo Patient (p1)
    patient_id_1 = 'p1'
    if not db.execute('SELECT id FROM users WHERE email = ?', ('rohan@example.com',)).fetchone():
        db.execute("""
            INSERT INTO users (id, email, password_hash, role, full_name, city, state, phone, 
                             is_verified, verification_status, age, gender, member_since)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
        """, (
            patient_id_1, 'rohan@example.com', 'mock_hash', 'patient', 'Rohan Mehta', 
            'Mumbai', 'Maharashtra', '+91 9876543210', 
            True, 'verified', 35, 'Male', 2025
        ))
        # Insert a past completed appointment for history
        apt_id_past = str(uuid.uuid4())
        db.execute("""
            INSERT INTO appointments (id, patient_id, doctor_id, requested_date, requested_time, scheduled_time, symptoms, diagnosis, has_prescription, status, consultation_fee)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
        """, (apt_id_past, patient_id_1, doctor_id, '2025-11-15', '10:00', '2025-11-15 10:00:00', 'Severe Cold', 'Viral Infection', 1, 'completed', 800.00))
        # Insert a prescription for the past appointment
        db.execute("""
            INSERT INTO prescriptions (id, appointment_id, patient_id, doctor_id, medicine_name, dosage, frequency, timing, duration, instructions)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
        """, (str(uuid.uuid4()), apt_id_past, patient_id_1, doctor_id, 'Cetzine', '10mg', 'Once daily', 'Before Bed', '5 days', 'Do not drive.'))
        # Insert a pending appointment for the doctor to approve
        db.execute("""
            INSERT INTO appointments (id, patient_id, doctor_id, requested_date, requested_time, symptoms, status, consultation_fee)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?)
        """, (str(uuid.uuid4()), patient_id_1, doctor_id, '2025-11-20', '15:30', 'Follow up on cold symptoms', 'pending_acceptance', 0.00))
        
        print("Demo patient (p1) created: rohan@example.com / password")
    
    db.commit()

# --- Serve HTML Pages (Renamed to MediWave) ---

@app.route('/')
def home():
    return render_template('home.html')

@app.route('/login')
def login_page():
    return render_template('login.html')

@app.route('/register')
def register_page():
    return render_template('register.html')

@app.route('/patient-dashboard')
def patient_dashboard():
    return render_template('patient-dashboard.html')

@app.route('/doctor-dashboard')
def doctor_dashboard():
    return render_template('doctor-dashboard.html')

@app.route('/find-doctors')
def find_doctors():
    return render_template('find-doctors.html')

@app.route('/doctor-profile/<doctor_id>')
def doctor_profile_page(doctor_id):
    # This assumes a template 'doctor-profile.html' exists
    return render_template('doctor-profile.html', doctor_id=doctor_id)

@app.route('/book-appointment/<doctor_id>')
def book_appointment_page(doctor_id):
    return render_template('book-service.html', doctor_id=doctor_id)

@app.route('/admin-dashboard')
def admin_dashboard():
    return render_template('admin-dashboard.html')

@app.route('/verification-status')
def verification_status():
    return render_template('verification-status.html')

# --- File Serving ---

@app.route('/uploads/certificates/<filename>')
def serve_certificate(filename):
    return send_from_directory(app.config['CERTIFICATE_FOLDER'], filename)

# --- Automated Verification Helper (MOCK) ---
def validate_medical_license(text): return "MC/123456" in text
def validate_degree_certificate(text): return "MBBS" in text or "MD" in text

def extract_text_from_file(filepath):
    # MOCK: returns mock text based on filename extension
    if filepath.lower().endswith('.pdf'):
        return "MBBS/12345/2020 MD Cardiology"
    elif filepath.lower().endswith(('.png', '.jpg', '.jpeg')):
        return "Medical License: MC/123456"
    return ""

def automated_verification(filepath, doctor_data):
    try:
        extracted_text = extract_text_from_file(filepath).upper()
        verification_results = {
            'license_valid': validate_medical_license(extracted_text),
            'degree_valid': validate_degree_certificate(extracted_text),
            'name_match': doctor_data.get('full_name', '').split()[0].upper() in extracted_text,
            'specialization_match': doctor_data.get('specialization', '').upper() in extracted_text
        }
        
        confidence = sum(1 for v in verification_results.values() if v) * 25
        verification_results['confidence_score'] = confidence
        is_verified = confidence >= 75
        
        return is_verified, verification_results
    except Exception as e:
        app.logger.error(f"Automated verification failed: {e}")
        return False, {'error': str(e), 'confidence_score': 0}

# --- Authentication & Registration Endpoints ---

@app.route('/api/register', methods=['POST'])
def register_user():
    data = request.json
    required_fields = ['email', 'password', 'full_name', 'city', 'role']
    
    if not all(field in data for field in required_fields):
        return jsonify({"error": "Missing required registration fields."}), 400
    
    db = get_db()
    try:
        if db.execute('SELECT id FROM users WHERE email = ?', (data['email'],)).fetchone():
            return jsonify({"error": "User with this email already exists."}), 409

        new_id = str(uuid.uuid4()) 
        mock_password_hash = "mock_hash"
        
        is_verified = True if data['role'] == 'patient' else False
        verification_status = 'verified' if data['role'] == 'patient' else 'document_upload_pending'

        if data['role'] == 'doctor':
            db.execute("""
                INSERT INTO users (id, email, password_hash, role, full_name, city, state, phone, 
                                 specialization, qualifications, experience, consultation_fee, 
                                 is_verified, verification_status, age, gender, member_since)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """, (
                new_id, data['email'], mock_password_hash, data['role'], data['full_name'], 
                data['city'], data.get('state'), data.get('phone'), data.get('specialization'), 
                data.get('qualifications'), data.get('experience'), data.get('consultation_fee'), 
                is_verified, verification_status, data.get('age'), data.get('gender'), 2025
            ))
        else:
            db.execute("""
                INSERT INTO users (id, email, password_hash, role, full_name, city, state, phone, 
                                 is_verified, verification_status, age, gender, member_since)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """, (
                new_id, data['email'], mock_password_hash, data['role'], data['full_name'], 
                data['city'], data.get('state'), data.get('phone'), 
                is_verified, verification_status, data.get('age'), data.get('gender'), 2025
            ))
        
        db.commit()
        
        return jsonify({
            "message": "Registration successful! Welcome to MediWave.",
            "user_id": new_id,
            "role": data['role'],
            "needs_verification": data['role'] == 'doctor',
            "verification_status": verification_status
        }), 201
    except Exception as e:
        app.logger.error(f"Registration failed: {e}")
        return jsonify({"error": "Database error during registration."}), 500

@app.route('/api/upload-certificate', methods=['POST'])
def upload_certificate():
    if 'certificate' not in request.files:
        return jsonify({"error": "No file uploaded"}), 400
    
    file = request.files['certificate']
    doctor_id = request.form.get('doctor_id')
    
    if file.filename == '':
        return jsonify({"error": "No file selected"}), 400
    
    if file and allowed_file(file.filename):
        filename = secure_filename(f"{doctor_id}_{datetime.now().strftime('%Y%m%d_%H%M%S')}_{file.filename}")
        filepath = os.path.join(app.config['CERTIFICATE_FOLDER'], filename)
        file.save(filepath)
        
        db = get_db()
        try:
            doctor = db.execute('SELECT * FROM users WHERE id = ?', (doctor_id,)).fetchone()
            doctor_data = dict(doctor) if doctor else {}
            
            is_verified, verification_results = automated_verification(filepath, doctor_data)
            
            verification_status = 'verified' if is_verified else 'under_review'
            
            db.execute("""
                UPDATE users 
                SET certificate_filename = ?, verification_status = ?, is_verified = ?,
                    verification_results = ?, last_verification_check = CURRENT_TIMESTAMP
                WHERE id = ? AND role = 'doctor'
            """, (
                filename, 
                verification_status,
                1 if is_verified else 0,
                json.dumps(verification_results),
                doctor_id
            ))
            db.commit()
            
            message = "Certificate uploaded successfully! "
            if is_verified:
                message += "Your documents have been automatically verified. Your profile is now live on MediWave."
            else:
                message += "Your documents are under review by our team. Please check back later."
            
            return jsonify({
                "message": message,
                "filename": filename,
                "automated_verification": is_verified,
                "verification_status": verification_status,
                "confidence_score": verification_results.get('confidence_score', 0)
            }), 200
        except Exception as e:
            return jsonify({"error": f"Database error during certificate upload: {str(e)}"}), 500
    
    return jsonify({"error": "Invalid file type. Please upload PDF, PNG, JPG, or DOC files."}), 400

def allowed_file(filename):
    return '.' in filename and \
           filename.rsplit('.', 1)[1].lower() in {'pdf', 'png', 'jpg', 'jpeg', 'doc', 'docx'}

@app.route('/api/login', methods=['POST'])
def login_user():
    data = request.json
    email = data.get('email')
    password = data.get('password')
    
    if not email or not password:
        return jsonify({"error": "Email and password are required."}), 400
        
    db = get_db()
    user = db.execute('SELECT * FROM users WHERE email = ?', (email,)).fetchone()
    
    if not user:
        return jsonify({"error": "Invalid email or password."}), 401
        
    if user['password_hash'] == 'mock_hash' and password == 'password':
        user_data = dict(user)
        del user_data['password_hash']
        return jsonify({
            "message": "Login successful!",
            "user": user_data
        }), 200
    else:
        return jsonify({"error": "Invalid email or password."}), 401
        
@app.route('/api/verification-status/<string:user_id>', methods=['GET'])
def get_verification_status(user_id):
    db = get_db()
    try:
        user = db.execute('SELECT verification_status, is_verified, verification_results, verification_notes FROM users WHERE id = ?', (user_id,)).fetchone()
        if not user:
            return jsonify({"error": "User not found"}), 404
            
        status_data = {
            "verification_status": user['verification_status'],
            "is_verified": bool(user['is_verified']),
            "verification_results": json.loads(user['verification_results']) if user['verification_results'] else None,
            "verification_notes": user['verification_notes']
        }
        
        return jsonify(status_data), 200
    except Exception as e:
        app.logger.error(f"Error fetching verification status: {e}")
        return jsonify({"error": "Could not retrieve verification status."}), 500

# --- Doctor & Patient Data Endpoints ---

@app.route('/api/doctors', methods=['GET'])
def get_doctors():
    db = get_db()
    city = request.args.get('city', '').strip()
    specialization = request.args.get('specialization', '').strip()
    
    query_parts = ["SELECT * FROM users WHERE role = 'doctor' AND is_verified = 1"]
    params = []
    
    if city:
        query_parts.append(" AND city LIKE ?")
        params.append(f'%{city}%')
    
    if specialization:
        query_parts.append(" AND specialization LIKE ?")
        params.append(f'%{specialization}%')
        
    query_parts.append(" ORDER BY rating DESC, experience DESC")
    final_query = " ".join(query_parts)
    
    try:
        cur = db.execute(final_query, params)
        doctors_list = [dict(row) for row in cur.fetchall()]
        return jsonify(doctors_list)

    except Exception as e:
        app.logger.error(f"Error fetching doctors: {e}")
        return jsonify({"error": "Could not retrieve doctor data."}), 500

@app.route('/api/doctors/<string:doctor_id>', methods=['GET'])
def get_doctor_profile(doctor_id):
    db = get_db()
    profile = db.execute('SELECT * FROM users WHERE id = ? AND role = "doctor"', (doctor_id,)).fetchone()
    
    if not profile:
        return jsonify({"error": "Doctor not found"}), 404
        
    profile_dict = dict(profile)
    
    schedule_cur = db.execute('SELECT day_of_week, start_time, end_time FROM doctor_schedule WHERE doctor_id = ?', (doctor_id,))
    profile_dict['schedule'] = [dict(row) for row in schedule_cur.fetchall()]
    
    review_cur = db.execute('SELECT r.rating, r.comment, r.created_at, u.full_name AS patient_name FROM reviews r JOIN users u ON r.patient_id = u.id WHERE r.doctor_id = ? ORDER BY r.created_at DESC', (doctor_id,))
    profile_dict['reviews'] = [dict(row) for row in review_cur.fetchall()]
    
    return jsonify(profile_dict)

# --- APPOINTMENT WORKFLOW ENDPOINTS (Updated for Approval) ---

@app.route('/api/appointments', methods=['POST'])
def create_appointment():
    """Patient creates a request for an appointment with status 'pending_acceptance'."""
    data = request.json
    required_fields = ['patient_id', 'doctor_id', 'requested_date', 'requested_time', 'symptoms']
    
    if not all(field in data for field in required_fields):
        return jsonify({"error": "Missing required appointment details."}), 400
        
    db = get_db()
    try:
        doctor = db.execute('SELECT is_verified FROM users WHERE id = ? AND role = "doctor"', (data['doctor_id'],)).fetchone()
        if not doctor or not doctor['is_verified']:
            return jsonify({"error": "Cannot book appointment with an unverified doctor."}), 400
        
        appointment_id = str(uuid.uuid4())
        
        db.execute("""
            INSERT INTO appointments (id, patient_id, doctor_id, requested_date, requested_time, 
                                    symptoms, status, consultation_fee)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?)
        """, (
            appointment_id, data['patient_id'], data['doctor_id'], data['requested_date'], 
            data['requested_time'], data['symptoms'], 'pending_acceptance', 0.00
        ))
        db.commit()
        return jsonify({
            "message": "Appointment request sent successfully! Waiting for doctor's approval.", 
            "appointment_id": appointment_id
        }), 201
    except Exception as e:
        app.logger.error(f"Appointment request failed: {e}")
        return jsonify({"error": "Database error during appointment request."}), 500


@app.route('/api/doctor/pending_appointments/<string:doctor_id>', methods=['GET'])
def get_pending_appointments(doctor_id):
    """Doctor dashboard: Get appointments needing acceptance."""
    db = get_db()
    try:
        query = """
            SELECT 
                a.id, a.requested_date, a.requested_time, a.symptoms, a.patient_id,
                u.full_name AS patient_name, u.email AS patient_email
            FROM appointments a
            JOIN users u ON a.patient_id = u.id
            WHERE a.doctor_id = ? AND a.status = 'pending_acceptance'
            ORDER BY a.requested_date, a.requested_time
        """
        cur = db.execute(query, (doctor_id,))
        pending_list = [dict(row) for row in cur.fetchall()]
        return jsonify(pending_list)
    except Exception as e:
        app.logger.error(f"Error fetching pending appointments: {e}")
        return jsonify({"error": "Could not retrieve pending appointments."}), 500

@app.route('/api/doctor/accept_appointment', methods=['POST'])
def accept_appointment():
    """Doctor accepts an appointment request, setting the final scheduled time and fee."""
    data = request.json
    required_fields = ['appointment_id', 'scheduled_time', 'consultation_fee']
    
    if not all(field in data for field in required_fields):
        return jsonify({"error": "Missing required fields."}), 400
        
    db = get_db()
    try:
        # Scheduled time is expected in YYYY-MM-DDTHH:MM format, convert to YYYY-MM-DD HH:MM:SS
        scheduled_time_str = data['scheduled_time'].replace('T', ' ') + ':00' 
        
        db.execute("""
            UPDATE appointments 
            SET scheduled_time = ?, consultation_fee = ?, status = 'scheduled'
            WHERE id = ? AND status = 'pending_acceptance'
        """, (scheduled_time_str, data['consultation_fee'], data['appointment_id']))
        db.commit()
        return jsonify({"message": "Appointment accepted and scheduled successfully!"}), 200
    except Exception as e:
        app.logger.error(f"Error accepting appointment: {e}")
        return jsonify({"error": "Database error during appointment acceptance."}), 500

@app.route('/api/doctor/reject_appointment', methods=['POST'])
def reject_appointment():
    """Doctor rejects a pending appointment request."""
    data = request.json
    appointment_id = data.get('appointment_id')
    
    if not appointment_id:
        return jsonify({"error": "Missing appointment ID."}), 400
        
    db = get_db()
    try:
        db.execute("UPDATE appointments SET status = 'rejected' WHERE id = ? AND status = 'pending_acceptance'", (appointment_id,))
        db.commit()
        return jsonify({"message": "Appointment request rejected."}), 200
    except Exception as e:
        app.logger.error(f"Error rejecting appointment: {e}")
        return jsonify({"error": "Database error during appointment rejection."}), 500
        
@app.route('/api/appointments/doctor/<string:doctor_id>', methods=['GET'])
def get_scheduled_appointments(doctor_id):
    """Doctor dashboard: Get all scheduled appointments for a specific date (used for consultation lookup)."""
    db = get_db()
    try:
        # Get date filter (default to today if not provided)
        date_filter = request.args.get('date', datetime.now().strftime('%Y-%m-%d'))
        
        query = """
            SELECT 
                a.id, a.scheduled_time, a.symptoms, a.status, a.patient_id, a.requested_date, a.requested_time,
                u.full_name AS patient_name, u.phone, u.email AS patient_email
            FROM appointments a
            JOIN users u ON a.patient_id = u.id
            WHERE a.doctor_id = ? 
              AND a.status IN ('scheduled', 'completed')
              AND a.scheduled_time LIKE ? 
            ORDER BY a.scheduled_time
        """
        # Note: We filter by date using LIKE on scheduled_time since it includes the time part (YYYY-MM-DD%).
        cur = db.execute(query, (doctor_id, f'{date_filter}%'))
        appointments_list = [dict(row) for row in cur.fetchall()]
        
        return jsonify(appointments_list)
    except Exception as e:
        app.logger.error(f"Error fetching scheduled appointments: {e}")
        return jsonify({"error": "Could not retrieve scheduled appointments."}), 500

# --- Doctor Consultation Endpoints (Patient History) ---

@app.route('/api/doctor/patient_history/<string:patient_id>', methods=['GET'])
def get_patient_history(patient_id):
    """Fetches all past records for a patient for doctor's use."""
    db = get_db()
    try:
        # 1. Patient Demographics
        patient = db.execute("SELECT id, full_name, email, phone, age, gender, city, state FROM users WHERE id = ?", (patient_id,)).fetchone()
        if not patient:
            return jsonify({"error": "Patient not found."}), 404
        
        history = dict(patient)
        
        # 2. Past Appointments & Diagnoses
        past_appointments_query = """
            SELECT id, scheduled_time, symptoms, diagnosis
            FROM appointments 
            WHERE patient_id = ? AND status = 'completed'
            ORDER BY scheduled_time DESC
        """
        past_appointments_cur = db.execute(past_appointments_query, (patient_id,))
        history['past_appointments'] = [dict(row) for row in past_appointments_cur.fetchall()]

        # 3. Current & Past Prescriptions
        prescriptions_query = """
            SELECT p.medicine_name, p.dosage, p.frequency, p.timing, p.duration, u.full_name AS doctor_name, a.scheduled_time
            FROM prescriptions p
            JOIN appointments a ON p.appointment_id = a.id
            JOIN users u ON a.doctor_id = u.id
            WHERE p.patient_id = ?
            ORDER BY a.scheduled_time DESC
        """
        prescriptions_cur = db.execute(prescriptions_query, (patient_id,))
        history['prescriptions'] = [dict(row) for row in prescriptions_cur.fetchall()]
        
        # 4. Pending Reports
        reports_query = """
            SELECT mr.report_name, mr.report_type, mr.status, mr.instructions, mr.due_date, u.full_name AS doctor_name
            FROM medical_reports mr
            JOIN users u ON mr.doctor_id = u.id
            WHERE mr.patient_id = ? AND mr.status IN ('requested', 'uploaded')
            ORDER BY mr.created_at DESC
        """
        reports_cur = db.execute(reports_query, (patient_id,))
        history['pending_reports'] = [dict(row) for row in reports_cur.fetchall()]
        
        return jsonify(history)
    except Exception as e:
        app.logger.error(f"Error fetching patient history: {e}")
        return jsonify({"error": "Could not retrieve patient history."}), 500

# --- Doctor Consultation - Finalize ---

@app.route('/api/appointments/<string:appointment_id>/consultation', methods=['POST'])
def finalize_consultation(appointment_id):
    """Updates appointment to completed, logs diagnosis, prescriptions, and reports."""
    data = request.json
    diagnosis = data.get('diagnosis')
    prescriptions = data.get('prescriptions', [])
    report_requests = data.get('report_requests', [])
    
    if not diagnosis:
        return jsonify({"error": "Diagnosis is required."}), 400
        
    db = get_db()
    try:
        # Get patient_id and doctor_id from the appointment
        appointment = db.execute("SELECT patient_id, doctor_id FROM appointments WHERE id = ?", (appointment_id,)).fetchone()
        if not appointment:
            return jsonify({"error": "Appointment not found."}), 404
        
        patient_id = appointment['patient_id']
        doctor_id = appointment['doctor_id']
        
        # 1. Log Prescriptions
        for p in prescriptions:
            if p.get('medicine_name'): # Ensure a medicine name is present
                db.execute("""
                    INSERT INTO prescriptions (id, appointment_id, patient_id, doctor_id, 
                                             medicine_name, dosage, frequency, timing, duration, instructions)
                    VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """, (
                    str(uuid.uuid4()), appointment_id, patient_id, doctor_id,
                    p['medicine_name'], p['dosage'], p['frequency'],
                    p['timing'], p['duration'], p.get('instructions', '')
                ))
                
        # 2. Log Report Requests
        for r in report_requests:
            if r.get('report_name') and r.get('report_type'): # Ensure key details are present
                db.execute("""
                    INSERT INTO medical_reports (id, patient_id, doctor_id, appointment_id, 
                                               report_type, report_name, instructions, due_date, status)
                    VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
                """, (
                    str(uuid.uuid4()), patient_id, doctor_id, appointment_id,
                    r['report_type'], r['report_name'], r.get('instructions', 'Requested by doctor'), r.get('due_date'), 'requested'
                ))
        
        # 3. Update Appointment Status
        db.execute("""
            UPDATE appointments 
            SET diagnosis = ?, 
                has_prescription = ?,
                has_reports_requested = ?,
                status = 'completed', 
                completed_at = CURRENT_TIMESTAMP 
            WHERE id = ?
        """, (
            diagnosis,
            len(prescriptions) > 0,
            len(report_requests) > 0,
            appointment_id
        ))
        
        db.commit()
        return jsonify({"message": "Consultation finalized successfully (Diagnosis, Prescriptions, Reports logged)."}), 200
    except Exception as e:
        db.rollback()
        app.logger.error(f"Error finalizing consultation: {e}")
        return jsonify({"error": "Database error during consultation finalization."}), 500

# --- Patient Dashboard Endpoints ---

@app.route('/api/appointments/patient/<string:patient_id>', methods=['GET'])
def get_patient_appointments(patient_id):
    """Patient dashboard: Get appointments including pending requests."""
    db = get_db()
    try:
        query = """
            SELECT 
                a.id, a.requested_date, a.requested_time, a.scheduled_time, a.symptoms, a.status, a.diagnosis,
                u.full_name AS doctor_name, u.specialization, u.consultation_fee
            FROM appointments a
            JOIN users u ON a.doctor_id = u.id
            WHERE a.patient_id = ?
            ORDER BY 
                CASE a.status
                    WHEN 'scheduled' THEN 1 
                    WHEN 'pending_acceptance' THEN 2
                    ELSE 3
                END, 
                a.created_at DESC
        """
        cur = db.execute(query, (patient_id,))
        appointments_list = [dict(row) for row in cur.fetchall()]
        
        return jsonify(appointments_list)
    except Exception as e:
        app.logger.error(f"Error fetching patient appointments: {e}")
        return jsonify({"error": "Could not retrieve appointments."}), 500

@app.route('/api/patient/reports/<string:patient_id>', methods=['GET'])
def get_patient_reports(patient_id):
    """Get all requested reports for the patient."""
    db = get_db()
    try:
        query = """
            SELECT mr.*, u.full_name AS doctor_name
            FROM medical_reports mr
            JOIN users u ON mr.doctor_id = u.id
            WHERE mr.patient_id = ?
            ORDER BY mr.created_at DESC
        """
        cur = db.execute(query, (patient_id,))
        reports = [dict(row) for row in cur.fetchall()]
        return jsonify(reports)
    except Exception as e:
        app.logger.error(f"Error fetching patient reports: {e}")
        return jsonify({"error": "Could not retrieve patient reports."}), 500

@app.route('/api/patient/prescriptions/<string:patient_id>', methods=['GET'])
def get_patient_prescriptions(patient_id):
    """Get all prescriptions for the patient."""
    db = get_db()
    try:
        query = """
            SELECT p.*, u.full_name AS doctor_name
            FROM prescriptions p
            JOIN users u ON p.doctor_id = u.id
            WHERE p.patient_id = ?
            ORDER BY p.created_at DESC
        """
        cur = db.execute(query, (patient_id,))
        prescriptions = [dict(row) for row in cur.fetchall()]
        return jsonify(prescriptions)
    except Exception as e:
        app.logger.error(f"Error fetching patient prescriptions: {e}")
        return jsonify({"error": "Could not retrieve patient prescriptions."}), 500

# --- Admin Endpoints ---

@app.route('/api/admin/pending-doctors', methods=['GET'])
def get_pending_doctors_admin():
    db = get_db()
    try:
        query = """
            SELECT id, full_name, email, specialization, qualifications, experience, 
                   certificate_filename, verification_status, verification_results,
                   created_at
            FROM users 
            WHERE role = 'doctor' AND is_verified = 0
            ORDER BY created_at DESC
        """
        cur = db.execute(query)
        doctors_list = []
        for row in cur.fetchall():
            doctor_data = dict(row)
            if doctor_data['verification_results']:
                doctor_data['verification_results'] = json.loads(doctor_data['verification_results'])
            doctors_list.append(doctor_data)
        return jsonify(doctors_list)
    except Exception as e:
        app.logger.error(f"Error fetching pending doctors: {e}")
        return jsonify({"error": "Could not retrieve pending doctors."}), 500

@app.route('/api/admin/approve_doctor', methods=['POST'])
def handle_doctor_approval():
    data = request.json
    doctor_id = data.get('doctor_id')
    is_approved = data.get('is_approved')
    
    if not doctor_id or is_approved is None:
        return jsonify({"error": "Missing doctor ID or approval status."}), 400

    db = get_db()
    try:
        if is_approved:
            db.execute("""
                UPDATE users 
                SET is_verified = 1, verification_status = 'verified', 
                    verification_notes = 'Manually approved by admin.', last_verification_check = CURRENT_TIMESTAMP
                WHERE id = ?
            """, (doctor_id,))
            message = "Doctor approved and verified successfully."
        else:
            db.execute("""
                UPDATE users 
                SET is_verified = 0, verification_status = 'rejected', 
                    verification_notes = 'Manually rejected by admin.', last_verification_check = CURRENT_TIMESTAMP
                WHERE id = ?
            """, (doctor_id,))
            message = "Doctor application rejected successfully."
            
        db.commit()
        return jsonify({"message": message}), 200
    except Exception as e:
        app.logger.error(f"Error modifying doctor approval status: {e}")
        return jsonify({"error": "Database error during approval modification."}), 500

@app.route('/api/admin/add_patient', methods=['POST'])
def admin_add_patient():
    """Admin/Receptionist enrolls/links a patient using name/email."""
    data = request.json
    patient_name = data.get('patient_name')
    patient_email = data.get('patient_email')
    doctor_id = data.get('doctor_id')
    
    if not all([patient_email, patient_name, doctor_id]):
        return jsonify({"error": "Missing required fields (patient name, email, doctor ID). If linking to a doctor is not mandatory, check the database schema or your intention."}), 400

    db = get_db()
    try:
        # 1. Check if patient exists
        patient = db.execute("SELECT id FROM users WHERE email = ? AND role = 'patient'", (patient_email,)).fetchone()
        
        if not patient:
            # 2. Create new patient if they don't exist
            patient_id = str(uuid.uuid4())
            mock_password = "password" # Placeholder for new patient login
            db.execute("""
                INSERT INTO users (id, email, password_hash, full_name, role, is_verified, verification_status, city, phone) 
                VALUES (?, ?, ?, ?, ?, 1, 'verified', 'N/A', 'N/A')
            """, (patient_id, patient_email, hash_password(mock_password), patient_name, 'patient'))
        else:
            patient_id = patient['id']
            # Optional: update name if patient already exists but name was provided/corrected
            db.execute("UPDATE users SET full_name = ? WHERE id = ?", (patient_name, patient_id))

        db.commit()
        return jsonify({"message": f"Patient '{patient_name}' successfully enrolled/updated. They can log in with email: {patient_email} and password: password (for demo)."}), 201
    except Exception as e:
        db.rollback()
        app.logger.error(f"Admin patient addition failed: {e}")
        return jsonify({"error": f"Server error during patient enrollment: {str(e)}"}), 500

# --- Initialization and Run ---
if __name__ == '__main__':
    # >>> CRITICAL ACTION REQUIRED: Uncomment the next line to fix the database errors. <<<
    init_db() 
    app.run(host='0.0.0.0', port=5000, debug=True)