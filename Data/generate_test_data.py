# generate_test_data.py
import psycopg2
import random
from datetime import datetime, timedelta
from faker import Faker
import sys

# Install required: pip install psycopg2-binary faker

fake = Faker('fr_FR')


def connect_db():
    return psycopg2.connect(
        dbname="exam_platform",
        user="postgres",
        password="yassinopostgresql",
        host="localhost"
    )


def generate_departments(conn):
    departments = [
        ('Informatique', 'INFO'),
        ('Mathématiques', 'MATH'),
        ('Physique', 'PHYS'),
        ('Chimie', 'CHIM'),
        ('Biologie', 'BIO'),
        ('Économie', 'ECO'),
        ('Droit', 'DROIT')
    ]

    cur = conn.cursor()
    for nom, code in departments:
        cur.execute(
            "INSERT INTO departements (nom, code) VALUES (%s, %s) RETURNING id",
            (nom, code)
        )
    conn.commit()
    print("✓ Departments generated")


def generate_formations(conn):
    cur = conn.cursor()
    cur.execute("SELECT id FROM departements")
    dept_ids = [row[0] for row in cur.fetchall()]

    formations_data = []
    for dept_id in dept_ids:
        for i in range(1, 31):  # 30 formations per department
            formations_data.append((
                f"Formation {dept_id}-{i}",
                dept_id,
                random.randint(6, 9),
                random.choice(['L1', 'L2', 'L3', 'M1', 'M2'])
            ))

    for formation in formations_data:
        cur.execute(
            "INSERT INTO formations (nom, dept_id, nb_modules, niveau) VALUES (%s, %s, %s, %s)",
            formation
        )
    conn.commit()
    print("✓ Formations generated")


def generate_professeurs(conn):
    cur = conn.cursor()
    cur.execute("SELECT id FROM departements")
    dept_ids = [row[0] for row in cur.fetchall()]

    for dept_id in dept_ids:
        for _ in range(50):  # 50 professors per department
            cur.execute(
                """INSERT INTO professeurs 
                (nom, prenom, email, dept_id, specialite) 
                VALUES (%s, %s, %s, %s, %s)""",
                (
                    fake.last_name(),
                    fake.first_name(),
                    fake.email(),
                    dept_id,
                    fake.job()
                )
            )
    conn.commit()
    print("✓ Professors generated")


def generate_modules(conn):
    cur = conn.cursor()
    cur.execute("SELECT id, dept_id FROM formations")
    formations = cur.fetchall()

    modules_per_formation = {}
    for formation_id, dept_id in formations:
        modules = []
        for i in range(1, random.randint(7, 10)):
            modules.append((
                f"MOD{dept_id}{formation_id}{i}",
                f"Module {fake.word().capitalize()} {i}",
                random.choice([3, 5, 6]),
                formation_id,
                None,
                random.randint(20, 150)
            ))
        modules_per_formation[formation_id] = modules

    # Insert modules
    for formation_id, modules in modules_per_formation.items():
        for module in modules:
            cur.execute(
                """INSERT INTO modules 
                (code, nom, credits, formation_id, pre_requis_id, nb_etudiants) 
                VALUES (%s, %s, %s, %s, %s, %s)""",
                module
            )
    conn.commit()
    print("✓ Modules generated")


def generate_salles(conn):
    cur = conn.cursor()

    # Amphitheaters (10)
    for i in range(1, 11):
        cur.execute(
            """INSERT INTO lieu_examen 
            (nom, capacite, type, batiment) 
            VALUES (%s, %s, %s, %s)""",
            (f"Amphi {chr(64 + i)}", random.randint(200, 500), "amphi", "Bâtiment Principal")
        )

    # Salles (50)
    for i in range(1, 51):
        cur.execute(
            """INSERT INTO lieu_examen 
            (nom, capacite, type, batiment) 
            VALUES (%s, %s, %s, %s)""",
            (f"Salle {i:03d}", random.randint(20, 50), "salle", f"Bâtiment {random.randint(1, 5)}")
        )

    # Labs (20)
    for i in range(1, 21):
        cur.execute(
            """INSERT INTO lieu_examen 
            (nom, capacite, type, batiment, equipement) 
            VALUES (%s, %s, %s, %s, %s)""",
            (f"Labo {i:02d}", 25, "labo", "Bâtiment Sciences", "Ordinateurs, Équipement spécial")
        )

    conn.commit()
    print("✓ Exam rooms generated")


