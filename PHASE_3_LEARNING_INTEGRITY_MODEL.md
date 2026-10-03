# PHASE 3 — LEARNING INTEGRITY MODEL

## 1. Evidence Categories
To ensure that DSA AI Coach is a rigorous educational tool, all AI interactions and progress tracking must be grounded in immutable, authoritative evidence.

| Category | Definition | Source of Truth |
|---|---|---|
| **1. Activity** | The learner interacting with the platform (e.g., requesting a hint, viewing a lesson). | `WebSocket` logs, `Quota` consumption. |
| **2. Practice** | The learner submitting code for evaluation. | `Submission` table. |
| **3. External Confirmation** | A verified pass from the LeetCode Companion extension. | `Progress` table (`source_platform='leetcode'`). |
| **4. Internally Evaluated** | Code successfully executed against internal test cases. | `Progress` table (`source_platform='internal'`). |
| **5. Concept Mastery** | The mathematically derived proficiency of a specific algorithmic concept. | `ConceptReviewState` (SM-2 data). |
| **6. Long-term Retention** | The aggregated mastery of broader skills accounting for time decay. | `SkillMastery` table. |

**CRITICAL RULE:** AI-generated analytics must *never* invent mastery or modify authoritative learner scores. The LLM acts solely as a *synthesizer* of the existing database evidence, not as a source of truth for grades.

## 2. Integrity Under Repeated Actions
*   **Repeated Submissions:** Submitting the same failing code multiple times will generate multiple `Submission` records (unless debounced), but will *not* advance the `Progress` or grant XP. 
*   **Duplicate Requests:** The database constraints (e.g., `UNIQUE(user_id, lesson_id)` for Progress, implemented in Phase 2.8/2.12) mathematically prevent duplicate XP or achievement farming. AI operations must wrap DB writes in idempotency checks.

## 3. Adaptive Recommendations
The adaptive learning engine uses the following **Configurable Rules** (initially seeded as heuristics but adjustable via backend configuration):

| Mastery Level | Difficulty Tier Filter |
|---|---|
| **< 40% (Novice)** | Restrict to `Easy` exercises. Prioritize foundational concepts. |
| **40% - 70% (Competent)** | Restrict to `Medium` exercises. Focus on edge-case handling. |
| **> 70% (Master)** | Restrict to `Hard` exercises. Focus on time/space complexity optimization. |

### Grounding Explanations
When the AI recommends a problem, the explanation must be strictly tied to DB evidence. 
* *Bad Explanation (Hallucinated):* "I think you'll like this problem!"
* *Good Explanation (Grounded):* "You are due to review Hash Maps (SM-2 interval reached). Since your mastery is 45%, I have selected a Medium difficulty problem."
