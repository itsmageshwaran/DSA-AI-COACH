import sqlite3
from collections import defaultdict

def detect_duplicates(db_path):
    conn = sqlite3.connect(db_path)
    conn.row_factory = sqlite3.Row
    cursor = conn.cursor()
    
    try:
        cursor.execute("""
            SELECT user_id, lesson_id, COUNT(*) as cnt
            FROM progress
            GROUP BY user_id, lesson_id
            HAVING cnt > 1
        """)
        duplicates = cursor.fetchall()
        
        if not duplicates:
            print(f"No duplicates found in {db_path}.")
            return

        print(f"Duplicates found in {db_path}:")
        for dup in duplicates:
            user_id = dup["user_id"]
            lesson_id = dup["lesson_id"]
            cnt = dup["cnt"]
            print(f"User: {user_id}, Lesson: {lesson_id}, Count: {cnt}")
            
            # Fetch all details for reconciliation
            cursor.execute("""
                SELECT id, completed, score, completed_at, verification_type, source_platform
                FROM progress
                WHERE user_id = ? AND lesson_id = ?
            """, (user_id, lesson_id))
            records = cursor.fetchall()
            for r in records:
                print(f"  ID: {r['id']}, Score: {r['score']}, Type: {r['verification_type']}, Date: {r['completed_at']}")
            
    except sqlite3.Error as e:
        print(f"Database error in {db_path}: {e}")
    finally:
        conn.close()

if __name__ == "__main__":
    detect_duplicates("dsa_coach.db")
    detect_duplicates("app.db")
