# Phase 2.11: Clean Database Reconstruction Blueprint

## 1. Executive Summary
The investigation into the database schemas proves that the actual SQLAlchemy metadata contains critical columns (such as `verification_type` and `leetcode_slug`) that were *never* included in the Alembic migration history. Furthermore, the two existing databases (`dsa_coach.db` and `app.db`) are fragmented, missing tables, and missing columns. 

Because the data volume is strictly limited to local development data (0 progress records, 1 user, and 25 seeded exercises), the safest and most robust path forward is to fix the migration gaps, generate a fresh SQLite database from scratch using Alembic, and use the repository's built-in `seed_dsa_data.py` scripts to restore the learning content.

## 2. Canonical Schema Inventory
By inspecting the loaded `src.infrastructure.database.base.Base.metadata`, the canonical schema defines **27 tables**.
Critical discoveries:
- **`exercises`**: Contains `leetcode_slug`, `leetcode_url`, `test_cases_json`, `entrypoint`, `hints_json`, `company_tags`, `required_concept`, `difficulty_tier`.
- **`progress`**: Contains `verification_type`, `source_platform`.
- **`submissions`**: Contains `verification_type`, `source_platform`.

## 3. Migration Coverage Matrix
An audit comparing the canonical models to the `alembic/versions/` history reveals severe coverage gaps:
- **Missing entirely from history**: 
  - `exercises.leetcode_slug`, `exercises.leetcode_url`
  - `progress.verification_type`, `progress.source_platform`
  - `submissions.verification_type`, `submissions.source_platform`
  *(These were added to models during previous phases but no corresponding migrations were generated).*
- **Incorrect defaults**:
  - `d2a68bcfae02` adds `test_cases_json` and `entrypoint` as `NOT NULL` without a `server_default`. This crashes SQLite when applied to a populated table.

**Conclusion**: A new corrective migration MUST be generated to sync the missing columns before a clean database can be established.

## 4. Complete Original Database Data Inventory
A programmatic audit of both databases returned the following non-zero row counts:

**`dsa_coach.db`**
- **Content**: `lessons`: 25, `exercises`: 25, `skills`: 15, `concepts`: 14, `modules`: 3, `courses`: 1, `learning_paths`: 1.
- **Users**: `users`: 1, `refresh_tokens`: 14, `enrollments`: 1.
- **State**: `progress`: 0, `submissions`: 0, `user_achievements`: 0.
- **Missing Tables**: 10 tables (including `organizations`, `subscriptions`, `audit_logs`).

**`app.db`**
- **Content**: 0 rows across all course structures.
- **Users**: `users`: 1, `user_profiles`: 1, `refresh_tokens`: 1.
- **State**: 0 rows for progress/submissions.

**Data Preservation Conclusion**: The only valuable data is the structural course content in `dsa_coach.db`. There is no actual user progression or submission history to preserve.

## 5. Data Dependency Graph
The foreign key dependencies dictate the following hierarchy for data insertion:
1. `users`
2. `learning_paths` -> `courses` -> `modules` -> `lessons`
3. `concepts`, `skills`
4. `exercises` (depends on `lessons`)
5. `user_profiles`, `enrollments`, `progress`, `submissions`, `user_achievements` (depend on `users` + respective target).

## 6. Data Preservation Strategy
Because `dsa_coach.db` contains seeded structural content and no organic user progress, manual data extraction/import is unnecessary and risky. The repository contains `scripts/seed_dsa_data.py`, `scripts/seed_demo_user.py`, and `scripts/seed_hints_and_tags.py`. 
The strategy is to **discard the fragmented local databases and re-run the seed scripts** against a perfectly constructed schema.

## 7. Recommended Reconstruction Approach
**Approach A: Correct Migration Coverage, Rebuild, and Reseed.**

1. **Fix Legacy Migration**: Edit `d2a68bcfae02` to use `op.batch_alter_table` and apply a `server_default` to `test_cases_json` and `entrypoint`.
2. **Sync Missing Columns**: Run `alembic revision --autogenerate -m "Sync leetcode and verification columns"` against an empty, fully upgraded database to capture the missing `verification_type` and `leetcode` columns.
3. **Rebuild**: Delete `dsa_coach.db` and `app.db`. Run `alembic upgrade head` to produce a flawless database with a truthful migration history.
4. **Reseed**: Execute `python scripts/seed_demo_user.py`, `python scripts/seed_dsa_data.py`, and `python scripts/seed_hints_and_tags.py`.

*Trade-offs*: This approach strictly preserves the historical Alembic chain (allowing any other developers to upgrade smoothly) while achieving a 100% match with the SQLAlchemy metadata.

## 8. Risks and Rollback Plan
- **Risk**: The seed scripts might be outdated and fail to populate the newly added columns (like `verification_type`).
- **Rollback**: Simply restore `dsa_coach.db` and `app.db` from backup (which should be made prior to deletion), and revert the git branch.

## 9. Validation Checklist
Before closing the reconstruction phase, the new database must pass:
- [ ] `alembic upgrade head` executes without SQLite errors.
- [ ] `alembic check` (or autogenerate) reports **no differences** between the database schema and SQLAlchemy models.
- [ ] Seed scripts execute successfully without foreign-key or null-constraint violations.
- [ ] `PRAGMA foreign_key_check` returns 0 violations.
- [ ] Unique constraints on `progress` and `user_achievements` actively reject duplicate inserts.
- [ ] Application backend starts successfully (`uvicorn src.main:app`).
- [ ] The existing test suite passes (`pytest tests/`).

## 10. Go/No-Go Recommendation
**GO for Reconstruction.** 
The data inventory proves there is no organic user progress at risk. Proceeding to Phase 3 with the current fragmented database state guarantees runtime API crashes. The reconstruction plan relies entirely on standard Alembic tooling and the repository's native seed scripts, ensuring a mathematically proven, clean baseline.
