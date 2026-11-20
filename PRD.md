# Product Requirements Document (PRD)
## DSA AI Coach — AI-Native Career & Algorithmic Learning Platform

**Candidate / Author:** Mageshwaran T (Squad 83, SRM University AP)  
**Project Name:** DSA AI Coach  
**Status:** In Active Production & Verified Baseline  
**Target Audience:** Computer Science Students, SDE Placement Aspirants, Enterprise Technical Bootcamps  

---

## 1. Executive Summary & Problem Statement

### 1.1 The Challenge
Modern algorithmic preparation platforms (LeetCode, HackerRank, GeeksforGeeks) present three critical pedagogical failures:
1. **Binary Feedback Loop:** Platforms give binary pass/fail test results without contextual guidance, driving students to peek at complete solutions (editorial/discussion forums) when blocked.
2. **Answer-Spoiling AI:** Standard conversational LLMs (e.g., ChatGPT, Claude) immediately output copy-paste solutions when asked for assistance, depriving candidates of the cognitive struggle required for deep interview mastery.
3. **Contextual Isolation:** Coding platforms are disconnected from candidate career goals, university curriculum pacing, and real-time behavioral metrics (debugging time, hint dependency, and syntax complexity).

### 1.2 The Solution
**DSA AI Coach** is an AI-native educational platform featuring:
- **A Socratic Tutoring Engine:** Guarantees no answer-spoiling through structured schema contracts (`Observation`, `Key Question`, `Targeted Hint`) backed by local vector knowledge retrieval.
- **Multimodal Learning Workspace:** A high-performance 3-pane Monaco environment combining live compilation, test case verification, and real-time streaming guidance.
- **LeetCode Companion Browser Extension:** A bi-directional bridge allowing candidates to solve problems on official LeetCode workspaces while synchronizing hints, verification tokens, and learning progress back to their university dashboard.
- **Enterprise FinOps & Telemetry:** Per-student token budgeting, quota enforcement, and zero-trust sandboxing to prevent prompt injection and compute exhaustion.

---

## 2. User Personas

| Persona | Role | Key Pain Points | Core Goals |
| :--- | :--- | :--- | :--- |
| **P1: Placement Candidate** | Final/Pre-final year SDE aspirant | Peeks at LeetCode answers when stuck; struggles with Big-O optimization in live interviews. | Build Socratic problem-solving intuition; track mastery across FAANG-curated tracks. |
| **P2: Beginner Programmer** | 1st/2nd year undergraduate | Intimidated by cryptic compiler errors and edge-case boundary conditions. | Receive progressive hints without being overwhelmed; learn syntax patterns safely. |
| **P3: Faculty / Placement Lead** | Academic instructor | Cannot verify if submitted code was genuinely developed or AI-generated. | Audit candidate telemetry, trace hint utilization, and inspect submission logs. |

---

## 3. Product Scope & Functional Requirements

### 3.1 Socratic Tutoring & AI Gateway (FR-AI)
- **FR-AI-01: Structured Socratic Contracts:** The AI Coach must never return raw full-code implementations. Output must conform to the strict JSON schema:
  - `observation`: Specific structural observation of the student's code (e.g., loop nesting, memory allocation).
  - `key_question`: A conceptual guiding question prompting algorithmic reflection.
  - `hint`: A minimal, progressive pedagogical nudge.
  - `sources`: Citations of retrieved DSA concept documents.
- **FR-AI-02: Multi-Model Gateway & Resilience:** Unified router supporting OpenAI (`gpt-4o-mini`), NVIDIA NIM (`nvidia/nemotron-3-super-120b-a12b`, `meta/llama-3.3-70b-instruct`), and deterministic mock fallbacks.
- **FR-AI-03: Offline Deterministic Fallback:** In air-gapped or keyless environments, fallback to deterministic 128-dimensional subword hashing vector retrieval and offline guidance.
- **FR-AI-04: Guardrails & Prompt Injection Defense:** Pre-inference heuristic scanner rejecting prompt injection, jailbreaks, system-prompt extraction, and arbitrary code execution attempts.

