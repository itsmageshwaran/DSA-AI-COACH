# Phase 2.9: Alembic Migration Preflight Verification Report

## Objective
Independently verify the Phase 2.8 SQLite migration (`1fea8173c0d9`) before applying it to any real application database.

## 1. Alembic History Validation
- **Does revision `a1b2c3d4e5f6` exist?** Yes. It is the immediate predecessor in `alembic/versions`.
- **Is it the correct parent revision?** Yes. The `alembic history` is fully linear: `f708a51d6e58` -> `d2a68bcfae02` -> `a1b2c3d4e5f6` -> `1fea8173c0d9`.
- **Does the new migration belong to the existing chain?** Yes. 
- **Are there multiple heads?** No. `python -m alembic heads` returns a single head: `1fea8173c0d9`.

## 2. Database Inspection Results
Both active databases (`dsa_coach.db` and `app.db`) were inspected:

### `dsa_coach.db`
- **File size**: 315,392 bytes
- **Alembic Revision**: `f708a51d6e58` **(STUCK)**
- **Duplicates**: `0` Progress, `0` UserAchievement duplicates.
- **Foreign Key Integrity**: Passes `PRAGMA foreign_key_check`.

### `app.db`
- **File size**: 462,848 bytes
- **Alembic Revision**: `a1b2c3d4e5f6` **(CURRENT / CORRECT HEAD)**
- **Duplicates**: `0` Progress, `0` UserAchievement duplicates.
- **Foreign Key Integrity**: Passes `PRAGMA foreign_key_check`.

## 3. Migration Test Results on Disposable Copies
Separate disposable copies (`preflight_dsa_coach.db` and `preflight_app.db`) were created and tested with `alembic upgrade head`.

- **`preflight_app.db`**:
  - Pre-migration revision: `a1b2c3d4e5f6`
  - Post-migration revision: `1fea8173c0d9`
  - **Result**: SUCCESS (Exit code 0)

- **`preflight_dsa_coach.db`**:
  - Pre-migration revision: `f708a51d6e58`
  - **Result**: FAILED (Exit code 1)
  - **Error**: `sqlite3.OperationalError: Cannot add a NOT NULL column with default value NULL`.
  - **Reason**: `dsa_coach.db` is multiple revisions behind. The intermediate legacy migration `d2a68bcfae02` contains a schema change that SQLite natively rejects (`ALTER TABLE exercises ADD COLUMN test_cases_json JSON NOT NULL`). `app.db` bypassed this (likely because it was created fresh using `Base.metadata.create_all()` instead of Alembic iteratively).

## 4. Physical Uniqueness Enforcement
On `preflight_app.db`, `PRAGMA index_list` and `index_info` confirmed physical SQLite auto-indexes correctly bind to the `user_id, lesson_id` and `user_id, achievement_id` columns.

Disposable transaction tests successfully verified:
- Valid `progress` insert succeeds.
- Duplicate `progress` (`user_id`, `lesson_id`) raises `IntegrityError: UNIQUE constraint failed`.
- Valid `user_achievements` insert succeeds.
- Duplicate `user_achievements` (`user_id`, `achievement_id`) raises `IntegrityError: UNIQUE constraint failed`.

## 5. Upgrade and Downgrade Results
Reversibility was verified on `preflight_app.db`:
1. `upgrade head` successfully applied the constraint.
2. `downgrade a1b2c3d4e5f6` successfully removed the constraint (duplicate inserts were permitted).
3. `upgrade head` successfully re-applied the constraint (duplicate inserts were rejected again).
Unrelated tables and columns remained fully intact.

## 6. Application Compatibility
The Python layer's `IntegrityError` retry logic effectively handles the SQLite `IntegrityError`. Failed inserts trigger SQLAlchemy's `session.rollback()`, ensuring the session does not remain poisoned for subsequent transactions.

## 7. Remaining Risks & Exact Recommendation
**CRITICAL BLOCKER**: `dsa_coach.db` CANNOT be migrated using Alembic because its internal `alembic_version` points to an old state (`f708a51d6e58`) and the next step in the historical chain (`d2a68bcfae02`) contains a fatal SQLite syntax incompatibility. 

**Recommendation for Migration Execution**:
1. Do **NOT** run `alembic upgrade head` on `dsa_coach.db`. It will definitively crash.
2. If `app.db` contains the desired up-to-date data, overwrite `dsa_coach.db` with `app.db`, as `app.db` is cleanly at `a1b2c3d4e5f6` and correctly supports the Phase 2.8 migration upgrade to `1fea8173c0d9`.
3. If `dsa_coach.db` contains critical user data that cannot be lost, the `alembic_version` inside `dsa_coach.db` must be manually fast-forwarded or the legacy migration (`d2a68bcfae02`) must be rewritten using `op.batch_alter_table` before the Phase 2.8 migration can be applied.
