# High-Level Design (HLD)
## DSA AI Coach — Distributed Architectural Blueprint

**Candidate / Author:** Mageshwaran T (Squad 83, SRM University AP)  
**System:** DSA AI Coach Platform  
**Target Environment:** Local Dev (Windows x64 / Python 3.13) & Production (Docker / Linux x86_64)  
**Document Version:** 2.4.0  

---

## 1. System Architecture Overview

DSA AI Coach follows a **Modular Monolithic Clean Architecture** with distinct presentation, domain, infrastructure, and intelligence layers. The platform delivers synchronous REST APIs for curriculum and progress tracking alongside bidirectional, low-latency WebSockets for real-time Socratic coaching.

```mermaid
graph TD
    subgraph Client_Layer["Client Presentation Layer"]
        SPA["React 19 SPA (Vite + Tailwind v4)"]
        EXT["LeetCode Companion (Chrome Manifest V3)"]
    end

    subgraph Gateway_Layer["API Gateway & Communication Layer"]
        FASTAPI["FastAPI Application (Uvicorn ASGI)"]
        CORS["CORS & Host Validation"]
        AUTH_MID["JWT Auth & Request ID Middleware"]
        METRICS["Prometheus Metrics Middleware"]
    end

    subgraph Core_Layer["Domain & Application Core (Clean Architecture)"]
        AUTH_SVC["Auth & User Service"]
        LEARN_SVC["Curriculum & Learning Service"]
        EXEC_SVC["Code Execution Service"]
        TUTOR_SVC["Socratic Tutor Service"]
        ENTITLE_SVC["Entitlement & FinOps Service"]
    end

    subgraph Intelligence_Layer["Socratic Intelligence & RAG Subsystem"]
        AI_GW["Unified AI Gateway (Circuit Breaker & Fallback)"]
        PROV_NIM["NVIDIA NIM Provider"]
        PROV_OAI["OpenAI Provider"]
        PROV_MOCK["Deterministic Mock Provider"]
        RAG["Vector Retriever (Cosine Similarity)"]
        EMB_HASH["128d Subword Hash Embedder (Offline)"]
        EMB_OAI["1536d OpenAI Embedder (Semantic)"]
    end

    subgraph Sandbox_Layer["Execution & Security Sandboxing"]
        AST_SEC["Python AST Security Analyzer"]
        TREE_SITTER["Tree-sitter 0.23.1 Structural Parser"]
        RUN_PY["Python In-Process Sandbox"]
        RUN_FAIL["Non-Python Stubs (Fail-Closed SYSTEM_ERROR)"]
    end

    subgraph Persistence_Layer["Data Persistence & Caching"]
        SQLITE["SQLite + aiosqlite (Local Dev)"]
        PG["PostgreSQL + asyncpg (Production Target)"]
        REDIS["Redis Connection Pool (Pub/Sub & Cache)"]
    end

    SPA -->|REST HTTP/1.1| FASTAPI
    SPA -->|WebSocket /ws/tutor| FASTAPI
    EXT -->|REST /submissions/external| FASTAPI
    
    FASTAPI --> CORS --> AUTH_MID --> METRICS
    METRICS --> AUTH_SVC & LEARN_SVC & EXEC_SVC & TUTOR_SVC & ENTITLE_SVC
    
    TUTOR_SVC --> AI_GW
    AI_GW --> PROV_NIM & PROV_OAI & PROV_MOCK
    TUTOR_SVC --> RAG
    RAG --> EMB_HASH & EMB_OAI

    EXEC_SVC --> AST_SEC --> TREE_SITTER --> RUN_PY
    EXEC_SVC --> RUN_FAIL

    AUTH_SVC & LEARN_SVC & ENTITLE_SVC --> SQLITE & PG
    AI_GW & FASTAPI --> REDIS
```

---

## 2. Layer & Component Decomposition

### 2.1 Client Presentation Layer
- **Framework:** React 19 bootstrapped with Vite 8.
- **Styling & Design System:** Tailwind CSS v4 with custom design tokens (`accent`, `surface`, `border`, `bg-background`).
- **Code Editor:** Monaco Editor with syntax highlighting, custom autocomplete, and dark/light system theme integration.
- **State & Data Fetching:** Native `fetchWithAuth` wrapper with automatic JWT header attachment, token renewal, and React Context providers (`AuthContext`, `ThemeContext`).

### 2.2 Chrome Companion Extension (Manifest V3)
- Injected content script targeting `leetcode.com/problems/*`.
- Bridges user problem context, code attempts, and external execution results back to the primary learning platform.

### 2.3 API Gateway & Communication Layer
- **ASGI Server:** Uvicorn running FastAPI.
- **Middleware Chain:**
  1. `TrustedHostMiddleware`: Whitelists authorized host headers.
  2. `CORSMiddleware`: Strict origin reflection with credentials allowed.
  3. `GZipMiddleware`: Response compression for payloads > 500 bytes.
  4. `RequestIDMiddleware`: Injects correlation UUIDs into logging and headers.
  5. `PrometheusMetricsMiddleware`: Tracks request duration, status codes, and endpoint throughput.

