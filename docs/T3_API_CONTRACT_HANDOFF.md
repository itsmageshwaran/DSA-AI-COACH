# T3 Code Frontend / UI Handoff: API & WebSocket Specifications

This document defines the backend contracts, data structures, WebSocket protocol, error states, and session identifiers for T3 Code to implement the frontend user interface, learning sessions, and Miss Minutes interactions.

---

## 1. WebSocket Coaching Protocol

### 1.1 Connection & Authentication
- **Endpoint**: `ws://<host>:<port>/api/v1/tutor?token=<JWT_ACCESS_TOKEN>`
- **Handshake Requirements**:
  - The JWT access token **must** be supplied as the `token` query parameter.
  - If the token is missing, expired, or belongs to an inactive user, the server closes the socket immediately with code `1008 (Policy Violation / Unauthorized)`.

---

### 1.2 Client Inbound Messages
The frontend sends JSON messages over the open WebSocket matching `TutorClientMessage`:

```json
{
  "action": "socratic_coaching",
  "code": "def two_sum(nums, target):\n    # student code\n    return []",
  "execution_result": {
    "status": "failed",
    "failing_input": [2, 7, 11, 15],
    "expected": [0, 1],
    "actual": []
  },
  "ast_analysis": {
    "loops": 2,
    "has_recursion": false
  },
  "session_id": "sess_user123_arrays",
  "difficulty": "medium",
  "concept": "Arrays & Hashing",
  "structured": true
}
```

#### Field Specifications:
| Field | Type | Required | Description |
|---|---|---|---|
| `action` | `string` | **Yes** | Supported values: `"socratic_guide"`, `"socratic_coaching"`, `"code_auditor"`, `"complexity_analyst"`. |
| `code` | `string` | No (default `""`) | Student code up to 15,000 characters. If empty, the server automatically infers that starting guidance is requested. |
| `execution_result` | `object \| null` | No | Sandbox test execution output, containing passed/failed statuses and test case mismatches. |
| `ast_analysis` | `object \| null` | No | Optional client AST extraction (nested loops, recursion flag). |
| `session_id` | `string \| null` | No | Conversation continuity identifier. Defaults to `sess_<user_id>`. |
| `difficulty` | `string \| null` | No | Problem difficulty tier (`easy`, `easy_plus`, `medium`, `medium_plus`, `hard`, `advanced`). |
| `concept` | `string \| null` | No | Topic concept name (e.g., `"Sliding Window"`, `"Two Pointers"`). |
| `structured` | `boolean` | No (default `false`) | If `true` or if action is `"socratic_coaching"`, responses are delivered as validated structured JSON objects rather than free-form token streams. |

---

### 1.3 Server Outbound Events

#### A. Structured Coaching (`action: "socratic_coaching"` or `structured: true`)
Used for signature Socratic guidance, progressive hinting, and Miss Minutes speech bubbles.

```json
// 1. Stream Start
{
  "event": "stream_start",
  "action": "socratic_coaching"
}

// 2. Structured Coaching Payload
{
  "event": "structured_coaching",
  "action": "socratic_coaching",
  "data": {
    "observation": "I notice you are using nested loops to check every pair, which scans the array multiple times.",
    "key_question": "What data structure could remember values you have already inspected in O(1) time?",
    "hint": "Consider calculating the complement (target - current_num) and looking it up in a hash map."
  },
  "sources": [
    "doc_hash_map",
    "doc_two_pointers"
  ]
}

// 3. Stream End
{
  "event": "stream_end",
  "action": "socratic_coaching"
}
```

#### B. Token Streaming (`action: "code_auditor"` or `action: "complexity_analyst"`)
Used for live streaming token output:

```json
// Stream Start
{"event": "stream_start", "action": "code_auditor"}

// Token Chunks
{"event": "token", "chunk": "Your "}
{"event": "token", "chunk": "algorithm "}
{"event": "token", "chunk": "has O(N^2) time complexity..."}

// Stream End
{"event": "stream_end", "action": "code_auditor"}
```

