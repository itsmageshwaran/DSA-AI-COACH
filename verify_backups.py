import sqlite3
import hashlib
import os

def hash_file(path):
    h = hashlib.sha256()
    with open(path, 'rb') as file:
        while chunk := file.read(8192):
            h.update(chunk)
    return h.hexdigest()

def verify_db_copy(orig, copy):
    if not os.path.exists(orig) or not os.path.exists(copy):
        return False, "File missing"
    
    orig_hash = hash_file(orig)
    copy_hash = hash_file(copy)
    
    if orig_hash != copy_hash:
        return False, f"Hash mismatch! {orig_hash} vs {copy_hash}"
    
    # Check tables
    def get_tables_and_counts(db):
        conn = sqlite3.connect(db)
        c = conn.cursor()
        c.execute("SELECT name FROM sqlite_master WHERE type='table'")
        tables = [r[0] for r in c.fetchall()]
        counts = {}
        for t in tables:
            c.execute(f"SELECT COUNT(*) FROM \"{t}\"")
            counts[t] = c.fetchone()[0]
        conn.close()
        return counts

    orig_counts = get_tables_and_counts(orig)
    copy_counts = get_tables_and_counts(copy)
    
    if orig_counts != copy_counts:
        return False, "Row counts mismatch"
        
    return True, orig_hash

results = {}
for db in ["dsa_coach.db", "app.db"]:
    orig = db
    copy = f"backups/{db.replace('.db', '_backup.db')}"
    ok, msg = verify_db_copy(orig, copy)
    results[db] = {"ok": ok, "info": msg}

print("Backup verification results:")
for k, v in results.items():
    print(f"{k}: {v['ok']} - {v['info']}")

