# PHASE 3A — FINAL PRE-IMPLEMENTATION CHECKLIST

This checklist acts as the final gate before beginning the implementation of **Phase 3A: AI Core & Resilience**. It verifies prerequisites, defines the final gateway behavior, specifies the session persistence architecture, and matrices the exact test criteria.

---

## 1. VERIFIED PREREQUISITES

| Requirement | Status | Evidence |
|---|---|---|
| Reconstructed database passed schema tests | **VERIFIED** | `PHASE_2_13_CUTOVER_READINESS_REPORT.md` Section 4 (`alembic check` passed). |
| Physical SQLite constraints exist | **VERIFIED** | Report Section 10 verifies `UniqueConstraint('user_id', 'lesson_id')`. |
| Foreign-key integrity passed | **VERIFIED** | Report Section 10 explicitly ran `PRAGMA foreign_key_check` (0 violations). |
| Original database backups verified | **VERIFIED** | Report Section 2 confirms exact SHA-256 hash matches. |
| No unresolved schema blockers | **VERIFIED** | Report Section 3 & 4 confirm successful migrations without further downgrade needs. |
| DB Configuration understood | **VERIFIED** | Discovered in Phase 2.13 that `tests/conftest.py` drops/creates tables, hiding physical state in tests. |

---

## 2. AI GATEWAY BEHAVIOR SPECIFICATION (Status: NOT IMPLEMENTED)

The following contract *must* be implemented in Phase 3A. Currently, the gateway silently falls back to Mock upon any exception.

*   **Retries:** Maximum of 3 retries (1 initial request + 3 retries).
*   **Retryable Codes:** Only HTTP 429 (Rate Limit), 502, 503, 504 (Server Errors), and network `TimeoutException`/`ConnectError` are retryable. HTTP 400, 401, 403 are permanent and must NOT be retried.
*   **Retry-After Handling:** If HTTP 429 returns a `Retry-After` header, the exponential backoff must respect this value as the minimum wait time.
*   **Backoff Strategy:** Exponential backoff starting at 1s, multiplied by 2, plus random jitter (0-1000ms).
*   **Timeout Policies:** Non-streaming calls: 15 seconds. Streaming calls: 10 seconds for initial connection/first byte; 30 seconds for total read.
*   **Streaming Retries:** Retries are strictly forbidden after the first byte has been successfully streamed to prevent chunk duplication on the client.
*   **Logging:** Provider failures must trigger a structured `logger.error` including `provider_name`, `task_type`, `status_code`, and `attempt_number`.

## 3. CIRCUIT-BREAKER SPECIFICATION (Status: NOT IMPLEMENTED)

*   **States:** `CLOSED` (Healthy), `OPEN` (Failing), `HALF_OPEN` (Recovering).
*   **Trip Threshold:** 5 consecutive retryable failures (Timeouts/50x) within a 60-second rolling window shifts state to `OPEN`.
*   **OPEN Behavior:** All requests immediately fail-fast (raising `ProviderUnavailableException`) for 30 seconds without attempting a network call.
*   **Recovery (`HALF_OPEN`):** After 30s, exactly 1 request is allowed through. If it succeeds, state becomes `CLOSED`. If it fails, state returns to `OPEN` for another 30 seconds.

## 4. PRODUCTION MOCK ISOLATION (Status: NOT IMPLEMENTED)

*   **Rule:** `MockLLMProvider` must never silently replace a real provider in production.
*   **Implementation Requirement:** The Gateway initialization must check `settings.ENVIRONMENT`. If `prod`, remove `MockLLMProvider` from the registered providers list entirely.
*   **Fallback Behavior:** If all real providers fail (or circuit breaker is OPEN) in production, the Gateway must throw a `ServiceUnavailableException`. The API layer (e.g., Tutor WebSocket) catches this and emits: `{"error": "Tutor is currently unavailable. Please try again later."}`.

## 5. TUTOR SESSION PERSISTENCE (Status: NOT IMPLEMENTED)

