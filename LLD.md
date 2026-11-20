# Low-Level Design (LLD)
## DSA AI Coach — Detailed Technical Implementation Specification

**Candidate / Author:** Mageshwaran T (Squad 83, SRM University AP)  
**System:** DSA AI Coach Platform  
**Target Environment:** Local Dev (Windows x64 / Python 3.13) & Production (Docker / Linux x86_64)  
**Document Version:** 2.4.0  

---

## 1. Database Schema & Data Models

The persistence layer uses SQLAlchemy 2.0 with asynchronous declarative models. The system runs SQLite via `aiosqlite` in development and PostgreSQL via `asyncpg` in production.

```mermaid
erDiagram
    USERS ||--o{ USER_PROFILES : has
    USERS ||--o{ SUBMISSIONS : submits
    USERS ||--o{ AI_USAGE_RECORDS : generates
    USERS ||--o{ USER_ACHIEVEMENTS : unlocks
    COURSES ||--o{ MODULES : contains
    MODULES ||--o{ LESSONS : contains
    LESSONS ||--o{ EXERCISES : offers
    EXERCISES ||--o{ SUBMISSIONS : evaluated_by

    USERS {
        uuid id PK
        string email UK
        string hashed_password
        string full_name
        string role
        boolean is_active
        boolean is_superuser
        timestamp created_at
    }

    USER_PROFILES {
        uuid id PK
        uuid user_id FK
        string career_goal
        string experience_level
        string preferred_language
        boolean onboarding_completed
    }

    EXERCISES {
        string id PK
        string title
        string difficulty
        string difficulty_tier
        string concept_name
        text instructions
        text starter_code
        json test_cases_json
        string leetcode_url
        string leetcode_slug
        boolean is_active
    }

    SUBMISSIONS {
        uuid id PK
        uuid user_id FK
        string exercise_id FK
        text submitted_code
        string status
        float execution_time_ms
        int memory_used_kb
        int tests_passed
        int total_tests
        string verification_type
        timestamp created_at
    }

    AI_USAGE_RECORDS {
        uuid id PK
        uuid user_id FK
        string provider
        string model
        int prompt_tokens
        int completion_tokens
        int total_tokens
        float latency_ms
        string task_type
        boolean is_estimated
        timestamp created_at
    }
```

---

## 2. Socratic Output Validation Engine

### 2.1 Pydantic Output Contracts (`src/infrastructure/ai/structured_output.py`)
To prevent answer-spoiling and hallucinated formats, the Socratic Tutor relies on strict Pydantic schemas:

```python
class SocraticCoachingOutput(BaseModel):
    """Guaranteed structured output contract for Socratic Tutoring."""
    model_config = ConfigDict(extra="ignore", str_strip_whitespace=True)

    observation: str = Field(
        ...,
        min_length=10,
        description="Specific observation of code patterns without giving away the answer.",
    )
    key_question: str = Field(
        ...,
        min_length=10,
        description="Socratic guiding question prompting critical thought.",
    )
    hint: str = Field(
        ...,
        min_length=10,
        description="Targeted directional hint nudging toward optimal complexity.",
    )
```

### 2.2 Extraction & Retry Pipeline (`src/infrastructure/ai/structured_parser.py`)
```mermaid
flowchart TD
    RawText["Raw LLM Output Text"] --> Clean["Sanitize Markdown Fences (```json ... ```)"]
    Clean --> Parse["json.loads()"]
    Parse -->|JSON Parse Error| Regex["Regex JSON Matcher ({...})"]
    Regex -->|Regex Match Found| Parse
    Regex -->|Regex Match Failed| Err["Raise StructuredOutputValidationError"]
    Parse --> Validate["SocraticCoachingOutput.model_validate()"]
    Validate -->|Pydantic Success| Done["Return Validated Socratic Object"]
    Validate -->|Pydantic Validation Error| Retry{"Attempt < Max Retries?"}
    Retry -->|Yes| PromptRetry["Construct Retry Prompt with Validation Error Details"]
    PromptRetry --> Gen["Call LLM Again"]
    Gen --> RawText
    Retry -->|No| Err
```

---

## 3. WebSocket Real-Time Tutoring Protocol

### 3.1 Endpoint & Authentication
- **Path:** `/ws/tutor` (mounted at root and `/api/v1/ws/tutor`).
- **Protocol:** `WebSocket` over HTTP/1.1 or HTTP/2.
- **Authentication:** Query parameter `?token=<JWT_ACCESS_TOKEN>`. The connection is validated via `decode_token(token)`. If invalid or user inactive, close frame `1008 Policy Violation` is issued.

