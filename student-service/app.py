from flask import Flask, request, jsonify
import os
import psycopg2
from psycopg2.extras import RealDictCursor
import logging

app = Flask(__name__)
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

# Database configuration from environment variables
DB_CONFIG = {
    'host': os.getenv('DB_HOST', 'localhost'),
    'port': int(os.getenv('DB_PORT', 5432)),
    'user': os.getenv('DB_USER', 'postgres'),
    'password': os.getenv('DB_PASSWORD', ''),
    'database': os.getenv('DB_NAME', 'student_db')
}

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
                CREATE TABLE IF NOT EXISTS students (
                    id SERIAL PRIMARY KEY,
                    name VARCHAR(255) NOT NULL,
                    email VARCHAR(255) UNIQUE NOT NULL,
                    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
                )
            """)
            connection.commit()
            logger.info("Database initialized successfully")
        except Exception as e:
            logger.error(f"Error initializing database: {e}")
        finally:
            cursor.close()
            connection.close()

@app.route('/health', methods=['GET'])
def health():
    """Health check endpoint"""
    return jsonify({'status': 'healthy', 'service': 'student-service'}), 200

@app.route('/students', methods=['POST'])
def create_student():
    """Create a new student"""
    try:
        data = request.get_json()
        if not data or 'name' not in data or 'email' not in data:
            return jsonify({'error': 'Name and email are required'}), 400
        
        connection = get_db_connection()
        if not connection:
            return jsonify({'error': 'Database connection failed'}), 500
        
        cursor = connection.cursor()
        cursor.execute(
            "INSERT INTO students (name, email) VALUES (%s, %s) RETURNING id",
            (data['name'], data['email'])
        )
        student_id = cursor.fetchone()[0]
        connection.commit()
        cursor.close()
        connection.close()
        
        logger.info(f"Student created with ID: {student_id}")
        return jsonify({'id': student_id, 'name': data['name'], 'email': data['email']}), 201
    except Exception as e:
        logger.error(f"Error creating student: {e}")
        return jsonify({'error': str(e)}), 500

@app.route('/students', methods=['GET'])
def get_students():
    """Get all students"""
    try:
        connection = get_db_connection()
        if not connection:
            return jsonify({'error': 'Database connection failed'}), 500
        
        cursor = connection.cursor(cursor_factory=RealDictCursor)
        cursor.execute("SELECT id, name, email, created_at FROM students")
        students = cursor.fetchall()
        cursor.close()
        connection.close()
        
        return jsonify([dict(row) for row in students]), 200
    except Exception as e:
        logger.error(f"Error fetching students: {e}")
        return jsonify({'error': str(e)}), 500

@app.route('/students/<int:student_id>', methods=['GET'])
def get_student(student_id):
    """Get a specific student by ID"""
    try:
        connection = get_db_connection()
        if not connection:
            return jsonify({'error': 'Database connection failed'}), 500
        
        cursor = connection.cursor(cursor_factory=RealDictCursor)
        cursor.execute("SELECT id, name, email, created_at FROM students WHERE id = %s", (student_id,))
        student = cursor.fetchone()
        cursor.close()
        connection.close()
        
        if not student:
            return jsonify({'error': 'Student not found'}), 404
        
        return jsonify(dict(student)), 200
    except Exception as e:
        logger.error(f"Error fetching student: {e}")
        return jsonify({'error': str(e)}), 500

@app.route('/students/<int:student_id>', methods=['PUT'])
def update_student(student_id):
    """Update a student"""
    try:
        data = request.get_json()
        if not data:
            return jsonify({'error': 'No data provided'}), 400
        
        connection = get_db_connection()
        if not connection:
            return jsonify({'error': 'Database connection failed'}), 500
        
        cursor = connection.cursor()
        updates = []
        values = []
        
        if 'name' in data:
            updates.append("name = %s")
            values.append(data['name'])
        if 'email' in data:
            updates.append("email = %s")
            values.append(data['email'])
        
        if not updates:
            return jsonify({'error': 'No fields to update'}), 400
        
        values.append(student_id)
        query = f"UPDATE students SET {', '.join(updates)} WHERE id = %s"
        cursor.execute(query, values)
        connection.commit()
        cursor.close()
        connection.close()
        
        logger.info(f"Student {student_id} updated")
        return jsonify({'message': 'Student updated successfully'}), 200
    except Exception as e:
        logger.error(f"Error updating student: {e}")
        return jsonify({'error': str(e)}), 500

@app.route('/students/<int:student_id>', methods=['DELETE'])
def delete_student(student_id):
    """Delete a student"""
    try:
        connection = get_db_connection()
        if not connection:
            return jsonify({'error': 'Database connection failed'}), 500
        
        cursor = connection.cursor()
        cursor.execute("DELETE FROM students WHERE id = %s", (student_id,))
        connection.commit()
        affected_rows = cursor.rowcount
        cursor.close()
        connection.close()
        
        if affected_rows == 0:
            return jsonify({'error': 'Student not found'}), 404
        
        logger.info(f"Student {student_id} deleted")
        return jsonify({'message': 'Student deleted successfully'}), 200
    except Exception as e:
        logger.error(f"Error deleting student: {e}")
        return jsonify({'error': str(e)}), 500

if __name__ == '__main__':
    init_db()
    port = int(os.getenv('PORT', 5000))
    app.run(host='0.0.0.0', port=port, debug=False)