def generate_etudiants(conn):
    cur = conn.cursor()
    cur.execute("SELECT id FROM formations")
    formation_ids = [row[0] for row in cur.fetchall()]

    # Generate 13,000 students
    for i in range(1, 13001):
        if i % 1000 == 0:
            print(f"  Generating student {i}/13000...")

        cur.execute(
            """INSERT INTO etudiants 
            (nom, prenom, email, formation_id, promo, annee_etude) 
            VALUES (%s, %s, %s, %s, %s, %s)""",
            (
                fake.last_name(),
                fake.first_name(),
                f"etu{i:06d}@univ.fr",
                random.choice(formation_ids),
                2024,
                random.choice([1, 2, 3, 4, 5])
            )
        )

    conn.commit()
    print("✓ Students generated")


def generate_inscriptions(conn):
    cur = conn.cursor()

    # Get all students
    cur.execute("SELECT id FROM etudiants")
    student_ids = [row[0] for row in cur.fetchall()]

    # Get modules by formation
    cur.execute("""
        SELECT m.id, m.formation_id, m.nb_etudiants 
        FROM modules m
        JOIN formations f ON m.formation_id = f.id
    """)
    modules = cur.fetchall()

    # Group modules by formation
    modules_by_formation = {}
    for module_id, formation_id, nb_etud in modules:
        if formation_id not in modules_by_formation:
            modules_by_formation[formation_id] = []
        modules_by_formation[formation_id].append((module_id, nb_etud))

    # Get students by formation
    cur.execute("SELECT id, formation_id FROM etudiants")
    students_by_formation = {}
    for student_id, formation_id in cur.fetchall():
        if formation_id not in students_by_formation:
            students_by_formation[formation_id] = []
        students_by_formation[formation_id].append(student_id)

    # Enroll students in their formation's modules
    total_inscriptions = 0
    for formation_id, student_ids_list in students_by_formation.items():
        if formation_id in modules_by_formation:
            formation_modules = modules_by_formation[formation_id]

            for student_id in student_ids_list:
                for module_id, _ in formation_modules:
                    # Random grade between 0 and 20
                    note = round(random.uniform(0, 20), 2) if random.random() > 0.3 else None

                    cur.execute(
                        """INSERT INTO inscriptions 
                        (etudiant_id, module_id, note) 
                        VALUES (%s, %s, %s)
                        ON CONFLICT DO NOTHING""",
                        (student_id, module_id, note)
                    )
                    total_inscriptions += 1

    conn.commit()
    print(f"✓ Enrollments generated: {total_inscriptions}")


def main():
    print("Generating test data for Exam Platform...")

    try:
        conn = connect_db()

        # Generate in order
        generate_departments(conn)
        generate_formations(conn)
        generate_professeurs(conn)
        generate_modules(conn)
        generate_salles(conn)
        generate_etudiants(conn)
        generate_inscriptions(conn)

        print("\n✅ All test data generated successfully!")

        # Show statistics
        cur = conn.cursor()
        tables = ['departements', 'formations', 'professeurs', 'modules',
                  'lieu_examen', 'etudiants', 'inscriptions']

        print("\n📊 Database Statistics:")
        for table in tables:
            cur.execute(f"SELECT COUNT(*) FROM {table}")
            count = cur.fetchone()[0]
            print(f"  {table}: {count:,}")

        conn.close()

    except Exception as e:
        print(f"Error: {e}")
        sys.exit(1)


if __name__ == "__main__":
    main()