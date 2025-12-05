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
    'database': os.getenv('DB_NAME', 'course_db')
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
                CREATE TABLE IF NOT EXISTS courses (
                    id SERIAL PRIMARY KEY,
                    title VARCHAR(255) NOT NULL,
                    description TEXT,
                    instructor VARCHAR(255),
                    credits INTEGER,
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
    return jsonify({'status': 'healthy', 'service': 'course-service'}), 200

@app.route('/courses', methods=['POST'])
def create_course():
    """Create a new course"""
    try:
        data = request.get_json()
        if not data or 'title' not in data:
            return jsonify({'error': 'Title is required'}), 400
        
        connection = get_db_connection()
        if not connection:
            return jsonify({'error': 'Database connection failed'}), 500
        
        cursor = connection.cursor()
        cursor.execute(
            "INSERT INTO courses (title, description, instructor, credits) VALUES (%s, %s, %s, %s) RETURNING id",
            (data.get('title'), data.get('description', ''), data.get('instructor', ''), data.get('credits'))
        )
        course_id = cursor.fetchone()[0]
        connection.commit()
        cursor.close()
        connection.close()
        
        logger.info(f"Course created with ID: {course_id}")
        return jsonify({
            'id': course_id,
            'title': data['title'],
            'description': data.get('description', ''),
            'instructor': data.get('instructor', ''),
            'credits': data.get('credits')
        }), 201
    except Exception as e:
        logger.error(f"Error creating course: {e}")
        return jsonify({'error': str(e)}), 500

@app.route('/courses', methods=['GET'])
def get_courses():
    """Get all courses"""
    try:
        connection = get_db_connection()
        if not connection:
            return jsonify({'error': 'Database connection failed'}), 500
        
        cursor = connection.cursor(cursor_factory=RealDictCursor)
        cursor.execute("SELECT id, title, description, instructor, credits, created_at FROM courses")
        courses = cursor.fetchall()
        cursor.close()
        connection.close()
        
        return jsonify([dict(row) for row in courses]), 200
    except Exception as e:
        logger.error(f"Error fetching courses: {e}")
        return jsonify({'error': str(e)}), 500

@app.route('/courses/<int:course_id>', methods=['GET'])
def get_course(course_id):
    """Get a specific course by ID"""
    try:
        connection = get_db_connection()
        if not connection:
            return jsonify({'error': 'Database connection failed'}), 500
        
        cursor = connection.cursor(cursor_factory=RealDictCursor)
        cursor.execute("SELECT id, title, description, instructor, credits, created_at FROM courses WHERE id = %s", (course_id,))
        course = cursor.fetchone()
        cursor.close()
        connection.close()
        
        if not course:
            return jsonify({'error': 'Course not found'}), 404
        
        return jsonify(dict(course)), 200
    except Exception as e:
        logger.error(f"Error fetching course: {e}")
        return jsonify({'error': str(e)}), 500

@app.route('/courses/<int:course_id>', methods=['PUT'])
def update_course(course_id):
    """Update a course"""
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
        
        if 'title' in data:
            updates.append("title = %s")
            values.append(data['title'])
        if 'description' in data:
            updates.append("description = %s")
            values.append(data['description'])
        if 'instructor' in data:
            updates.append("instructor = %s")
            values.append(data['instructor'])
        if 'credits' in data:
            updates.append("credits = %s")
            values.append(data['credits'])
        
        if not updates:
            return jsonify({'error': 'No fields to update'}), 400
        
        values.append(course_id)
        query = f"UPDATE courses SET {', '.join(updates)} WHERE id = %s"
        cursor.execute(query, values)
        connection.commit()
        cursor.close()
        connection.close()
        
        logger.info(f"Course {course_id} updated")
        return jsonify({'message': 'Course updated successfully'}), 200
    except Exception as e:
        logger.error(f"Error updating course: {e}")
        return jsonify({'error': str(e)}), 500

@app.route('/courses/<int:course_id>', methods=['DELETE'])
def delete_course(course_id):
    """Delete a course"""
    try:
        connection = get_db_connection()
        if not connection:
            return jsonify({'error': 'Database connection failed'}), 500
        
        cursor = connection.cursor()
        cursor.execute("DELETE FROM courses WHERE id = %s", (course_id,))
        connection.commit()
        affected_rows = cursor.rowcount
        cursor.close()
        connection.close()
        
        if affected_rows == 0:
            return jsonify({'error': 'Course not found'}), 404
        
        logger.info(f"Course {course_id} deleted")
        return jsonify({'message': 'Course deleted successfully'}), 200
    except Exception as e:
        logger.error(f"Error deleting course: {e}")
        return jsonify({'error': str(e)}), 500

if __name__ == '__main__':
    init_db()
    port = int(os.getenv('PORT', 5001))
    app.run(host='0.0.0.0', port=port, debug=False)
