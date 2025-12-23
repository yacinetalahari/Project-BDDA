# app.py
from flask import Flask, jsonify, request
from flask_cors import CORS
import psycopg2
from psycopg2.extras import RealDictCursor
from scheduler import ExamScheduler
import json
from datetime import datetime

app = Flask(__name__)
CORS(app)

def get_db_connection():
    conn = psycopg2.connect(
        dbname="exam_platform",
        user="postgres",
        password="yassinopostgresql",
        host="localhost"
    )
    return conn

@app.route('/api/stats', methods=['GET'])
def get_stats():
    """Get platform statistics"""
    conn = get_db_connection()
    cur = conn.cursor(cursor_factory=RealDictCursor)
    
    stats = {}
    
    # Basic counts
    cur.execute("SELECT COUNT(*) as count FROM etudiants")
    stats['total_students'] = cur.fetchone()['count']
    
    cur.execute("SELECT COUNT(*) as count FROM professeurs")
    stats['total_professors'] = cur.fetchone()['count']
    
    cur.execute("SELECT COUNT(*) as count FROM modules")
    stats['total_modules'] = cur.fetchone()['count']
    
    cur.execute("SELECT COUNT(*) as count FROM examens")
    stats['scheduled_exams'] = cur.fetchone()['count']
    
    # Room utilization
    cur.execute("""
        SELECT 
            COUNT(DISTINCT e.salle_id) as used_rooms,
            (SELECT COUNT(*) FROM lieu_examen WHERE is_active = TRUE) as total_rooms,
            ROUND(COUNT(DISTINCT e.salle_id)::DECIMAL / 
                  NULLIF((SELECT COUNT(*) FROM lieu_examen WHERE is_active = TRUE), 0) * 100, 2) as utilization_rate
        FROM examens e
    """)
    room_stats = cur.fetchone()
    stats.update(room_stats)
    
    # Department stats
    cur.execute("""
        SELECT d.nom, COUNT(e.id) as exam_count,
               COUNT(DISTINCT m.id) as module_count,
               COUNT(DISTINCT p.id) as prof_count
        FROM departements d
        LEFT JOIN formations f ON d.id = f.dept_id
        LEFT JOIN modules m ON f.id = m.formation_id
        LEFT JOIN examens e ON m.id = e.module_id
        LEFT JOIN professeurs p ON d.id = p.dept_id
        GROUP BY d.id, d.nom
        ORDER BY exam_count DESC
    """)
    stats['department_stats'] = cur.fetchall()
    
    cur.close()
    conn.close()
    
    return jsonify(stats)

@app.route('/api/schedule/generate', methods=['POST'])
def generate_schedule():
    """Generate new exam schedule"""
    conn = get_db_connection()
    scheduler = ExamScheduler(conn)
    
    try:
        duration, scheduled, total = scheduler.generate_schedule()
        scheduler.balance_surveillance()
        conflicts = scheduler.detect_conflicts()
        
        return jsonify({
            'success': True,
            'duration': duration,
            'scheduled': scheduled,
            'total': total,
            'coverage': f"{(scheduled/total*100):.1f}%" if total > 0 else "0%",
            'conflicts': conflicts
        })
    except Exception as e:
        return jsonify({
            'success': False,
            'error': str(e)
        }), 500

@app.route('/api/exams', methods=['GET'])
def get_exams():
    """Get exams with filters"""
    department = request.args.get('department')
    formation = request.args.get('formation')
    date = request.args.get('date')
    
    conn = get_db_connection()
    cur = conn.cursor(cursor_factory=RealDictCursor)
    
    query = """
        SELECT e.id, e.date_heure, e.duree_minutes, e.etat,
               m.code as module_code, m.nom as module_nom,
               l.nom as salle_nom, l.capacite, l.type as salle_type,
               p.nom as prof_nom, p.prenom as prof_prenom,
               d.nom as departement, f.nom as formation_nom
        FROM examens e
        JOIN modules m ON e.module_id = m.id
        JOIN formations f ON m.formation_id = f.id
        JOIN departements d ON f.dept_id = d.id
        JOIN lieu_examen l ON e.salle_id = l.id
        JOIN professeurs p ON e.prof_surveillant = p.id
        WHERE 1=1
    """
    
    params = []
    
    if department:
        query += " AND d.id = %s"
        params.append(department)
    
    if formation:
        query += " AND f.id = %s"
        params.append(formation)
    
    if date:
        query += " AND e.date_heure::date = %s"
        params.append(date)
    
    query += " ORDER BY e.date_heure"
    
    cur.execute(query, params)
    exams = cur.fetchall()
    
    cur.close()
    conn.close()
    
    return jsonify(exams)

@app.route('/api/conflicts', methods=['GET'])
def get_conflicts():
    """Get detailed conflicts"""
    conn = get_db_connection()
    scheduler = ExamScheduler(conn)
    conflicts = scheduler.detect_conflicts()
    
    return jsonify(conflicts)

@app.route('/api/student/<int:student_id>/schedule', methods=['GET'])
def get_student_schedule(student_id):
    """Get schedule for specific student"""
    conn = get_db_connection()
    cur = conn.cursor(cursor_factory=RealDictCursor)
    
    cur.execute("""
        SELECT e.date_heure, e.duree_minutes,
               m.code, m.nom as module_nom,
               l.nom as salle, l.batiment,
               p.nom as prof_nom, p.prenom as prof_prenom
        FROM inscriptions i
        JOIN examens e ON i.module_id = e.module_id
        JOIN modules m ON i.module_id = m.id
        JOIN lieu_examen l ON e.salle_id = l.id
        JOIN professeurs p ON e.prof_surveillant = p.id
        WHERE i.etudiant_id = %s
        ORDER BY e.date_heure
    """, (student_id,))
    
    schedule = cur.fetchall()
    
    # Get student info
    cur.execute("""
        SELECT et.nom, et.prenom, et.email, f.nom as formation, d.nom as departement
        FROM etudiants et
        JOIN formations f ON et.formation_id = f.id
        JOIN departements d ON f.dept_id = d.id
        WHERE et.id = %s
    """, (student_id,))
    
    student_info = cur.fetchone()
    
    cur.close()
    conn.close()
    
    return jsonify({
        'student': student_info,
        'schedule': schedule,
        'exam_count': len(schedule)
    })

if __name__ == '__main__':
    app.run(debug=True, port=5000)