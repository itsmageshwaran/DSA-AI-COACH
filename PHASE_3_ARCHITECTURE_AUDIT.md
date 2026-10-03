# PHASE 3 — ARCHITECTURE AUDIT

## 1. Executive Summary
The Phase 3 Reconnaissance audit confirms that the foundational blocks for the Intelligence Core are already in place. The system possesses a unified AI gateway, real-time WebSocket infrastructure for tutoring, and a mathematical spaced-repetition engine. The primary focus of Phase 3 will be extending these foundations to support dynamic generation, multi-language code analysis, and personalized AI synthesis, without disrupting the existing workflows.

## 2. Existing AI Infrastructure
*   **AI Gateway (`src/infrastructure/ai/gateway.py`)**: A robust, provider-agnostic router currently supporting NIM, OpenAI, and a Mock provider. It includes basic task-based routing (e.g., `TaskType.SOCRATIC_TUTOR`, `TaskType.COMPLEXITY_ANALYSIS`) and a basic try-except failover mechanism.
*   **Real-time Tutoring WebSocket (`src/api/v1/tutor.py`)**: Successfully handles real-time streams, parses actions (`socratic_guide`, `code_auditor`, `complexity_analyst`), and consumes quotas via `EntitlementService`.
*   **Spaced Repetition (`src/modules/learning_intelligence/service.py`)**: Implements the SuperMemo-2 (SM-2) algorithm to calculate review intervals and a deterministic time-decay model for skill mastery.
*   **Database Constraints**: Fully seeded with required schema, including static `hints_json`, `company_tags`, `required_concept`, and `difficulty_tier`.

## 3. Capability Gap Analysis

### A. AI Tutoring Engine
*   **Current State:** Streams LLM responses via `TutorService` using zero-shot prompts. Context is injected per request.
*   **Gap:** Conversation history is appended locally in memory but not persisted across dropped WebSocket connections. Does not dynamically scale prompt difficulty based on the user's granular `SkillMastery` (currently only uses generic `experience_level`).

### B. Intelligent Hint Generation
*   **Current State:** Hints are stored as a static array in `hints_json` (e.g., seeded by `seed_hints_and_tags.py`).
*   **Gap:** No endpoint exists to dynamically generate a hint based on the user's *current* faulty code. The system must transition from static progressive disclosure to AST-aware dynamic hint generation.

### C. Code Analysis Engine
*   **Current State:** `src/infrastructure/execution/ast_analyzer.py` calculates max nesting depth, recursion, and forbidden imports.
*   **Gap:** The AST analyzer is strictly **Python-only**. Evaluating Java and C++ requires either integrating a multi-language parser (e.g., `tree-sitter`) or relying exclusively on LLM heuristics for non-Python submissions. The LLM `code_auditor` agent exists but relies heavily on the parsed AST payload for accurate context.

### D. Adaptive Learning Engine
*   **Current State:** `/recommendations` endpoint returns a list of concept IDs ordered by due date (SM-2).
*   **Gap:** Recommending a concept is not enough. The engine needs to map a due concept to a specific `Exercise` based on the user's `difficulty_tier` capacity and previous attempt history.

### E. AI-Powered Progress Analytics
*   **Current State:** The database tracks `ReviewLog` and `ConceptReviewState`.
*   **Gap:** There is no synthesis layer. Users see numbers (e.g., "60% mastery"), but no AI-generated textual feedback identifying structural weaknesses (e.g., "You consistently struggle with boundary conditions in Sliding Window problems").

### F. AI Integration Architecture
*   **Current State:** `AIGateway` fails over to the Mock provider upon exception.
*   **Gap:** Lacks exponential backoff and retries (e.g., via `tenacity`) for transient network errors. Mock fallback in production should be a last resort, not a first response to a 502 Bad Gateway from NIM.

## 4. Architectural Dependencies
*   **Frontend**: UI components must be built to parse the streaming Markdown from the WebSocket tutor and render the AI progress analytics.
*   **Security**: Ensure that user code injected into LLM prompts is sanitized to prevent basic prompt injection attacks aiming to reveal system prompts or full solutions.
