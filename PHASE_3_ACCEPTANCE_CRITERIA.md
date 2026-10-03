# PHASE 3 — ACCEPTANCE CRITERIA

These criteria must be met before Phase 3 can be considered complete.

## Phase 3A: AI Core & Resilience
1. [ ] The `AIGateway` distinguishes between transient (429, 50x) and permanent (400, 401, 403) errors.
2. [ ] The `AIGateway` retries transient errors up to 3 times with exponential backoff using `tenacity`.
3. [ ] If an error occurs mid-stream, the stream aborts gracefully and emits an error token to the client. It does *not* retry and duplicate tokens.
4. [ ] A circuit breaker temporarily halts requests to a failing provider (e.g., NIM) after 5 consecutive failures, failing fast to prevent request pileup.
5. [ ] The `MockLLMProvider` is strictly disabled in production (`ENV=prod`). Fallbacks result in a user-facing error message, not mocked strings.
6. [ ] A database-backed `TutorSession` (or `ChatSession`) table is created in SQLite to persist conversation history across WebSocket reconnects.

## Phase 3B: Multi-Language & Hint Intelligence
1. [ ] Java and C++ submissions receive structural heuristics (e.g., counting `for` and `while` keywords) to estimate complexity, explicitly marked with a `HEURISTIC` confidence level.
2. [ ] The `/api/v1/tutor/hint` endpoint returns static hints sequentially. Once static hints are exhausted, it invokes the `AIGateway` to generate a dynamic, AST-aware hint.
3. [ ] Dynamic hints strictly adhere to progressive disclosure (they do not output code blocks containing the solution).

## Phase 3C: Progress Analytics & Recommendations
1. [ ] The `/api/v1/progress/analytics/synthesis` endpoint successfully aggregates `ReviewLog` and `SkillMastery` data into a prompt.
2. [ ] The LLM returns a strictly formatted JSON or Markdown response containing strengths, weaknesses, and actionable advice.
3. [ ] The `/api/v1/recommendations/adaptive` endpoint accurately filters `Exercise` tables based on the user's `SkillMastery` difficulty thresholds (<40% Easy, 40-70% Medium, >70% Hard).
