# scheduler.py
import psycopg2
import random
from datetime import datetime, timedelta
from typing import List, Dict, Tuple
import time
from collections import defaultdict

class ExamScheduler:
    def __init__(self, db_connection):
        self.conn = db_connection
        self.cur = self.conn.cursor()
        
    def clear_existing_schedule(self):
        """Clear existing exam schedule"""
        self.cur.execute("DELETE FROM examens")
        self.cur.execute("DELETE FROM surveillance")
        self.cur.execute("UPDATE professeurs SET charge_surveillance = 0")
        self.conn.commit()
    
    def get_constraints(self):
        """Get scheduling constraints"""
        constraints = {
            'exam_start_hour': 8,
            'exam_end_hour': 18,
            'exam_duration': 120,  # minutes
            'break_between_exams': 30,  # minutes
            'max_exams_per_day_per_student': 1,
            'max_exams_per_day_per_prof': 3,
            'exam_days': 14,  # 2 weeks
            'sessions_per_day': 2  # morning and afternoon
        }
        return constraints
    
    def get_modules_to_schedule(self):
        """Get all modules that need exams scheduled"""
        self.cur.execute("""
            SELECT m.id, m.code, m.nom, m.nb_etudiants, 
                   m.formation_id, f.dept_id, m.prof_id
            FROM modules m
            JOIN formations f ON m.formation_id = f.id
            WHERE m.nb_etudiants > 0
            ORDER BY m.nb_etudiants DESC
        """)
        return self.cur.fetchall()
    
    def get_available_rooms(self, date_time, duration_minutes=120):
        """Get rooms available at given time"""
        end_time = date_time + timedelta(minutes=duration_minutes)
        
        self.cur.execute("""
            SELECT l.id, l.nom, l.capacite, l.type, l.batiment
            FROM lieu_examen l
            WHERE l.is_active = TRUE
            AND l.id NOT IN (
                SELECT e.salle_id 
                FROM examens e
                WHERE NOT (
                    e.date_heure + INTERVAL '1 minute' * e.duree_minutes <= %s
                    OR e.date_heure >= %s
                )
            )
            ORDER BY l.capacite DESC
        """, (date_time, end_time))
        
        return self.cur.fetchall()
    
    def get_available_professors(self, dept_id, date_time, duration_minutes=120):
        """Get professors available at given time, prioritizing department"""
        end_time = date_time + timedelta(minutes=duration_minutes)
        
        # First try professors from same department
        self.cur.execute("""
            SELECT p.id, p.nom, p.prenom, p.charge_surveillance
            FROM professeurs p
            WHERE p.dept_id = %s
            AND p.id NOT IN (
                SELECT e.prof_surveillant 
                FROM examens e
                WHERE NOT (
                    e.date_heure + INTERVAL '1 minute' * e.duree_minutes <= %s
                    OR e.date_vere >= %s
                )
            )
            ORDER BY p.charge_surveillance ASC
            LIMIT 5
        """, (dept_id, date_time, end_time))
        
        same_dept_profs = self.cur.fetchall()
        
        if same_dept_profs:
            return same_dept_profs
        
        # If no same dept professors available, try others
        self.cur.execute("""
            SELECT p.id, p.nom, p.prenom, p.charge_surveillance
            FROM professeurs p
            WHERE p.id NOT IN (
                SELECT e.prof_surveillant 
                FROM examens e
                WHERE NOT (
                    e.date_heure + INTERVAL '1 minute' * e.duree_minutes <= %s
                    OR e.date_vere >= %s
                )
            )
            ORDER BY p.charge_surveillance ASC
            LIMIT 10
        """, (date_time, end_time))
        
        return self.cur.fetchall()
    
    def check_student_conflicts(self, module_id, date_time):
        """Check if students have other exams at same time"""
        self.cur.execute("""
            SELECT COUNT(DISTINCT i.etudiant_id)
            FROM inscriptions i
            WHERE i.module_id = %s
            AND i.etudiant_id IN (
                SELECT i2.etudiant_id
                FROM inscriptions i2
                JOIN examens e ON i2.module_id = e.module_id
                WHERE e.date_heure::date = %s::date
            )
        """, (module_id, date_time))
        
        return self.cur.fetchone()[0]
    
    def generate_schedule(self):
        """Main scheduling algorithm"""
        print("🚀 Generating exam schedule...")
        start_time = time.time()
        
        self.clear_existing_schedule()
        constraints = self.get_constraints()
        modules = self.get_modules_to_schedule()
        
        # Generate exam dates (2 weeks, 2 sessions per day)
        base_date = datetime.now().replace(hour=8, minute=0, second=0, microsecond=0)
        exam_dates = []
        
        for day in range(constraints['exam_days']):
            current_date = base_date + timedelta(days=day)
            # Morning session
            exam_dates.append(current_date.replace(hour=8, minute=0))
            # Afternoon session
            exam_dates.append(current_date.replace(hour=14, minute=0))
        
        scheduled_exams = 0
        failed_modules = []
        
        # Sort modules by difficulty (largest groups first)
        for module in modules:
            (module_id, code, nom, nb_etudiants, 
             formation_id, dept_id, prof_id) = module
            
            print(f"Scheduling {code} ({nb_etudiants} students)...")
            
            scheduled = False
            
            for exam_date in exam_dates:
                if scheduled:
                    break
                    
                # Check student conflicts (max 1 exam per day)
                conflicting_students = self.check_student_conflicts(module_id, exam_date)
                if conflicting_students > 0:
                    continue
                
                # Find suitable room
                rooms = self.get_available_rooms(exam_date, constraints['exam_duration'])
                suitable_room = None
                
                for room in rooms:
                    room_id, room_name, capacity, room_type, building = room
                    if capacity >= nb_etudiants:
                        # For small groups (<20), don't use amphitheaters
                        if nb_etudiants <= 20 and room_type == 'amphi':
                            continue
                        suitable_room = room
                        break
                
                if not suitable_room:
                    continue
                
                # Find available professor
                profs = self.get_available_professors(dept_id, exam_date, 
                                                     constraints['exam_duration'])
                
                if not profs:
                    continue
                
                # Select professor with least surveillance load
                prof = min(profs, key=lambda x: x[3])
                prof_id_selected = prof[0]
                
                # Schedule the exam
                try:
                    self.cur.execute("""
                        INSERT INTO examens 
                        (module_id, prof_surveillant, salle_id, date_heure, duree_minutes)
                        VALUES (%s, %s, %s, %s, %s)
                        RETURNING id
                    """, (module_id, prof_id_selected, suitable_room[0], 
                          exam_date, constraints['exam_duration']))
                    
                    exam_id = self.cur.fetchone()[0]
                    
                    # Update professor's surveillance count
                    self.cur.execute("""
                        UPDATE professeurs 
                        SET charge_surveillance = charge_surveillance + 1
                        WHERE id = %s
                    """, (prof_id_selected,))
                    
                    scheduled_exams += 1
                    scheduled = True
                    
                    if scheduled_exams % 10 == 0:
                        print(f"  Progress: {scheduled_exams}/{len(modules)} exams scheduled")
                    
                except Exception as e:
                    print(f"  Error scheduling {code}: {e}")
                    continue
        
        self.conn.commit()
        
        end_time = time.time()
        duration = end_time - start_time
        
        print(f"\n✅ Schedule generated in {duration:.2f} seconds")
        print(f"📊 Scheduled {scheduled_exams}/{len(modules)} exams")
        
        if failed_modules:
            print(f"⚠️ Failed to schedule {len(failed_modules)} modules")
        
        return duration, scheduled_exams, len(modules)
    
    def balance_surveillance(self):
        """Balance surveillance loads among professors"""
        print("\n⚖️ Balancing surveillance loads...")
        
        # Get current loads
        self.cur.execute("""
            SELECT p.id, p.nom, p.prenom, p.charge_surveillance,
                   AVG(p.charge_surveillance) OVER() as avg_load
            FROM professeurs p
            WHERE p.charge_surveillance > 0
        """)
        
        loads = self.cur.fetchall()
        avg_load = loads[0][4] if loads else 0
        
        # Get exams that can be reassigned
        self.cur.execute("""
            SELECT e.id, e.date_heure, m.dept_id
            FROM examens e
            JOIN modules m ON e.module_id = m.id
            JOIN formations f ON m.formation_id = f.id
            WHERE e.date_heure > NOW()
            ORDER BY e.date_heure
        """)
        
        exams = self.cur.fetchall()
        
        reassignments = 0
        for exam_id, exam_date, dept_id in exams:
            # Find less loaded professor from same department
            self.cur.execute("""
                SELECT p.id, p.charge_surveillance
                FROM professeurs p
                WHERE p.dept_id = %s
                AND p.id NOT IN (
                    SELECT prof_surveillant 
                    FROM examens e2
                    WHERE NOT (
                        e2.date_heure + INTERVAL '1 minute' * e2.duree_minutes <= %s
                        OR e2.date_vere >= %s
                    )
                )
                ORDER BY p.charge_surveillance ASC
                LIMIT 1
            """, (dept_id, exam_date, exam_date))
            
            new_prof = self.cur.fetchone()
            
            if new_prof:
                new_prof_id, new_load = new_prof
                
                # Get current professor
                self.cur.execute("""
                    SELECT prof_surveillant FROM examens WHERE id = %s
                """, (exam_id,))
                
                old_prof_id = self.cur.fetchone()[0]
                
                if new_prof_id != old_prof_id and new_load < avg_load:
                    # Reassign
                    self.cur.execute("""
                        UPDATE examens 
                        SET prof_surveillant = %s
                        WHERE id = %s
                    """, (new_prof_id, exam_id))
                    
                    # Update loads
                    self.cur.execute("""
                        UPDATE professeurs 
                        SET charge_surveillance = charge_surveillance - 1
                        WHERE id = %s
                    """, (old_prof_id,))
                    
                    self.cur.execute("""
                        UPDATE professeurs 
                        SET charge_surveillance = charge_surveillance + 1
                        WHERE id = %s
                    """, (new_prof_id,))
                    
                    reassignments += 1
        
        self.conn.commit()
        print(f"✅ Balanced {reassignments} surveillance assignments")
        
    def detect_conflicts(self):
        """Detect scheduling conflicts"""
        print("\n🔍 Detecting conflicts...")
        
        conflicts = []
        
        # 1. Room double-booking (should be prevented by constraint)
        self.cur.execute("""
            SELECT e1.id as exam1, e2.id as exam2, e1.salle_id, e1.date_heure
            FROM examens e1
            JOIN examens e2 ON e1.salle_id = e2.salle_id 
                AND e1.id < e2.id
                AND NOT (
                    e1.date_heure + INTERVAL '1 minute' * e1.duree_minutes <= e2.date_heure
                    OR e2.date_heure + INTERVAL '1 minute' * e2.duree_minutes <= e1.date_heure
                )
        """)
        
        room_conflicts = self.cur.fetchall()
        if room_conflicts:
            conflicts.append(("Room conflicts", len(room_conflicts)))
        
        # 2. Professor double-booking
        self.cur.execute("""
            SELECT e1.id as exam1, e2.id as exam2, e1.prof_surveillant, e1.date_heure
            FROM examens e1
            JOIN examens e2 ON e1.prof_surveillant = e2.prof_surveillant 
                AND e1.id < e2.id
                AND NOT (
                    e1.date_heure + INTERVAL '1 minute' * e1.duree_minutes <= e2.date_heure
                    OR e2.date_heure + INTERVAL '1 minute' * e2.duree_minutes <= e1.date_heure
                )
        """)
        
        prof_conflicts = self.cur.fetchall()
        if prof_conflicts:
            conflicts.append(("Professor conflicts", len(prof_conflicts)))
        
        # 3. Student with multiple exams same day
        self.cur.execute("""
            SELECT COUNT(DISTINCT s.etudiant_id)
            FROM (
                SELECT i.etudiant_id, e.date_heure::date as exam_date
                FROM inscriptions i
                JOIN examens e ON i.module_id = e.module_id
                GROUP BY i.etudiant_id, e.date_heure::date
                HAVING COUNT(*) > 1
            ) s
        """)
        
        student_conflicts = self.cur.fetchone()[0]
        if student_conflicts > 0:
            conflicts.append(("Student daily conflicts", student_conflicts))
        
        # 4. Capacity issues
        self.cur.execute("""
            SELECT COUNT(*)
            FROM examens e
            JOIN modules m ON e.module_id = m.id
            JOIN lieu_examen l ON e.salle_id = l.id
            WHERE m.nb_etudiants > l.capacite
        """)
        
        capacity_issues = self.cur.fetchone()[0]
        if capacity_issues > 0:
            conflicts.append(("Capacity issues", capacity_issues))
        
        # 5. Professor overload (more than 3 per day)
        self.cur.execute("""
            SELECT COUNT(DISTINCT p.id)
            FROM (
                SELECT prof_surveillant, date_heure::date as exam_date
                FROM examens
                GROUP BY prof_surveillant, date_heure::date
                HAVING COUNT(*) > 3
            ) overload
            JOIN professeurs p ON overload.prof_surveillant = p.id
        """)
        
        prof_overload = self.cur.fetchone()[0]
        if prof_overload > 0:
            conflicts.append(("Professor overload", prof_overload))
        
        print("📊 Conflict Report:")
        for conflict_type, count in conflicts:
            print(f"  {conflict_type}: {count}")
        
        return conflicts