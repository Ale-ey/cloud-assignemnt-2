from flask import Flask, request, jsonify
import os
import psycopg2
from psycopg2.extras import RealDictCursor
import logging
import requests

app = Flask(__name__)
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

# Database configuration from environment variables
DB_CONFIG = {
    'host': os.getenv('DB_HOST', 'localhost'),
    'port': int(os.getenv('DB_PORT', 5432)),
    'user': os.getenv('DB_USER', 'postgres'),
    'password': os.getenv('DB_PASSWORD', ''),
    'database': os.getenv('DB_NAME', 'enrollment_db')
}

# Service URLs from environment variables
STUDENT_SERVICE_URL = os.getenv('STUDENT_SERVICE_URL', 'http://student-service:5000')
COURSE_SERVICE_URL = os.getenv('COURSE_SERVICE_URL', 'http://course-service:5001')

def get_db_connection():
    """Create and return database connection"""
    try:
        connection = psycopg2.connect(**DB_CONFIG)
        return connection
    except Exception as e:
        logger.error(f"Error connecting to database: {e}")
        return None

def init_db():
    """Initialize database tables"""
    connection = get_db_connection()
    if connection:
        try:
            cursor = connection.cursor()
            cursor.execute("""
                CREATE TABLE IF NOT EXISTS enrollments (
                    id SERIAL PRIMARY KEY,
                    student_id INTEGER NOT NULL,
                    course_id INTEGER NOT NULL,
                    enrolled_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                    UNIQUE (student_id, course_id)
                )
            """)
            connection.commit()
            logger.info("Database initialized successfully")
        except Exception as e:
            logger.error(f"Error initializing database: {e}")
        finally:
            cursor.close()
            connection.close()

def check_student_exists(student_id):
    """Check if student exists in student service"""
    try:
        response = requests.get(f"{STUDENT_SERVICE_URL}/students/{student_id}", timeout=5)
        return response.status_code == 200
    except Exception as e:
        logger.error(f"Error checking student: {e}")
        return False

def check_course_exists(course_id):
    """Check if course exists in course service"""
    try:
        response = requests.get(f"{COURSE_SERVICE_URL}/courses/{course_id}", timeout=5)
        return response.status_code == 200
    except Exception as e:
        logger.error(f"Error checking course: {e}")
        return False

@app.route('/health', methods=['GET'])
def health():
    """Health check endpoint"""
    return jsonify({'status': 'healthy', 'service': 'enrollment-service'}), 200

@app.route('/enrollments', methods=['POST'])
def create_enrollment():
    """Enroll a student in a course"""
    try:
        data = request.get_json()
        if not data or 'student_id' not in data or 'course_id' not in data:
            return jsonify({'error': 'student_id and course_id are required'}), 400
        
        student_id = data['student_id']
        course_id = data['course_id']
        
        # Verify student exists
        if not check_student_exists(student_id):
            return jsonify({'error': 'Student not found'}), 404
        
        # Verify course exists
        if not check_course_exists(course_id):
            return jsonify({'error': 'Course not found'}), 404
        
        connection = get_db_connection()
        if not connection:
            return jsonify({'error': 'Database connection failed'}), 500
        
        cursor = connection.cursor()
        try:
            cursor.execute(
                "INSERT INTO enrollments (student_id, course_id) VALUES (%s, %s) RETURNING id",
                (student_id, course_id)
            )
            enrollment_id = cursor.fetchone()[0]
            connection.commit()
            cursor.close()
            connection.close()
            
            logger.info(f"Enrollment created: Student {student_id} enrolled in Course {course_id}")
            return jsonify({
                'id': enrollment_id,
                'student_id': student_id,
                'course_id': course_id,
                'message': 'Enrollment successful'
            }), 201
        except psycopg2.IntegrityError as e:
            if 'unique' in str(e).lower() or 'duplicate' in str(e).lower():
                return jsonify({'error': 'Student is already enrolled in this course'}), 409
            raise
    except Exception as e:
        logger.error(f"Error creating enrollment: {e}")
        return jsonify({'error': str(e)}), 500

@app.route('/enrollments', methods=['GET'])
def get_enrollments():
    """Get all enrollments"""
    try:
        student_id = request.args.get('student_id', type=int)
        course_id = request.args.get('course_id', type=int)
        
        connection = get_db_connection()
        if not connection:
            return jsonify({'error': 'Database connection failed'}), 500
        
        cursor = connection.cursor(cursor_factory=RealDictCursor)
        
        if student_id:
            cursor.execute(
                "SELECT id, student_id, course_id, enrolled_at FROM enrollments WHERE student_id = %s",
                (student_id,)
            )
        elif course_id:
            cursor.execute(
                "SELECT id, student_id, course_id, enrolled_at FROM enrollments WHERE course_id = %s",
                (course_id,)
            )
        else:
            cursor.execute("SELECT id, student_id, course_id, enrolled_at FROM enrollments")
        
        enrollments = cursor.fetchall()
        cursor.close()
        connection.close()
        
        return jsonify([dict(row) for row in enrollments]), 200
    except Exception as e:
        logger.error(f"Error fetching enrollments: {e}")
        return jsonify({'error': str(e)}), 500

@app.route('/enrollments/<int:enrollment_id>', methods=['GET'])
def get_enrollment(enrollment_id):
    """Get a specific enrollment by ID"""
    try:
        connection = get_db_connection()
        if not connection:
            return jsonify({'error': 'Database connection failed'}), 500
        
        cursor = connection.cursor(cursor_factory=RealDictCursor)
        cursor.execute(
            "SELECT id, student_id, course_id, enrolled_at FROM enrollments WHERE id = %s",
            (enrollment_id,)
        )
        enrollment = cursor.fetchone()
        cursor.close()
        connection.close()
        
        if not enrollment:
            return jsonify({'error': 'Enrollment not found'}), 404
        
        return jsonify(dict(enrollment)), 200
    except Exception as e:
        logger.error(f"Error fetching enrollment: {e}")
        return jsonify({'error': str(e)}), 500

@app.route('/enrollments/<int:enrollment_id>', methods=['DELETE'])
def delete_enrollment(enrollment_id):
    """Delete an enrollment"""
    try:
        connection = get_db_connection()
        if not connection:
            return jsonify({'error': 'Database connection failed'}), 500
        
        cursor = connection.cursor()
        cursor.execute("DELETE FROM enrollments WHERE id = %s", (enrollment_id,))
        connection.commit()
        affected_rows = cursor.rowcount
        cursor.close()
        connection.close()
        
        if affected_rows == 0:
            return jsonify({'error': 'Enrollment not found'}), 404
        
        logger.info(f"Enrollment {enrollment_id} deleted")
        return jsonify({'message': 'Enrollment deleted successfully'}), 200
    except Exception as e:
        logger.error(f"Error deleting enrollment: {e}")
        return jsonify({'error': str(e)}), 500

if __name__ == '__main__':
    init_db()
    port = int(os.getenv('PORT', 5002))
    app.run(host='0.0.0.0', port=port, debug=False)