**Architectural Decision:** SQLite (`TutorSession` table)
*   **Justification:** The DSA AI Coach already heavily relies on SQLite (`aiosqlite`). Introducing Redis solely for chat history adds unnecessary infrastructure overhead. SQLite handles our concurrency requirements if we design the table correctly.
*   **Database Schema:**
    *   `session_id` (UUID, Primary Key)
    *   `user_id` (UUID, Foreign Key to `user.id`, Indexed)
    *   `exercise_id` (UUID, Foreign Key to `exercise.id`, Indexed)
    *   `messages` (JSON string, storing the list of LLMMessage dicts)
    *   `created_at`, `updated_at`, `expires_at` (Datetime)
*   **Constraints & Limits:**
    *   **Context Window Limit:** Max 20 messages per session. Older messages are summarized or truncated.
    *   **Session Expiration:** 24 hours. After this, a new session is created.
    *   **Concurrency:** To avoid SQLite `database is locked` on concurrent WebSocket writes, update the messages array by fetching, appending, and saving. If multiple streams write at once (rare for a single user), standard SQLAlchemy `session.commit()` with optimistic concurrency handles the retry.

---

## 6. PHASE 3A TEST MATRIX

These specific test cases must be written and passed using `httpx.MockTransport` and standard Pytest fixtures:

| Test Case | Description | Criteria |
|---|---|---|
| **T01** | Transient 502 | A 502 triggers exactly 1 retry after backoff, succeeding on the second try. |
| **T02** | HTTP 429 Retry-After | A 429 with `Retry-After: 5` pauses for exactly 5s before retrying. |
| **T03** | Permanent 401 | A 401 throws an exception immediately without retrying. |
| **T04** | Connection Timeout | A timeout exception triggers backoff and retry. |
| **T05** | Max Retry Exhaustion | 4 consecutive 502s trigger 3 retries and finally bubble up the exception. |
| **T06** | No Retry Mid-Stream | If a streaming connection drops after yielding chunk 1, it raises an exception and does NOT retry. |
| **T07** | Circuit Opening | 5 consecutive timeouts flip state to `OPEN`. The 6th request fails instantly without making an HTTP call. |
| **T08** | Circuit Recovery | After 30s in `OPEN`, a successful request in `HALF_OPEN` resets state to `CLOSED`. |
| **T09** | Provider Failover | NIM returns 500, gateway successfully routes the retry to OpenAI (if configured). |
| **T10** | Prod Mock Rejection | Setting `ENV=prod` and requesting Mock provider throws `ProviderNotAllowedError`. |
| **T11** | Tutor Persistence | Reconnecting a WebSocket with the same `session_id` resumes the conversation history from DB. |
| **T12** | Session Authorization | User A attempting to load User B's `session_id` throws HTTP 403. |
| **T13** | Duplicate Message | Sending the exact same payload within 1 second is debounced. |
| **T14** | Concurrent Session Writes | Two rapid requests correctly append to the JSON array without data loss. |

---

## 7. EXPLICIT IMPLEMENTATION SCOPE (PHASE 3A)

**IN SCOPE:**
1. Updating `src/infrastructure/ai/gateway.py` (Retries, Timeout, Circuit Breaker).
2. Updating `src/core/config.py` (Provider toggles, Environment checks).
3. Modifying `TutorConnectionManager` in `src/api/v1/tutor.py` to use sessions instead of an in-memory list.
4. Adding `TutorSession` to SQLAlchemy models (`src/domain/learning/models.py` or new domain) and generating its Alembic migration.
5. Writing tests for T01 - T14.

**OUT OF SCOPE (Deferred to Phase 3B/3C):**
*   Modifying Prompt text for Socratic tutoring.
*   Building Dynamic Hint endpoints.
*   Writing Java/C++ AST analyzers.
*   Building the adaptive recommendation algorithm.

---
**Status:** Awaiting explicit approval to execute Phase 3A Implementation.
