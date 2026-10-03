# PHASE 3 — API DESIGN

## Overview
This document specifies the new and modified API contracts required for the Intelligence Core. Existing contracts will remain backward compatible.

---

## 1. Intelligent Hint Generation

**Endpoint**: `POST /api/v1/tutor/hint`  
**Description**: Retrieves the next progressive hint for a specific exercise. Falls back to dynamic AI generation if static hints are exhausted.

**Request Body (`HintRequest`)**:
```json
{
  "exercise_id": "uuid-string",
  "current_code": "def two_sum(nums, target):\n    pass",
  "language": "python",
  "requested_level": 3
}
```

**Response (`HintResponse`)**:
```json
{
  "hint_level": 3,
  "is_dynamic": false,
  "content": "Think about how you can store the difference between the target and the current number.",
  "type": "conceptual" // conceptual | algorithmic | complexity
}
```

---

## 2. Adaptive Learning Recommendations

**Endpoint**: `GET /api/v1/recommendations/adaptive`  
**Description**: Maps spaced-repetition concept queues to specific, actionable exercise recommendations scaled to user difficulty.

**Query Parameters**:
*   `limit` (int, default: 3): Number of recommended exercises.

**Response (`AdaptiveRecommendationResponse`)**:
```json
{
  "recommendations": [
    {
      "exercise_id": "uuid-string",
      "title": "Two Sum",
      "concept_id": "uuid-string",
      "reasoning": "Due for review (SM-2). Difficulty matched to your 45% mastery level.",
      "difficulty_tier": "Easy"
    }
  ]
}
```

---

## 3. AI-Powered Progress Analytics

**Endpoint**: `GET /api/v1/progress/analytics/synthesis`  
**Description**: Returns an LLM-synthesized textual report of the user's learning profile over the last 30 days.

**Response (`ProgressSynthesisResponse`)**:
```json
{
  "generated_at": "2026-10-03T12:00:00Z",
  "strengths": ["Consistent mastery of Hash Maps.", "Optimal time complexity achieved in 80% of attempts."],
  "weaknesses": ["Frequent boundary condition errors in Array traversal.", "Struggling with conceptualizing dynamic programming state."],
  "actionable_advice": "Focus on the Sliding Window pattern. Recommended to complete 3 Easy Array exercises."
}
```

---

## 4. Tutor WebSocket Extensions

**Endpoint**: `WS /api/v1/tutor`  
**Description**: Existing endpoint will accept new payload actions and context metadata.

**New Client Payload (`chat_message`)**:
```json
{
  "action": "chat_message",
  "message": "I don't understand why the space complexity is O(N).",
  "code": "...",
  "context_overrides": {
    "session_id": "uuid-string" // Used to retrieve conversation history
  }
}
```