### 3.2 Client Request Frame (`TutorClientMessage`)
```json
{
  "action": "socratic_guide",
  "code": "def two_sum(nums, target):\n    for i in range(len(nums)):\n        for j in range(i+1, len(nums)):\n            if nums[i] + nums[j] == target: return [i, j]",
  "execution_result": { "success": true, "tests_passed": 3, "total_tests": 3 },
  "ast_analysis": { "has_nested_loops": true, "loop_depth": 2 },
  "difficulty": "easy",
  "concept": "Hash Table",
  "structured": true
}
```

### 3.3 Server Response Frames
- **Stream Start:**
  ```json
  { "event": "stream_start", "action": "socratic_guide" }
  ```
- **Structured Coaching Response:**
  ```json
  {
    "event": "structured_coaching",
    "action": "socratic_guide",
    "data": {
      "observation": "Your current code uses a brute-force approach iterating over all possible pairs.",
      "key_question": "Could you trade space for time by storing seen values to check complements in O(1)?",
      "hint": "Consider using a Hash Map to store elements and their indices as you iterate through the array."
    },
    "sources": ["doc_prefix_sums", "doc_dynamic_programming_2d"]
  }
  ```
- **Stream End:**
  ```json
  { "event": "stream_end", "action": "socratic_guide" }
  ```

---

## 4. Vector RAG & Retrieval Subsystem

### 4.1 Subword N-gram Feature Hashing Algorithm
For zero-dependency, deterministic offline retrieval, `SubwordHashEmbeddingService` generates a 128-dimensional dense vector:

1. **Tokenization:** Converts input text into lowercase words and character 3-grams:
   $$\text{Tokens}(T) = \text{words}(T) \cup \{c_{i}c_{i+1}c_{i+2} \mid c \in \text{words}(T)\}$$
2. **Feature Hashing:** Each token is hashed via MD5:
   $$h = \text{MD5}(\text{token})$$
   $$\text{index} = h \pmod d \quad (d = 128)$$
   $$\text{sign} = \begin{cases} +1.0 & \text{if bit 16 is 1} \\ -1.0 & \text{if bit 16 is 0} \end{cases}$$
3. **L2 Normalization:**
   $$\vec{v}_{\text{norm}} = \frac{\vec{v}}{\|\vec{v}\|_{2} + 10^{-12}}$$

### 4.2 Semantic Embeddings (`OpenAIEmbeddingService`)
- **Model:** `text-embedding-3-small` (1536 dimensions).
- **Endpoint:** `POST https://api.openai.com/v1/embeddings`.
- **Fail-Fast Safety:** Throws `EmbeddingConfigurationError` if `DSA_OPENAI_API_KEY` is missing or mock; never silently compares 128d hash vectors against 1536d semantic vectors.

---

## 5. Security & Static Analysis Engine

### 5.1 AST Security Visitor (`src/infrastructure/execution/runners/python_runner.py`)
Before executing any Python submission:
1. `ast.parse(code)` compiles code into an Abstract Syntax Tree.
2. `SecurityNodeVisitor` visits all nodes:
   - `ast.Import` / `ast.ImportFrom`: Checks module name against a strict whitelist (`math`, `collections`, `heapq`, `bisect`, `typing`, `itertools`, `re`).
   - `ast.Call`: Checks function calls against forbidden built-ins (`eval`, `exec`, `__import__`, `open`, `compile`, `getattr`, `setattr`).
   - Rejects attribute access to `__code__`, `__subclasses__`, `__globals__`.
3. If forbidden syntax is detected, code execution is aborted immediately with `SecurityException`.

### 5.2 Tree-sitter Language Adapter (`src/infrastructure/execution/parser/`)
- Uses `tree-sitter==0.23.1` and `tree-sitter-python==0.23.1` precompiled binary wheels for Python 3.13 on Windows x64.
- Provides syntax-error-resilient parsing so partial code submitted by students can still be analyzed for loop depth, recursion patterns, and variable naming conventions.

---

## 6. FinOps & Telemetry Attribution Engine

### 6.1 Token Billing Across Validation Failures
To prevent denial-of-wallet attacks and accurately account for provider spend:
1. When an LLM API call completes, `record_llm_telemetry()` is invoked immediately with returned `prompt_tokens`, `completion_tokens`, and `user_id`.
2. Even if downstream JSON parsing fails or requires a retry, the consumed tokens are permanently recorded in `AIUsageTracker`.
3. Process-memory storage utilizes `threading.Lock()` to ensure thread-safety during concurrent asynchronous requests.

### 6.2 Role-Based Usage Authorization
```python
@router.get("/ai/usage/me")
async def get_my_usage(current_user: User = Depends(get_current_active_user)):
    """Students can strictly access only their own token attribution history."""
    return usage_tracker.get_user_summary(user_id=current_user.id)

@router.get("/ai/usage/system")
async def get_system_usage(current_user: User = Depends(require_admin_role)):
    """Admin-only endpoint providing global platform consumption metrics."""
    return usage_tracker.get_system_summary()
```
