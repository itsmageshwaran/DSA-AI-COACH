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
- **Framework:** FastAPI / Python 3.12+ (tested & verified on Python 3.13.1).
- **Server:** Uvicorn ASGI with asynchronous event loops.
- **Domain Driven Design Structure:**
  - `/api/v1`: External REST & WebSocket endpoints (`tutor.py`, `ai.py`, `exercises.py`, `submissions.py`).
  - `/core`: App configuration, logging, and JWT security middleware (`security.py`).
  - `/domain`: SQLAlchemy ORM definitions (`User`, `Exercise`, `Lesson`, `Concept`, `Topic`, `Progress`).
  - `/infrastructure`: The technical execution and AI integration layer.
    - `execution/`: Tree-sitter 0.23.1 multi-language parser foundation, AST security analysis, Python code runner, and secure `SYSTEM_ERROR` fail-closed non-Python stubs.
    - `ai/`: AI Gateway connecting to LLMs (NVIDIA NIM, OpenAI) with circuit breaker resilience, streaming token dispatch, structured Pydantic coaching generation, dated USD pricing telemetry, and prompt-injection guardrails.
    - `rag/`: Hybrid RAG system combining Okapi BM25 lexical scoring with semantic dense vector embeddings across a 16-pattern DSA corpus, backed by Redis caching.
    - `database/`: SQLAlchemy asynchronous sessions and repository patterns.
  - `/modules`: Service layer executing business logic (AI tutoring, learning progress, mastery calculation).

## 4. AI Coaching & Structured Output Pipeline
- **Dual-Mode Coaching Architecture:**
  - **Streaming Mode:** Emits incremental tokens via WebSocket for low-latency freeform dialogue.
  - **Structured Mode:** Emits validated Pydantic models (`SocraticCoachingOutput`) containing 3 pedagogical components:
    1. `observation`: Constructive feedback on student logic or syntax.
    2. `key_question`: Guiding inquiry that stimulates problem-solving.
    3. `hint`: Directional next step without giving away the full answer.
  - **Resilient Fallback:** Automatically degrades to structured fallback if JSON extraction or schema validation fails after 1 retry.

## 5. RAG Retrieval & Vector Architecture
- **Corpus:** 16 canonical DSA algorithmic patterns (Two Pointers, Sliding Window, Monotonic Stack, 1D/2D DP, Binary Search, Trees/Graphs, Trie, Intervals, Union-Find, etc.).
- **Hybrid Scoring:** Weighted linear combination:
  $$\text{Score}(d, q) = 0.6 \cdot \text{DenseCosineSimilarity}(d, q) + 0.4 \cdot \text{NormalizedBM25}(d, q)$$
- **Relevance Thresholding:** Low-confidence candidates (score < 0.15) pruned before prompt injection.
- **Cache Acceleration:** Redis key pattern `dsa:rag:query:<sha256(q)>` with graceful degradation to in-memory/direct computation when Redis is offline.

## 6. AI Telemetry & Cost Monitoring
- **Catalog:** `ModelPricingCatalog` tracking dated USD rates per 1,000,000 tokens for NVIDIA NIM (DeepSeek, Llama 3) and OpenAI (GPT-4o, GPT-4o-mini). Unknown models return `None` (never assumed free).
- **Observability:** Prometheus counters (`LLM_REQUEST_COUNT`, `LLM_TOKEN_COUNT`, `LLM_LATENCY`, `LLM_ESTIMATED_COST_USD`) and in-memory thread-safe `AIUsageTracker` exposed via authenticated endpoint `GET /api/v1/ai/usage`.

## 7. Security, Guardrails & Execution Boundary
- **Prompt Injection Defense:** Multi-stage `InputGuardrail` with regex detection for instruction overrides, role-play jailbreaks, boundary tag neutralization, PII redaction, and strict `<student_code>` XML envelope isolation.
- **Execution Integrity:** Safe Python execution with AST pre-parse security checks. Non-Python runners (Java, C++, JS, Go) return `ExecutionStatus.SYSTEM_ERROR` with HTTP 400 / 0 XP / 0 mastery, preventing false progression.
- **Tree-sitter Parsing:** Shadow structural AST analysis using Tree-sitter 0.23.1 with pre-parse byte size enforcement (10 KB limit).

## 8. Database & Query Engine
- **Current Store:** SQLite (`dsa_coach.db`) with `sqlite+aiosqlite` async driver.
- **Relational Optimization:** Composite indexes on `exercises.difficulty`, `exercises.lesson_id`, `lessons.module_id`, `lessons.concept_id`.
- **Query Hardening:** Multi-table JOINs across `Exercise -> Lesson -> Concept`, multi-predicate filtering, sorting, and aggregate `GROUP BY` reporting.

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
