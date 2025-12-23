# performance_test.py
import time
import psycopg2
import statistics
from tabulate import tabulate

def benchmark_queries():
    """Benchmark critical queries"""
    conn = psycopg2.connect(
        dbname="exam_platform",
        user="postgres",
        password="yassinopostgresql",
        host="localhost"
    )
    cur = conn.cursor()
    
    queries = [
        ("Q1: Get all exams", """
            SELECT e.*, m.nom as module_nom, l.nom as salle_nom
            FROM examens e
            JOIN modules m ON e.module_id = m.id
            JOIN lieu_examen l ON e.salle_id = l.id
            ORDER BY e.date_heure
            LIMIT 1000
        """),
        
        ("Q2: Student conflicts check", """
            SELECT COUNT(DISTINCT i.etudiant_id)
            FROM inscriptions i
            JOIN examens e1 ON i.module_id = e1.module_id
            JOIN examens e2 ON i.module_id = e2.module_id
            WHERE e1.id != e2.id
            AND DATE(e1.date_heure) = DATE(e2.date_heure)
            AND e1.date_heure < e2.date_heure
            LIMIT 100
        """),
        
        ("Q3: Room availability", """
            SELECT l.*
            FROM lieu_examen l
            WHERE l.is_active = TRUE
            AND l.capacite >= 50
            AND l.id NOT IN (
                SELECT salle_id 
                FROM examens 
                WHERE date_heure BETWEEN NOW() AND NOW() + INTERVAL '2 hours'
            )
        """),
        
        ("Q4: Department statistics", """
            SELECT d.nom, 
                   COUNT(DISTINCT e.id) as exams,
                   COUNT(DISTINCT m.id) as modules,
                   COUNT(DISTINCT p.id) as professors,
                   COUNT(DISTINCT et.id) as students
            FROM departements d
            LEFT JOIN formations f ON d.id = f.dept_id
            LEFT JOIN modules m ON f.id = m.formation_id
            LEFT JOIN examens e ON m.id = e.module_id
            LEFT JOIN professeurs p ON d.id = p.dept_id
            LEFT JOIN etudiants et ON f.id = et.formation_id
            GROUP BY d.id, d.nom
        """),
        
        ("Q5: Find professor conflicts", """
            SELECT p.nom, p.prenom, COUNT(e.id) as exams_per_day, e.date_heure::date
            FROM professeurs p
            JOIN examens e ON p.id = e.prof_surveillant
            GROUP BY p.id, p.nom, p.prenom, e.date_heure::date
            HAVING COUNT(e.id) > 3
        """)
    ]
    
    results = []
    
    for query_name, query_sql in queries:
        times = []
        for _ in range(5):  # Run 5 times for average
            start = time.time()
            cur.execute(query_sql)
            cur.fetchall()
            times.append(time.time() - start)
        
        avg_time = statistics.mean(times)
        results.append([query_name, f"{avg_time:.4f}s", f"{min(times):.4f}s", f"{max(times):.4f}s"])
    
    print("\n" + "="*60)
    print("PERFORMANCE BENCHMARK RESULTS")
    print("="*60)
    print(tabulate(results, headers=["Query", "Avg Time", "Min Time", "Max Time"], tablefmt="grid"))
    
    # Test full schedule generation
    print("\n" + "="*60)
    print("SCHEDULE GENERATION PERFORMANCE")
    print("="*60)
    
    from scheduler import ExamScheduler
    scheduler = ExamScheduler(conn)
    
    gen_times = []
    for i in range(3):  # Run 3 times
        print(f"\nRun {i+1}/3...")
        start = time.time()
        duration, scheduled, total = scheduler.generate_schedule()
        gen_times.append(time.time() - start)
        print(f"  Generated {scheduled}/{total} exams in {duration:.2f}s")
    
    print(f"\n📊 Schedule Generation Summary:")
    print(f"  Average time: {statistics.mean(gen_times):.2f}s")
    print(f"  Minimum time: {min(gen_times):.2f}s")
    print(f"  Maximum time: {max(gen_times):.2f}s")
    
    if statistics.mean(gen_times) < 45:
        print("✅ GOAL ACHIEVED: Schedule generated in less than 45 seconds!")
    else:
        print("⚠️ Goal not achieved: Generation time exceeds 45 seconds")
    
    cur.close()
    conn.close()

if __name__ == "__main__":
    benchmark_queries()