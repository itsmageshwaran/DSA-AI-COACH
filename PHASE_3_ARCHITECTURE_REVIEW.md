# PHASE 3 — ARCHITECTURE REVIEW

This document summarizes the second-level architectural review for the DSA AI Coach Intelligence Core, focusing on reliability, multi-language intelligence, session state, and database dependencies.

## TRACK A: AI GATEWAY RELIABILITY
**Current State:** The `AIGateway` (`src/infrastructure/ai/gateway.py`) implements a basic `try...except Exception` for `generate()` that silently falls back to `MockLLMProvider`. The `generate_stream()` method lacks error handling and retries completely.
*   **Provider Retries & Duplication:** [REQUIRED IMPLEMENTATION] Retries must only occur *before* the first byte is streamed. Retrying mid-stream will duplicate tokens on the client side. If a stream drops mid-flight, the gateway must emit an error token (e.g., `[ERROR: Stream interrupted]`) and abort, allowing the client to explicitly request a continuation.
*   **Transient vs. Permanent:** [REQUIRED IMPLEMENTATION] The gateway must differentiate between HTTP 429/50x (transient) and HTTP 400/401/403 (permanent). Only transient errors should trigger retries with exponential backoff.
*   **Production Mock Fallback:** [REQUIRED IMPLEMENTATION] The silent fallback to `MockLLMProvider` is unacceptable for production. In production (`ENV=prod`), if all real providers fail, the system must degrade gracefully (returning a standard "Tutor unavailable" error message) rather than hallucinating mock data.
*   **Circuit Breaker:** [REQUIRED IMPLEMENTATION] A circuit breaker is required to prevent cascading delays if NIM or OpenAI suffer sustained outages.
*   **Token Budgets:** [VERIFIED EXISTING CAPABILITY] (Partial). User quotas are enforced in `websocket_tutor_endpoint` via `EntitlementService`, but system-level concurrency/token-rate limiting at the gateway is a [KNOWN LIMITATION].

## TRACK B: MULTI-LANGUAGE CODE INTELLIGENCE
**Current State:** Only Python AST parsing is supported via `ast_analyzer.py`.
*   **Confidence Levels:**
    *   **PARSED** (High Confidence): Exact metrics (Nesting depth, AST nodes). Currently only Python.
    *   **HEURISTIC** (Medium Confidence): Regex/string-matching for Java/C++ to estimate `for`/`while` loops and recursion. Vulnerable to commented-out code and string literals.
    *   **UNAVAILABLE** (Low Confidence): Raw text passed directly to the LLM.
*   **Recommendation:** [ARCHITECTURAL DECISION PENDING] Do not pretend heuristic regexes are ASTs. We will label Java/C++ analysis as `HEURISTIC` and explicitly pass this confidence level to the LLM prompt so the agent knows the static analysis might be flawed. If exact metric guarantees are needed for Java/C++ in the future, a proper `tree-sitter` integration is required.

## TRACK F: SESSION PERSISTENCE
**Current State:** `TutorService` stores `conversation_history` as an instance attribute (`self.conversation_history = []`).
*   **Analysis:** In a production ASGI environment (e.g., Uvicorn with multiple workers), an in-memory list fails immediately. A user reconnecting to a different worker loses their history.
*   **Recommendation:** [REQUIRED IMPLEMENTATION] Replace the in-memory list with a Persistent Database-Backed Session (e.g., a `TutorSession` SQLite table or Redis). Given the project's current architecture (SQLite), a new DB table storing conversation history as a JSON array is the most compatible solution without introducing new infrastructure dependencies like Redis.

## TRACK G: DATABASE AND PHASE DEPENDENCIES
**Current State:** Phase 2.13 Cutover Readiness Audit is complete. `PHASE_2_13_CUTOVER_READINESS_REPORT.md` explicitly granted a **GO** for `dsa_coach_reconstructed.db`.
*   **Dependencies:** [VERIFIED EXISTING CAPABILITY] The reconstructed database perfectly matches the SQLAlchemy schema and correctly enforces constraints.
*   **Recommendation:** The production application is formally cleared to cut over to `dsa_coach_reconstructed.db`. Phase 3 relies heavily on the clean `Progress` and `ReviewLog` schemas established in Phase 2.
