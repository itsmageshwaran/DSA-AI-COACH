import sqlite3
import os
import sys

def migrate_db(db_path):
    if not os.path.exists(db_path):
        print(f"Database {db_path} does not exist. Skipping.")
        return

    print(f"Migrating {os.path.basename(db_path)}...")
    conn = sqlite3.connect(db_path)
    cursor = conn.cursor()

    try:
        # Check progress table
        cursor.execute("PRAGMA table_info(progress)")
        progress_columns = {col[1] for col in cursor.fetchall()}

        if "verification_type" not in progress_columns:
            cursor.execute("ALTER TABLE progress ADD COLUMN verification_type VARCHAR(50) DEFAULT 'INTERNAL_EXECUTION'")
            print(f"  Added verification_type to progress")
            # Backfill
            cursor.execute("UPDATE progress SET verification_type = 'INTERNAL_EXECUTION' WHERE verification_type IS NULL")
            print(f"  Backfilled verification_type in progress")
        
        if "source_platform" not in progress_columns:
            cursor.execute("ALTER TABLE progress ADD COLUMN source_platform VARCHAR(50)")
            print(f"  Added source_platform to progress")

        # Check submissions table
        cursor.execute("PRAGMA table_info(submissions)")
        submission_columns = {col[1] for col in cursor.fetchall()}

        if "verification_type" not in submission_columns:
            cursor.execute("ALTER TABLE submissions ADD COLUMN verification_type VARCHAR(50) DEFAULT 'INTERNAL_EXECUTION'")
            print(f"  Added verification_type to submissions")
            # Backfill
            cursor.execute("UPDATE submissions SET verification_type = 'INTERNAL_EXECUTION' WHERE verification_type IS NULL")
            print(f"  Backfilled verification_type in submissions")
            
        if "source_platform" not in submission_columns:
            cursor.execute("ALTER TABLE submissions ADD COLUMN source_platform VARCHAR(50)")
            print(f"  Added source_platform to submissions")

        conn.commit()
        print("  Migration completed successfully.")
    except Exception as e:
        print(f"  Error migrating {db_path}: {e}")
        conn.rollback()
    finally:
        conn.close()

if __name__ == "__main__":
    migrate_db("dsa_coach.db")
    migrate_db("app.db")
    print("Done.")