### 3.2 Problem Workspace & Code Execution (FR-EX)
- **FR-EX-01: 3-Pane Responsive Layout:**
  - *Left Pane:* Problem statement, difficulty badge, company tags, and progressive hints.
  - *Center Pane:* Monaco code editor with language selection, starter code, and syntax highlighting.
  - *Right Pane:* Tabbed container for Test Cases, Socratic Hints, and Real-Time AI Coach.
- **FR-EX-02: Python AST Security Sandboxing:** Python runner parses submitted source code via Python AST and Tree-sitter 0.23.1 to block dangerous imports (`os`, `sys`, `subprocess`, `eval`, `exec`) before execution.
- **FR-EX-03: Unsupported Language Fail-Closed:** Non-Python execution stubs (Java, C++, JavaScript, Go) fail closed with `SYSTEM_ERROR` and award 0 XP/mastery until secure sandboxed container execution is enabled.

### 3.3 Learning Roadmap & Curriculum (FR-CUR)
- **FR-CUR-01: Goal-Adapted Onboarding:** First-time onboarding prompts students for their career goal (Full Stack, Backend, AI/ML, Data Science) and programming language to construct an adaptive roadmap.
- **FR-CUR-02: 4-Stage Learning Loop:** 01 Watch (concept videos) → 02 Read (curated notes) → 03 Practice (hands-on exercises) → 04 Master (timed challenges).
- **FR-CUR-03: Mastery & XP Calculation:** XP awarded strictly on successful internal execution or authorized companion completion with anti-cheat verifications.

### 3.4 LeetCode Companion Extension (FR-EXT)
- **FR-EXT-01: Bi-directional Code Bridge:** Manifest V3 extension linking local workspace code to LeetCode editor.
- **FR-EXT-02: Verified Submission Ingestion:** Synchronizes external completion tokens back to the DSA AI Coach API (`/submissions/external`).

### 3.5 FinOps, Telemetry & Security (FR-OPS)
- **FR-OPS-01: Token Attribution:** Track input, output, and total tokens per student request with millisecond latency logging.
- **FR-OPS-02: Failed Output Accounting:** Tokens consumed during failed LLM JSON validation attempts must still be charged to user quotas.
- **FR-OPS-03: Cross-User Isolation:** Non-admin students can only access their personal telemetry records.

---

## 4. Non-Functional Requirements (NFR)

| Category | Requirement | Target Metric |
| :--- | :--- | :--- |
| **Performance** | API Response Latency (Non-LLM) | P95 < 150 ms |
| **Performance** | WebSocket Streaming Time-to-First-Token | P90 < 800 ms (Mock/Local), P90 < 1.8s (Live API) |
| **Reliability** | Test Suite Pass Rate | 100% (168 passing backend unit/integration tests) |
| **Security** | Static Code Analysis | Zero execution of forbidden standard libraries |
| **Security** | Authentication | JWT Bearer tokens with bcrypt password hashing (12 rounds) |
| **Portability** | Cross-Platform Execution | Python 3.12+ (Windows x64 / Linux x86_64) |
| **Browser Compatibility**| Frontend UI | Chrome/Edge/Firefox responsive down to 360px mobile |

---

## 5. User Journey & Sequence Workflow

```mermaid
journey
    title Student Learning Journey on DSA AI Coach
    section Onboarding
      Sign up with valid credentials: 5: Student
      Select Career Goal & Language: 4: Student
      Adaptive Roadmap Generated: 5: Platform
    section Practice
      Open Two Sum Problem: 5: Student
      Inspect Instructions & Starter Code: 4: Student
      Write Partial Brute-Force Code: 3: Student
    section Socratic Coaching
      Click Ask AI Coach: 5: Student
      Receive Observation & Key Question: 5: AI Coach
      Reflect on Space-Time Tradeoff: 4: Student
      Implement Hash Map Solution: 5: Student
    section Completion
      Run Test Cases: 5: Platform
      Pass Execution & Award XP: 5: Platform
      Concept Mastery Updated: 5: Platform
```

---

## 6. Success Metrics & KPIs
1. **Socratic Integrity:** 0% code leaks in structured tutoring mode across benchmark test suites.
2. **Student Autonomy:** > 65% of students solve blocked exercises using only Level 1-2 Socratic hints.
3. **Execution Safety:** 100% interception of forbidden system calls and shell escapes.
4. **Test Coverage:** Comprehensive regression suite spanning 168 automated tests.
