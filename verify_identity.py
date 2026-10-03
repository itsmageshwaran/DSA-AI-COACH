import sqlite3, hashlib, os

files = [
    'dsa_coach.db', 'app.db', 'dsa_coach_reconstructed.db',
    'backups/dsa_coach_backup.db', 'backups/app_backup.db'
]

for f in files:
    if not os.path.exists(f):
        print(f'{f}: MISSING')
        continue
    size = os.path.getsize(f)
    h = hashlib.sha256()
    with open(f, 'rb') as fp:
        while chunk := fp.read(8192):
            h.update(chunk)
    hash_val = h.hexdigest()
    
    conn = sqlite3.connect(f)
    c = conn.cursor()
    c.execute('SELECT name FROM sqlite_master WHERE type="table" AND name NOT LIKE "sqlite_%"')
    tables = [r[0] for r in c.fetchall()]
    
    try:
        c.execute('SELECT version_num FROM alembic_version')
        rev = c.fetchone()
        rev = rev[0] if rev else 'None'
    except:
        rev = 'No alembic_version table'
        
    counts = {}
    for t in tables:
        c.execute(f'SELECT COUNT(*) FROM "{t}"')
        counts[t] = c.fetchone()[0]
        
    print(f'File: {os.path.abspath(f)}')
    print(f'Size: {size}')
    print(f'Hash: {hash_val}')
    print(f'Alembic Revision: {rev}')
    print(f'Tables ({len(tables)}): {counts}')
    print('-'*40)
