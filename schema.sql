-- MediWave Database Schema (SQLite) - Enhanced for Verification

-- --------------------------------------------------------
-- Table 1: users (Stores Patients, Doctors, and Admins)
-- --------------------------------------------------------
DROP TABLE IF EXISTS users;
CREATE TABLE users (
    id TEXT PRIMARY KEY,
    email TEXT UNIQUE NOT NULL,
    password_hash TEXT NOT NULL, 
    role TEXT NOT NULL, -- 'patient', 'doctor', 'admin'
    full_name TEXT NOT NULL,
    phone TEXT,
    city TEXT NOT NULL,
    state TEXT,
    age INTEGER,
    gender TEXT,
    
    -- Doctor-specific fields
    specialization TEXT,
    qualifications TEXT,
    experience INTEGER, -- in years
    consultation_fee REAL,
    certificate_filename TEXT,
    
    -- Enhanced verification fields
    is_verified BOOLEAN DEFAULT 0,
    verification_status TEXT DEFAULT 'pending', 
    -- Status values: 'pending', 'document_upload_pending', 'under_review', 
    -- 'more_info_required', 'verified', 'rejected'
    verification_results TEXT, -- JSON string with automated verification results
    verification_notes TEXT,
    last_verification_check TIMESTAMP,
    
    -- Common fields
    rating REAL DEFAULT 5.0,
    reviews_count INTEGER DEFAULT 0,
    member_since INTEGER DEFAULT 2025,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

-- --------------------------------------------------------
-- Table 2: doctor_schedule (Stores doctor's availability)
-- --------------------------------------------------------
DROP TABLE IF EXISTS doctor_schedule;
CREATE TABLE doctor_schedule (
    id TEXT PRIMARY KEY,
    doctor_id TEXT NOT NULL,
    -- Using TEXT for day_of_week to match client-side logic (0=Sunday, 1=Monday, etc.)
    day_of_week INTEGER NOT NULL, 
    start_time TEXT NOT NULL, -- Format: HH:MM
    end_time TEXT NOT NULL,   -- Format: HH:MM
    max_patients INTEGER DEFAULT 10,
    FOREIGN KEY (doctor_id) REFERENCES users(id)
);

-- --------------------------------------------------------
-- Table 3: appointments (Stores patient appointment REQUESTS)
-- 
-- IMPORTANT STATUS FLOW: 'pending_acceptance' -> 'scheduled' -> 'completed'
-- --------------------------------------------------------
DROP TABLE IF EXISTS appointments;
CREATE TABLE appointments (
    id TEXT PRIMARY KEY,
    patient_id TEXT NOT NULL,
    doctor_id TEXT NOT NULL,
    requested_date TEXT NOT NULL, -- Date patient requested (YYYY-MM-DD)
    requested_time TEXT NOT NULL, -- Time patient requested (HH:MM)
    scheduled_time TEXT, -- Final time set by doctor on acceptance (YYYY-MM-DD HH:MM:SS)
    symptoms TEXT NOT NULL,
    diagnosis TEXT,
    
    has_prescription BOOLEAN DEFAULT 0,
    has_reports_requested BOOLEAN DEFAULT 0,
    
    consultation_fee REAL DEFAULT 0.0, 
    status TEXT NOT NULL, 
    -- Status values: 'pending_acceptance', 'scheduled', 'completed', 'cancelled', 'no-show', 'rejected'
    
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    completed_at TIMESTAMP,
    FOREIGN KEY (patient_id) REFERENCES users(id),
    FOREIGN KEY (doctor_id) REFERENCES users(id)
);

-- --------------------------------------------------------
-- Table 4: prescriptions (Stores detailed medicine prescriptions)
-- --------------------------------------------------------
DROP TABLE IF EXISTS prescriptions;
CREATE TABLE prescriptions (
    id TEXT PRIMARY KEY,
    appointment_id TEXT NOT NULL,
    patient_id TEXT NOT NULL,
    doctor_id TEXT NOT NULL,
    medicine_name TEXT NOT NULL,
    dosage TEXT NOT NULL,
    frequency TEXT NOT NULL, -- e.g., '3 times daily'
    timing TEXT NOT NULL,    -- e.g., 'After Meal', 'Before Bed'
    duration TEXT NOT NULL,  -- e.g., '5 days', '1 week'
    instructions TEXT,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    FOREIGN KEY (appointment_id) REFERENCES appointments(id),
    FOREIGN KEY (patient_id) REFERENCES users(id),
    FOREIGN KEY (doctor_id) REFERENCES users(id)
);

-- --------------------------------------------------------
-- Table 5: medical_reports (Stores requests for lab work/reports)
-- --------------------------------------------------------
DROP TABLE IF EXISTS medical_reports;
CREATE TABLE medical_reports (
    id TEXT PRIMARY KEY,
    patient_id TEXT NOT NULL,
    doctor_id TEXT NOT NULL,
    appointment_id TEXT,
    report_type TEXT NOT NULL, -- e.g., 'Blood Test', 'X-Ray'
    report_name TEXT NOT NULL, -- e.g., 'Lipid Profile'
    status TEXT DEFAULT 'requested', -- 'requested', 'uploaded', 'reviewed'
    instructions TEXT,
    due_date DATE,
    file_path TEXT, -- path to uploaded file (simulated)
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    completed_at TIMESTAMP,
    FOREIGN KEY (patient_id) REFERENCES users(id),
    FOREIGN KEY (doctor_id) REFERENCES users(id),
    FOREIGN KEY (appointment_id) REFERENCES appointments(id)
);

-- --------------------------------------------------------
-- Table 6: reviews (Stores patient reviews for doctors)
-- --------------------------------------------------------
DROP TABLE IF EXISTS reviews;
CREATE TABLE reviews (
    id TEXT PRIMARY KEY,
    patient_id TEXT NOT NULL,
    doctor_id TEXT NOT NULL,
    appointment_id TEXT NOT NULL,
    rating INTEGER NOT NULL, -- 1 to 5 stars
    comment TEXT,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    FOREIGN KEY (patient_id) REFERENCES users(id),
    FOREIGN KEY (doctor_id) REFERENCES users(id),
    FOREIGN KEY (appointment_id) REFERENCES appointments(id)
);

-- --------------------------------------------------------
-- Table 7: verification_logs (Logs verification activities)
-- --------------------------------------------------------
DROP TABLE IF EXISTS verification_logs;
CREATE TABLE verification_logs (
    id TEXT PRIMARY KEY,
    doctor_id TEXT NOT NULL,
    action TEXT NOT NULL, -- 'upload', 'auto_verify', 'manual_verify', 'reject', 'request_info'
    performed_by TEXT, -- NULL for automated, user_id for manual
    details TEXT,
    confidence_score INTEGER,
    timestamp TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    FOREIGN KEY (doctor_id) REFERENCES users(id)
);

-- --------------------------------------------------------
-- Sample Data Insertion
-- --------------------------------------------------------

-- Insert verified doctors
INSERT INTO users (id, email, password_hash, role, full_name, city, state, phone, specialization, qualifications, experience, consultation_fee, is_verified, verification_status) VALUES
('d1', 'drsharma@example.com', 'mock_hash', 'doctor', 'Dr. Rajesh Sharma', 'Mumbai', 'Maharashtra', '+91 98765 43210', 'Cardiologist', 'MBBS, MD, DM Cardiology', 15, 1000.00, 1, 'verified'),
('d2', 'drpatel@example.com', 'mock_hash', 'doctor', 'Dr. Priya Patel', 'Mumbai', 'Maharashtra', '+91 98765 43211', 'Pediatrician', 'MBBS, MD Pediatrics', 10, 800.00, 1, 'verified');

-- Insert pending doctor (for Admin to approve)
INSERT INTO users (id, email, password_hash, role, full_name, city, state, specialization, qualifications, experience, consultation_fee, is_verified, verification_status, certificate_filename) VALUES
('d4', 'newdoc@example.com', 'mock_hash', 'doctor', 'Dr. Neha Singh', 'Delhi', 'Delhi', 'Dermatologist', 'MBBS, MD Dermatology', 5, 700.00, 0, 'under_review', 'certificate_d4.pdf');

-- Insert patients
INSERT INTO users (id, email, password_hash, role, full_name, city, state, phone, age, gender, is_verified, verification_status) VALUES
('p1', 'rohan@example.com', 'mock_hash', 'patient', 'Rohan Mehta', 'Mumbai', 'Maharashtra', '+91 98765 43216', 35, 'Male', 1, 'verified'),
('p2', 'sneha@example.com', 'mock_hash', 'patient', 'Sneha Desai', 'Pune', 'Maharashtra', '+91 98765 43217', 28, 'Female', 1, 'verified');

-- Insert admin
INSERT INTO users (id, email, password_hash, role, full_name, city, state, is_verified, verification_status) VALUES
('a1', 'admin@mediwave.com', 'mock_hash', 'admin', 'System Administrator', 'Mumbai', 'Maharashtra', 1, 'verified');

-- Insert doctor schedules (d1, d2 are verified)
INSERT INTO doctor_schedule (id, doctor_id, day_of_week, start_time, end_time) VALUES
('s1', 'd1', 1, '09:00', '13:00'), -- Monday
('s2', 'd1', 2, '09:00', '13:00'), -- Tuesday
('s4', 'd2', 3, '10:00', '14:00'), -- Wednesday
('s5', 'd2', 5, '10:00', '14:00'); -- Friday

-- Insert sample appointments
-- apt1: Completed past appointment (to show up in history)
INSERT INTO appointments (id, patient_id, doctor_id, requested_date, requested_time, scheduled_time, symptoms, diagnosis, has_prescription, status, consultation_fee) VALUES
('apt1', 'p1', 'd1', '2025-11-10', '09:30', '2025-11-10 09:30:00', 'Chest pain', 'Mild acid reflux', 1, 'completed', 1000.00);

-- apt2: Pending appointment request (for doctor to accept)
INSERT INTO appointments (id, patient_id, doctor_id, requested_date, requested_time, symptoms, status, consultation_fee) VALUES
('apt2', 'p2', 'd2', '2025-11-20', '11:00', 'High fever and cold symptoms', 'pending_acceptance', 0.00);

-- apt3: Scheduled appointment (for patient and doctor dashboard)
INSERT INTO appointments (id, patient_id, doctor_id, requested_date, requested_time, scheduled_time, symptoms, status, consultation_fee) VALUES
('apt3', 'p1', 'd1', '2025-11-19', '11:00', '2025-11-19 11:30:00', 'Routine checkup', 'scheduled', 1000.00);


-- Insert sample prescriptions (Linked to completed apt1 for history)
INSERT INTO prescriptions (id, appointment_id, patient_id, doctor_id, medicine_name, dosage, frequency, timing, duration, instructions) VALUES
(
    'p_med1', 'apt1', 'p1', 'd1', 'Omeprazole', '20mg', 'Once daily', 'Before Breakfast', '14 days', 'Take with a glass of water.'
);

-- Insert sample report requests (Linked to completed apt1 for history)
INSERT INTO medical_reports (id, patient_id, doctor_id, appointment_id, report_type, report_name, instructions, due_date, status) VALUES
(
    'r_req1', 'p1', 'd1', 'apt1', 'Blood Test', 'CBC and LFT', 'Must be done before next visit.', '2025-12-01', 'requested'
);


-- --------------------------------------------------------
-- Indexes (for performance)
-- --------------------------------------------------------
CREATE INDEX idx_users_role ON users (role);
CREATE INDEX idx_users_specialization ON users (specialization);
CREATE INDEX idx_appointments_doctor_date ON appointments (doctor_id, requested_date);
CREATE INDEX idx_appointments_patient ON appointments (patient_id);
CREATE INDEX idx_appointments_status ON appointments (status);
CREATE INDEX idx_verification_logs_doctor ON verification_logs (doctor_id);