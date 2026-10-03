# Current System Architecture

## 1. Overview
The DSA AI Coach is currently structured as a modular monolithic application. It consists of a React/TypeScript frontend and a Python/FastAPI backend, with a locally embedded SQLite database and a Chrome extension companion for LeetCode synchronization.

## 2. Frontend Architecture
- **Framework:** React 19 + TypeScript + Vite.
- **Styling:** Tailwind CSS 4.
- **Routing:** React Router v7.
- **Code Editor:** Monaco Editor (`@monaco-editor/react`).
- **State Management:** React hooks with contextual abstractions for API interaction.
- **Key Pages:**
  - `DashboardPage.tsx`: Aggregated user progress, streak tracking, and next best action.
  - `ProblemWorkspacePage.tsx`: The primary IDE interface with AI coaching panels, test results, and LeetCode extension integration.
  - `TopicLearningPage.tsx`: The Watch -> Read -> Practice loop interface.

## 3. Backend Architecture
- **Framework:** FastAPI / Python 3.12+.
- **Server:** Uvicorn ASGI.
- **Domain Driven Design Structure:**
  - `/api`: External REST endpoints (FastAPI routers).
  - `/core`: App configuration, logging, and JWT security middleware.
  - `/domain`: SQLAlchemy ORM definitions (`User`, `Exercise`, `Topic`, `Progress`).
  - `/infrastructure`: The technical execution layer.
    - `execution/`: AST-based code analysis and secure runner abstractions (`python_runner.py`).
    - `ai/`: AI Gateway connecting to LLMs (NVIDIA NIM, OpenAI provider interfaces).
    - `database/`: SQLAlchemy sessions and repository patterns.
  - `/modules`: Service layer executing business logic (AI logic, learning progress logic).

## 4. Database
- **Current Store:** SQLite (`dsa_coach.db`, `app.db`).
- **Migrations:** Managed via Python scripts (`direct_migrate_exercises.py`) handling local schema alterations.
- **Key Entities:**
  - `User`: Profiles and JWT auth boundaries.
  - `Exercise`: Algorithmic problems with embedded inputs, expected outputs, hints, and optional `leetcode_slug`.
  - `Attempt`: User submission history, code payload, execution outcome.

## 5. Execution Environment
- **Mechanism:** Synchronous subprocess execution within the backend (`python_runner.py`).
- **Safety Boundary:** Currently running locally within the FastAPI host context. Not safe for arbitrary multi-tenant production execution without strong isolation (Docker/gVisor/Cloud Run jobs).

## 6. LeetCode Companion Extension
- **Architecture:** Chrome Manifest V3.
- **Messaging:** `window.postMessage` bridge between `http://localhost:5173` and the content script.
- **Provider Pattern:** `AuthorizedLeetCodeProvider` acts as a disabled stub to explicitly block undocumented API submissions and scraping.
