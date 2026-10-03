# PHASE 3A.3 — PRE-CLEANUP INVENTORY

## Repository State
- **Branch:** `main`
- **Local HEAD:** `19d5040bd34ddc5687bd5a81ccd442d848b451e0`
- **Remote (`origin/main`):** `521c80d8ba32fe854a10b3896db3cf3d2b178f81`
- **Commits ahead:** 2 (`b26b821`, `19d5040`)
- **Commits behind:** 0

## Working Tree (Uncommitted Phase 3A.2 Changes)
| File | Status | Preservation |
|------|--------|-------------|
| `.gitignore` | Modified | PRESERVE — adds `*.db.backup` ignore rules |
| `src/infrastructure/agents/tutor_service.py` | Modified | PRESERVE — explicit ownership authorization |
| `tests/test_tutor_session.py` | Modified | PRESERVE — PermissionError assertion |
| `PHASE_3A_1_INDEPENDENT_VERIFICATION_REPORT.md` | New (untracked) | PRESERVE |
| `PHASE_3A_2_CORRECTIVE_IMPLEMENTATION_REPORT.md` | New (untracked) | PRESERVE |
| `PHASE_3A_2_GIT_HYGIENE_REPORT.md` | New (untracked) | PRESERVE |
| `PHASE_3A_2_SESSION_INTEGRITY_REPORT.md` | New (untracked) | PRESERVE |
| `PHASE_3A_2_TEST_RESULTS.md` | New (untracked) | PRESERVE |

## Files in Committed Diff (origin/main...HEAD) — 87 total

### AUTHORIZED FOR REMOVAL FROM GIT TRACKING (2 files)
| File | Commit | Action |
|------|--------|--------|
| `app.db.backup` | `19d5040` | REMOVE from Git tracking only (keep on disk) |
| `dsa_coach.db.backup` | `19d5040` | REMOVE from Git tracking only (keep on disk) |

### PRESERVE — Backend Implementation (10 files)
- `src/api/v1/exercises.py` (M)
- `src/api/v1/submissions.py` (M)
- `src/api/v1/tutor.py` (M)
- `src/domain/learning/models.py` (M)
- `src/infrastructure/agents/tutor_service.py` (M)
- `src/infrastructure/ai/circuit_breaker.py` (A)
- `src/infrastructure/ai/gateway.py` (M)
- `src/modules/learning/achievement_service.py` (M)
- `src/modules/learning/schemas.py` (M)
- `src/modules/learning/service.py` (M)

### PRESERVE — Frontend Implementation (4 files)
- `frontend/src/pages/ProblemWorkspacePage.tsx` (M)
- `frontend/src/services/companionProtocol.ts` (A)
- `frontend/src/services/learning.ts` (M)
- `frontend/src/services/useCompanionBridge.ts` (A)

### PRESERVE — LeetCode Companion Extension (16 files)
- `leetcode-companion/package.json` (A)
- `leetcode-companion/package-lock.json` (A)
- `leetcode-companion/public/manifest.json` (A)
- `leetcode-companion/src/background/index.js` (A)
- `leetcode-companion/src/background/index.ts` (A)
- `leetcode-companion/src/content/index.js` (A)
- `leetcode-companion/src/content/index.ts` (A)
- `leetcode-companion/src/content/leetcode.js` (A)
- `leetcode-companion/src/content/leetcode.ts` (A)
- `leetcode-companion/src/popup/index.html` (A)
- `leetcode-companion/src/popup/popup.js` (A)
- `leetcode-companion/src/popup/popup.ts` (A)
- `leetcode-companion/src/providers/index.js` (A)
- `leetcode-companion/src/providers/index.ts` (A)
- `leetcode-companion/src/types/index.js` (A)
- `leetcode-companion/src/types/index.ts` (A)
- `leetcode-companion/tsconfig.json` (A)
- `leetcode-companion/tsconfig.tsbuildinfo` (A)
- `leetcode-companion/vite.config.ts` (A)

### PRESERVE — Tests (5 files)
- `tests/test_ai_gateway_resilience.py` (A)
- `tests/test_learning_services.py` (M)
- `tests/test_tutor_session.py` (A)
- `tests/test_verification_integrity.py` (A)
- `test_endpoints.py` (A)

### PRESERVE — Alembic Migrations (4 files)
- `alembic/versions/2026_08_21_1007-d2a68bcfae02_add_test_cases_json_and_entrypoint.py` (M)
- `alembic/versions/2026_10_03_1815-1fea8173c0d9_add_unique_constraints_to_progress_and_.py` (A)
- `alembic/versions/2026_10_03_1933-d5c53b49ade0_add_missing_verification_and_leetcode_.py` (A)
- `alembic/versions/2026_10_03_2016-2474adfcafd7_add_tutor_session.py` (A)

### PRESERVE — Project Documentation & Reports (40 files)
- `AGENTS.md`, `CLAUDE.md`, `CURRENT_SYSTEM_ARCHITECTURE.md`, `DATABASE_MIGRATION_NOTES.md`
- `DESIGN_SYSTEM.md`, `FEATURE_GAP_ANALYSIS.md`, `IMPLEMENTATION_ROADMAP.md`
- `PHASE_1_BASELINE.md`, `PHASE_1_IMPLEMENTATION_REPORT.md`
- `PHASE_2_1_VERIFICATION_REPORT.md` through `PHASE_2_IMPLEMENTATION_REPORT.md` (14 files)
- `PHASE_2_FINAL_AUDIT.md` (M)
- `PHASE_3A_DATABASE_MIGRATION_REPORT.md`, `PHASE_3A_FINAL_PRE_IMPLEMENTATION_CHECKLIST.md`
- `PHASE_3A_IMPLEMENTATION_REPORT.md`, `PHASE_3A_SECURITY_VALIDATION.md`, `PHASE_3A_TEST_RESULTS.md`
- `PHASE_3_ACCEPTANCE_CRITERIA.md`, `PHASE_3_API_DESIGN.md`, `PHASE_3_ARCHITECTURE_AUDIT.md`
- `PHASE_3_ARCHITECTURE_REVIEW.md`, `PHASE_3_IMPLEMENTATION_PLAN.md`
- `PHASE_3_LEARNING_INTEGRITY_MODEL.md`, `PHASE_3_RISK_REGISTER.md`
- `PHASE_3_SECURITY_AND_TRUST_BOUNDARIES.md`, `PHASE_3_TEST_STRATEGY.md`
- `PRODUCTION_MIGRATION_PLAN.md`, `PRODUCT_STRATEGY.md`, `SECURITY_REVIEW.md`
- `TESTING_STRATEGY.md`, `VERIFICATION_AND_MASTERY_MODEL.md`

### PRESERVE — Utility Scripts (5 files)
- `inspect_schemas.py` (A)
- `scripts/detect_duplicates.py` (A)
- `scripts/direct_migrate_verification.py` (A)
- `verify_backups.py` (A)
- `verify_identity.py` (A)
