# Phase 2.8: Migration Execution Guide

## Overview
This guide provides instructions for applying the unique constraints for `progress` and `user_achievements` tables in the production `dsa_coach.db` using Alembic.

**WARNING**: A previously added migration (`2026_08_21_1007-d2a68bcfae02`) introduces an incompatible SQLite schema change (`ADD COLUMN ... NOT NULL` without a `DEFAULT` value). This has blocked `alembic upgrade head` from fresh schemas and implies manual schema handling occurred in the past. To ensure safety, a database backup is required before running any further Alembic upgrades.

## Pre-Requisites
1. Ensure the server is shut down so no active connections exist to the SQLite database.
2. Verify that there are no duplicate entries in the database. (Refer to `PHASE_2_8_DATA_RECONCILIATION_PLAN.md` which confirms there are none at the current snapshot).

## Execution Steps

### 1. Database Backup
Before executing the upgrade, create a secure physical backup of the active database:
```powershell
cp dsa_coach.db dsa_coach.db.backup
```

### 2. Apply Migration
Run Alembic upgrade using the appropriate `.env` bindings (which defaults to `dsa_coach.db` via `DSA_DATABASE_URL`).
```powershell
python -m alembic upgrade head
```

### 3. Verify Constraints
After a successful execution, ensure the unique constraints were added:
```powershell
sqlite3 dsa_coach.db ".schema progress"
sqlite3 dsa_coach.db ".schema user_achievements"
```
You should see:
* `CONSTRAINT uq_user_lesson_progress UNIQUE (user_id, lesson_id)`
* `CONSTRAINT uq_user_achievement UNIQUE (user_id, achievement_id)`

### 4. Verification Testing
Run the verification integrity test suite against the migrated database to ensure application logic gracefully handles duplicates:
```powershell
python -m pytest tests/test_verification_integrity.py -q
```

## Rollback Plan
If `alembic upgrade head` fails or if the application crashes post-migration:

**Option A: Alembic Downgrade**
```powershell
python -m alembic downgrade a1b2c3d4e5f6
```

**Option B: Restore Backup**
If Alembic fails to cleanly downgrade due to the SQLite batch alter quirks:
```powershell
cp dsa_coach.db.backup dsa_coach.db
```
