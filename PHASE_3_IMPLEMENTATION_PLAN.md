# PHASE 3 — IMPLEMENTATION PLAN

## 1. Objective
Systematically implement the 6 core Intelligence capabilities using the existing architectural foundations, strictly maintaining backward compatibility, test integrity, and data safety.

## 2. Revised Execution Sequence

### Track 1: AI Core & Resilience (Phase 3A)
1. **Enhance `AIGateway`**: 
   - Integrate `tenacity` for asynchronous exponential backoff and retries (Max retries: 3) for transient errors (429, 50x) *before* streaming begins.
   - Implement a circuit breaker to fail-fast during sustained provider outages.
   - Disable `MockLLMProvider` fallback in production.
2. **Session Persistence**:
   - Create a `TutorSession` SQLite table to persist WebSocket conversation history across worker restarts and client reconnects.

### Track 2: Multi-Language Code Analysis (Phase 3B)
1. **AST Analyzer Expansion**:
   - Introduce regex-based structural heuristics for Java and C++ to estimate loop nesting and recursion.
   - Explicitly label Python analysis as `PARSED` and Java/C++ as `HEURISTIC` in the LLM prompt context to set the correct confidence level.

### Track 3: Intelligent Hint Generation (Phase 3B)
1. **Dynamic Hint Engine**:
   - Create `src/modules/tutor/hint_service.py` exposing `/api/v1/tutor/hint`.
   - Implement logic: Fetch static `hints_json`. If requested level exceeds static hints, invoke `AIGateway` dynamically.
   - Apply strict prompt injection guardrails (wrap untrusted code in `[STUDENT_CODE]` delimiters).

### Track 4: AI-Powered Progress Analytics (Phase 3C)
1. **Analytics Synthesis Service**:
   - Aggregate a user's recent `ReviewLog` entries and `SkillMastery` changes.
   - Use `TaskType.GENERAL_QA` to generate a summary of their learning trajectory without inventing or modifying authoritative DB scores.

### Track 5: Adaptive Learning Engine (Phase 3C)
1. **Problem Recommendation Algorithm**:
   - Extend the `/recommendations` endpoint.
   - Apply a dynamic difficulty filter based on the user's mastery level in that concept (Mastery < 40% -> Easy; 40-70% -> Medium; > 70% -> Hard).

## 3. Deployment & Cutover Strategy
- All AI endpoints will be placed under a `/api/v1/intelligence/` or `/api/v1/tutor/` prefix.
- The `dsa_coach_reconstructed.db` is confirmed as the official cutover database for this phase.
