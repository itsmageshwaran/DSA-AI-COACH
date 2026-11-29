# T3 Code Frontend / UI Handoff: API, WebSocket & Environment Specifications

This document defines the backend contracts, data structures, WebSocket protocol, error states, environment variables, and Miss Minutes companion mounting specifications for T3 Code to implement and polish the frontend user interface.

---

## 1. Environment Variable Specifications

All configuration variables are managed in `src/core/config/settings.py` (backend) and `frontend/src/services/api.ts` (frontend).

### 1.1 Backend Environment Variables (`.env`)
| Environment Variable | Supported Aliases | Default | Description |
|---|---|---|---|
| `ENVIRONMENT` | `APP_ENV` | `development` | Deployment environment: `development`, `staging`, or `production`. |
| `DATABASE_URL` | — | `sqlite+aiosqlite:///./app.db` | Async SQLAlchemy database connection string (SQLite or PostgreSQL). |
| `REDIS_URL` | — | `redis://localhost:6379/0` | Async Redis connection string for caching, rate limiting, and ARQ jobs. |
| `JWT_SECRET_KEY` | — | `change-me-in-production...` | Secret key used to sign and verify HS256 JWT tokens. |
| `DSA_NIM_API_KEY` | `NIM_API_KEY`, `NVIDIA_API_KEY` | `""` | NVIDIA NIM API key for cloud inference. |
| `DSA_OPENAI_API_KEY` | `OPENAI_API_KEY` | `""` | OpenAI API key fallback. |
| `DSA_AI_DEFAULT_PROVIDER` | `AI_DEFAULT_PROVIDER` | `nim` | Default AI provider: `"nim"`, `"openai"`, or `"mock"`. |
| `NIM_BASE_URL` | — | `https://integrate.api.nvidia.com/v1` | Base URL for NVIDIA NIM inference. |
| `MONGODB_URL` | — | `mongodb://localhost:27017` | MongoDB connection URI for analytics telemetry. |
| `MONGODB_DB_NAME` | — | `dsa_ai_coach_analytics` | MongoDB database name. |
| `GITHUB_CLIENT_ID` | — | `""` | GitHub OAuth client ID. |
| `GITHUB_CLIENT_SECRET` | — | `""` | GitHub OAuth client secret. |
| `GITHUB_REDIRECT_URI` | — | `http://localhost:5173/auth/callback` | Authorized GitHub OAuth redirect callback. |
| `BILLING_MODE` | — | `mock` | Billing execution mode: `mock`, `stripe_sandbox`, or `stripe_live`. |
| `STRIPE_SECRET_KEY` | — | `""` | Stripe secret API key (`sk_test_...`). |
| `STRIPE_WEBHOOK_SECRET` | — | `""` | Stripe webhook signing secret (`whsec_...`). |
| `STRIPE_SUCCESS_URL` | — | `http://localhost:5173/progress?checkout=success` | Post-checkout success redirect URL. |
| `STRIPE_CANCEL_URL` | — | `http://localhost:5173/progress?checkout=cancel` | Checkout cancel redirect URL. |
| `RATE_LIMIT_ENABLED` | — | `true` | Enforces tiered daily request and token rate limits. |

### 1.2 Frontend Environment Variables (`frontend/.env`)
| Environment Variable | Default | Description |
|---|---|---|
| `VITE_API_URL` | `/api/v1` (dev) / `http://127.0.0.1:8000/api/v1` | Base URL for REST API endpoints. |
| `VITE_WS_URL` | `ws://<host>/ws` | Base URL for WebSocket connections. The tutor socket connects to `${VITE_WS_URL}/tutor`. |

---

## 2. WebSocket Coaching Protocol

### 2.1 Connection & Authentication
- **Endpoints**:
  - Primary: `ws://<host>:<port>/ws/tutor?token=<JWT_ACCESS_TOKEN>` (mounted at `/ws/tutor`)
  - API Router Alias: `ws://<host>:<port>/api/v1/ws/tutor?token=<JWT_ACCESS_TOKEN>`
- **Client Resolution**:
  The client computes `const wsUrl = `${WS_BASE}/tutor?token=${encodeURIComponent(token)}`;` where `WS_BASE` defaults to `ws://<host>/ws`.
- **Handshake Requirements**:
  - The JWT access token **must** be supplied as the `token` query parameter and must contain `"type": "access"`.
  - Refresh tokens or missing/invalid tokens are rejected immediately prior to any database lookups with code `1008 (Policy Violation / Unauthorized)`.

---

### 2.2 Client Inbound Messages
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
| `action` | `string` | **Yes** | Supported values: `"socratic_guide"`, `"socratic_coaching"`, `"code_auditor"`, `"complexity_analyst"`, `"agent_coach"`. |
| `code` | `string` | No (default `""`) | Student code up to 15,000 characters. If empty, the server infers starting guidance. |
| `execution_result` | `object \| null` | No | Sandbox test execution output, containing passed/failed statuses and test case mismatches. |
| `ast_analysis` | `object \| null` | No | Optional client AST extraction (nested loops, recursion flag). |
| `session_id` | `string \| null` | No | Conversation continuity identifier. Defaults to `sess_<user_id>`. |
| `difficulty` | `string \| null` | No | Problem difficulty tier (`easy`, `easy_plus`, `medium`, `medium_plus`, `hard`, `advanced`). |
| `concept` | `string \| null` | No | Topic concept name (e.g., `"Sliding Window"`, `"Two Pointers"`). |
| `structured` | `boolean` | No (default `false`) | If `true` or if action is `"socratic_coaching"`, responses are delivered as validated structured JSON objects rather than free-form token streams. |

---

### 2.3 Server Outbound Events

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

