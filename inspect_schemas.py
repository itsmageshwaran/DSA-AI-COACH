import sqlite3
import sys

def inspect_db(db_name):
    print(f"=== Database: {db_name} ===")
    try:
        conn = sqlite3.connect(db_name)
        cursor = conn.cursor()
        
        # Alembic Version
        cursor.execute("SELECT name FROM sqlite_master WHERE type='table' AND name='alembic_version';")
        if cursor.fetchone():
            cursor.execute("SELECT version_num FROM alembic_version;")
            print(f"Alembic Version: {cursor.fetchone()[0]}")
        else:
            print("Alembic Version: NONE (table missing)")
            
        # Tables and Row Counts
        cursor.execute("SELECT name FROM sqlite_master WHERE type='table' AND name NOT LIKE 'sqlite_%';")
        tables = [r[0] for r in cursor.fetchall()]
        print(f"Tables count: {len(tables)}")
        
        # Let's check exercises specifically
        if 'exercises' in tables:
            cursor.execute("PRAGMA table_info('exercises');")
            cols = cursor.fetchall()
            print("Table 'exercises' columns:")
            for col in cols:
                print(f"  - {col[1]} ({col[2]}), notnull={col[3]}, dflt={col[4]}")
            
            cursor.execute("SELECT COUNT(*) FROM exercises;")
            print(f"Row count 'exercises': {cursor.fetchone()[0]}")
        else:
            print("Table 'exercises' missing!")
            
        # Let's check progress specifically
        if 'progress' in tables:
            cursor.execute("SELECT COUNT(*) FROM progress;")
            print(f"Row count 'progress': {cursor.fetchone()[0]}")
            
        # Let's check users specifically
        if 'users' in tables:
            cursor.execute("SELECT COUNT(*) FROM users;")
            print(f"Row count 'users': {cursor.fetchone()[0]}")
            
    except Exception as e:
        print(f"Error inspecting {db_name}: {e}")
    print()

inspect_db("dsa_coach.db")
inspect_db("app.db")
