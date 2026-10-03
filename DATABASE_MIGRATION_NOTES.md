# DSA AI COACH — DATABASE MIGRATION NOTES

## 1. Migration Overview
To support evidence-aware mastery and preserve pedagogical integrity, we migrated the existing SQLite database to include `verification_type` and `source_platform` columns.

## 2. Affected Tables
1. **`progress`**: Added `verification_type` (VARCHAR 50) and `source_platform` (VARCHAR 50).
2. **`submissions`**: Added `verification_type` (VARCHAR 50) and `source_platform` (VARCHAR 50).

## 3. Backfill Strategy
- All existing records had `verification_type` backfilled to `"INTERNAL_EXECUTION"` because prior to this phase, the only supported pathway was internal sandbox execution.
- `source_platform` was left `NULL` for existing records.

## 4. Migration Execution
- The migration was executed directly via `scripts/direct_migrate_verification.py` on both `app.db` and `dsa_coach.db`.
- Backups (`app.db.backup` and `dsa_coach.db.backup`) were taken prior to the schema modifications.
- The migration script is strictly idempotent and uses `PRAGMA table_info` checks to ensure columns are only added if they are missing.

## 5. Rollback Plan
Since SQLite does not support `ALTER TABLE DROP COLUMN` trivially, if a rollback is necessary, the simplest path is to restore from the `.backup` files taken before execution:
```bash
cp dsa_coach.db.backup dsa_coach.db
cp app.db.backup app.db
```