#### B. Tool-Backed Agent Coaching (`action: "agent_coach"`)
Delivers multi-step tool audit results (AST analysis, sandbox execution, and RAG retrieval traces):

```json
{
  "event": "agent_coaching",
  "action": "agent_coach",
  "session_id": "sess_123",
  "data": {
    "final_output": "Your boundary condition fails when target is negative.",
    "tool_trace": [
      {"tool": "inspect_ast", "success": true, "latency_ms": 12},
      {"tool": "execute_code", "success": true, "latency_ms": 85}
    ],
    "rag_sources": ["doc_sliding_window"],
    "provider_supports_tools": true,
    "termination_reason": "task_completed"
  }
}
```

#### C. Token Streaming (`action: "code_auditor"` or `action: "complexity_analyst"`)
Used for live streaming token output:

```json
// Stream Start
{"event": "stream_start", "action": "code_auditor"}

// Token Chunks
{"event": "token", "chunk": "Your algorithm has O(N^2) time complexity..."}

// Stream End
{"event": "stream_end", "action": "code_auditor"}
```

#### D. Guardrail Warning
Emitted when input guardrails detect adversarial or dangerous prompt injection attempts:

```json
{
  "event": "guardrail_warning",
  "message": "Input was flagged by safety guardrails and sanitized.",
  "reasons": ["Instruction Override"]
}
```

#### E. Error States & Mock Boundaries
In normal application mode, authorization or service failures produce an **explicit unavailable state**. Mock responses are strictly isolated to explicit test/eval mode and never silently substituted for live coaching.

```json
// Structured Coaching Failure (falls back to safe manual trace hint)
{
  "event": "structured_coaching_error",
  "action": "socratic_coaching",
  "error": "The AI coach was unable to format structured feedback.",
  "code": "STRUCTURED_COACHING_UNAVAILABLE",
  "fallback_guidance": "Trace your base cases and loop termination manually while the coaching service recovers."
}

// Service / Provider Unavailable Error
{
  "error": "An error occurred while generating tutoring feedback. Please try again.",
  "code": "TUTOR_SERVICE_ERROR"
}
```

---

## 3. Miss Minutes Animated Companion Mounting

The signature Miss Minutes animated mascot is located in `frontend/src/features/companion/`:

### 3.1 Component Architecture
- `AnimatedCompanion.tsx`: Floating interactive companion dock at bottom-right (`bottom-16 right-3 sm:bottom-5 sm:right-5`).
- `MascotSvg.tsx`: High-fidelity SVG character rendering amber holographic glow, clock hands, face, expressions, gloves, and shoes.
- `animationMath.ts`: Pure mathematical state interpolation for floating bounce, blinking, clock ticking, and limb poses.
- `useReducedMotion.ts`: Accessibility hook syncing with system `prefers-reduced-motion` and user manual toggles.

### 3.2 Mounting in `ProblemWorkspacePage.tsx`
`AnimatedCompanion` is mounted directly in `/problems/:problemId` as:

```tsx
<AnimatedCompanion
  state={companionState}
  latestCoaching={latestStructuredCoaching}
  problemTitle={problem.title}
  onOpenCoach={() => {
    selectRightOrMobile('coach');
  }}
/>
```

### 3.3 Companion State Mapping
| State | Trigger Conditions | Visual & Behavioral Reaction |
|---|---|---|
| `greeting` | Problem opened, initial welcome message. | Waves hand, warm smile, speech bubble: *"Hey y'all! I'm Miss Minutes."* |
| `idle` | Student is typing or reading; no active execution. | Subtle breathing float, occasional blink, quiet clock hands ticking. |
| `thinking` | `isStreaming || isExecuting` | Pulse animation, concentrated eyes, hands thinking on chin. |
| `explaining` | New structured coaching feedback arrives. | Points to workspace, mouth open, speech bubble displays observation & key question. |
| `celebrating` | Test cases pass or submission accepted (`status === "accepted"`). | Confetti bounce, eyes curved upward, cheering arms raised. |
| `unavailable` | WebSocket error or service disconnect. | Concerned expression, connection error pill, option to reconnect. |

---

## 4. Core REST APIs for Practice & Topics

### 4.1 Topic Curriculum & Practice Problems
- **`GET /api/v1/topics/{topic_identifier}`**
  - **Query parameters**: `preferred_language=python|javascript|cpp|java`
  - **Headers**: `Authorization: Bearer <token>`
  - **Returns**: Complete topic learning data:
    - `id`, `slug`, `name`, `tagline`, `description`, `why_it_matters`
    - `complexity`: `{ access, search, insertion, deletion, space }`
    - `notes`: Markdown lesson sections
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

### 4.2 Next Best Problem Recommendation
- **`GET /api/v1/recommendations/next`**
  - **Headers**: `Authorization: Bearer <token>`
  - **Returns**: Next optimal practice challenge determined by roadmap phase and difficulty progression.

### 4.3 Code Execution & Submission
- **`POST /api/v1/execution/submit`**
  - **Payload**:
    ```json
    {
      "exercise_id": "ex_123",
      "code": "def solution(): ...",
      "language": "python",
      "entrypoint": "twoSum"
    }
    ```
  - **Returns**:
    ```json
    {
      "id": "sub_456",
      "status": "accepted" | "failed",
      "feedback": "All test cases passed in 42ms.",
      "execution": { ... },
      "new_achievements": [ ... ]
    }
    ```

### 4.4 Session Continuity
- **`GET /api/v1/ai/tutor-sessions/latest?problem_id={problemId}`**
  - **Headers**: `Authorization: Bearer <token>`
  - **Returns**:
    ```json
    {
      "session_id": "sess_user1_two_sum",
      "problem_id": "ex_123",
      "messages": [
        {"role": "user", "content": "..."},
        {"role": "assistant", "content": "..."}
      ]
    }
    ```