### 2.4 Domain & Application Core (Clean Architecture)
```
src/
├── domain/                  # Pure enterprise business logic (no external dependencies)
│   ├── auth/models.py       # User, Role, UserProfile entities
│   ├── learning/models.py   # Course, Module, Lesson, Exercise entities
│   └── execution/models.py  # Submission, TestResult, ExecutionResult
├── modules/                 # Application use-case services
│   ├── auth/service.py      # Registration, authentication, password verification
│   ├── learning/service.py  # Path progression, curriculum navigation
│   └── billing/service.py   # Quota consumption, entitlement validation
└── infrastructure/          # External integrations, DB drivers, AI providers
    ├── database/            # SQLAlchemy 2.0 AsyncEngine, Unit of Work, Repositories
    ├── ai/                  # Gateway, circuit breakers, structured parser, guardrails
    └── execution/           # AST analyzers, Tree-sitter adapters, language runners
```

### 2.5 Socratic Intelligence & Vector RAG Layer
- **Unified AI Gateway:** Decouples business logic from upstream AI vendors. Employs a Circuit Breaker pattern with exponential backoff and jitter.
- **Vector Retrieval:**
  - In-memory dense vector store (`VectorStore`) computing exact cosine similarities.
  - Supports dual embeddings: `OpenAIEmbeddingService` (1536-dimensional semantic) and `SubwordHashEmbeddingService` (128-dimensional deterministic n-gram lexical fallback).
  - Cross-model vector comparisons are strictly prevented via model dimension and identifier verification.

### 2.6 Sandboxed Code Execution Subsystem
- **Python AST Visitor:** Inspects the parsed abstract syntax tree to reject forbidden imports (`os`, `sys`, `subprocess`, `socket`, `shutil`), built-in overrides (`eval`, `exec`, `globals`, `__import__`), and file I/O before any execution takes place.
- **Tree-sitter Parser Integration (Phase 3B.1):** High-speed C-extension runtime providing robust syntax-error recovery and concrete syntax tree traversal.
- **Unsupported Language Runners:** Java, C++, JavaScript, and Go runners strictly fail closed (`SYSTEM_ERROR`) to preserve grading integrity until isolated gVisor/container workers are deployed.

---

## 3. Data Flow Architecture

### 3.1 Socratic Tutoring Interaction Flow
```mermaid
sequenceDiagram
    autonumber
    actor Student
    participant Browser as React Frontend
    participant WS as WebSocket (/ws/tutor)
    participant Guard as Input Guardrail
    participant RAG as Vector Retriever
    participant Gateway as AI Gateway
    participant LLM as AI Provider (NIM/OpenAI)
    participant Parser as Structured Output Parser
    participant DB as SQLite / PostgreSQL

    Student->>Browser: Click "💡 Hint" (Quick Inquiry)
    Browser->>WS: JSON { action: 'socratic_guide', code: '...', structured: true }
    WS->>Guard: Validate code against injection/jailbreaks
    Guard-->>WS: Input Safe
    WS->>RAG: Retrieve pedagogical DSA snippets
    RAG-->>WS: Return top-k matches with document IDs
    WS->>Gateway: Generate coaching prompt with context
    Gateway->>LLM: Dispatch completion request
    LLM-->>Gateway: Return raw candidate text
    Gateway-->>WS: Raw LLMResponse
    WS->>Parser: Validate JSON against SocraticCoachingOutput schema
    alt Validation Succeeded
        Parser-->>WS: SocraticCoachingOutput (observation, key_question, hint)
        WS->>Browser: emit "structured_coaching" { data, sources }
        Browser->>Student: Render Blue/Amber/Emerald Cards
    else Validation Failed (Retry 1)
        WS->>Gateway: Retry with explicit error feedback
        Gateway->>LLM: Re-generate
        LLM-->>WS: Return raw candidate text
        WS->>Parser: Validate JSON
        alt Retry Succeeded
            Parser-->>WS: Valid SocraticCoachingOutput
            WS->>Browser: emit "structured_coaching"
        else Retry Failed
            WS->>Browser: emit "structured_coaching_error" (fallback guidance)
        end
    end
    WS->>DB: Log tokens & latency to AIUsageRecord (Billed regardless of JSON validity)
```

---

## 4. Security & Trust Boundaries

| Boundary | Threat Vector | Mitigation Strategy |
| :--- | :--- | :--- |
| **Client → API** | Man-in-the-Middle, Replay attacks | HTTPS/WSS required in production; JWT Bearer tokens with short expiry (15m access, 7d refresh). |
| **Untrusted Code** | Arbitrary Code Execution, Resource Exhaustion | In-process Python AST security visitor + Tree-sitter syntax gate. Process timeout limits (3s max). |
| **Prompt Injection**| System prompt leak, student-guided answer reveal | Input guardrails with regex & heuristic jailbreak scanning; JSON schema enforcement rejecting unformatted text. |
| **Data Integrity** | Unauthorized access to student progress | Row-level tenant isolation; non-admin users cannot query foreign user telemetry or submission records. |

---

## 5. Technology Tradeoffs & Architectural Decisions

1. **FastAPI over Django/Flask:**
   - *Rationale:* Native `asyncio` support essential for hundreds of concurrent WebSocket tutoring connections without thread pool starvation; automatic OpenAPI documentation.
2. **Unified AI Gateway over Direct Vendor SDKs:**
   - *Rationale:* Prevents vendor lock-in; allows seamless switching between NVIDIA NIM, OpenAI, and offline mock providers for automated regression testing.
3. **Dual Embedding Architecture (Semantic + Lexical Fallback):**
   - *Rationale:* Ensures the platform functions fully in offline university labs or during API quota depletion without crashing the RAG retrieval pipeline.
4. **Tree-sitter 0.23.1 over Python `ast` alone:**
   - *Rationale:* Standard library `ast` crashes on incomplete or malformed code that students write while typing; Tree-sitter provides error-tolerant concrete syntax trees for continuous background analysis.