#### C. Guardrail Warning
Emitted when input guardrails detect adversarial or dangerous prompt injection attempts:

```json
{
  "event": "guardrail_warning",
  "message": "Input was flagged by safety guardrails and sanitized.",
  "reasons": ["Instruction Override"]
}
```

#### D. Error States & Fallbacks
When structured output parsing fails or the LLM provider encounters an error:

```json
{
  "event": "structured_coaching_error",
  "action": "socratic_coaching",
  "error": "The AI coach was unable to format structured feedback.",
  "code": "STRUCTURED_COACHING_UNAVAILABLE",
  "fallback_guidance": "Trace your base cases and loop termination manually while the coaching service recovers."
}
```

Or for generic service-level errors:
```json
{
  "error": "An error occurred while generating tutoring feedback. Please try again.",
  "code": "TUTOR_SERVICE_ERROR"
}
```

---

## 2. Core REST APIs for Practice & Topics

### 2.1 Topic Curriculum & Practice Problems
- **`GET /api/v1/topics/{topic_identifier}`**
  - **Query parameters**: `preferred_language=python|javascript|cpp|java`
  - **Headers**: `Authorization: Bearer <token>`
  - **Returns**: Complete topic learning data:
    - `id`, `slug`, `name`, `tagline`, `description`, `why_it_matters`
    - `complexity`: `{ access, search, insertion, deletion, space }`
    - `notes`: Markdown lesson sections
    - `video`: Embed URL and key takeaways
    - `practice_problems`: Sorted by progressive difficulty:
      ```json
      [
        {
          "id": "ex_123",
          "title": "Two Sum",
          "difficulty": "easy",
          "difficulty_rank": 1,
          "is_completed": false,
          "recommended_reason": "Foundational problem to master memory indexing."
        }
      ]
      ```
    - `stats`: `{ total_problems, solved_problems, mastery_percentage, status }`

### 2.2 Next Best Problem Recommendation
- **`GET /api/v1/recommendations/next`**
  - **Headers**: `Authorization: Bearer <token>`
  - **Returns**: Next optimal practice challenge determined by roadmap phase and difficulty progression:
    ```json
    {
      "exercise_id": "ex_sliding_window_1",
      "title": "Longest Substring Without Repeating Characters",
      "difficulty": "medium",
      "concept": "Arrays",
      "roadmap_phase": "Arrays",
      "reason": "You've demonstrated enough mastery in Easy problems to begin Medium."
    }
    ```

### 2.3 Learning Roadmap
- **`GET /api/v1/learning/roadmap`**
  - **Headers**: `Authorization: Bearer <token>`
  - **Returns**: Full career-aligned curriculum phases (`LOCKED`, `CURRENT`, `COMPLETED`), with lesson completion percentages.

### 2.4 Code Execution & Submission
- **`POST /api/v1/execution/submit`**
  - **Payload**:
    ```json
    {
      "exercise_id": "ex_123",
      "code": "def solution(): ..."
    }
    ```
  - **Returns**:
    ```json
    {
      "id": "sub_456",
      "status": "passed" | "failed",
      "feedback": "All test cases passed in 42ms.",
      "new_achievements": [
        {
          "type": "FIRST_STEP",
          "title": "First Step",
          "description": "Solved your first DSA exercise!"
        }
      ],
      "next_problem": { ... }
    }
    ```

### 2.5 Billing Quotas & Limits
- **`GET /api/v1/billing/quota`**
  - **Headers**: `Authorization: Bearer <token>`
  - **Returns**:
    ```json
    {
      "limits": {
        "ai_requests_daily": 1000,
        "ai_tokens_daily": 1000000,
        "code_executions_daily": 1000,
        "tutor_messages_daily": 1000
      }
    }
    ```
