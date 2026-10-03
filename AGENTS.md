# Agent Instructions

## Package Manager & Toolchain
- Backend: Python 3.12+ with direct `python` (pip/poetry)
- Frontend: `npm` inside `frontend/`

## Commit Attribution
AI commits MUST include:
```
Co-Authored-By: Antigravity <antigravity@google.com>
```

## File-Scoped Commands

### Backend (Root)
| Task | Command |
|------|---------|
| Test Single File | `python -m pytest tests/test_file.py -q` |
| Test Expression | `python -m pytest tests/ -k "expression" -q` |
| Full Test Suite | `python -m pytest tests/ -q` |
| Lint Single File | `python -m ruff check path/to/file.py` |
| Format Single File | `python -m ruff format path/to/file.py` |
| Typecheck File | `python -m mypy path/to/file.py` |
| Run Server | `python -m uvicorn src.main:app --host 0.0.0.0 --port 8000` |

### Frontend (`frontend/`)
| Task | Command |
|------|---------|
| Typecheck / Build | `npm --prefix frontend run build` |
| Lint Single File | `npx --prefix frontend oxlint frontend/path/to/file.tsx` |
| Run Dev Server | `npm --prefix frontend run dev` |

## Key Conventions & Architecture
- **Active Database**: SQLite at `./dsa_coach.db` (`DATABASE_URL=sqlite+aiosqlite:///./dsa_coach.db`).
- **Migrations**: Do not run `alembic upgrade head` (table baseline out of sync). Use direct migration scripts via `scripts/direct_migrate_exercises.py`.
- **Windows Terminal**: PowerShell cp1252 environment — avoid non-ASCII Unicode/emojis in `print()` statements within Python scripts.
- **Execution API Contract**: Execution payloads expect `{ input_data: {...}, expected_output: ... }`. Normalization from raw `{ input, expected }` DB schemas must happen before dispatch.
- **Null Safety**: Always use optional chaining (`?.`) and fallbacks (`??`) for lesson, exercise, and concept metadata.
