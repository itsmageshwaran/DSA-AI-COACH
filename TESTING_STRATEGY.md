# Testing Strategy

## 1. Unit Testing
- **Backend (Pytest):** Test core domain logic independently of the database. Focus heavily on:
  - `python_runner.py` AST validation and execution parsing.
  - Learning progress calculators (Mastery engine logic).
  - AI Guardrail filters.
- **Frontend (Vitest):** Unit test complex hooks (`useCompanionBridge`, `useTutorWebSocket`) and utility functions.

## 2. Integration Testing
- **API Tests:** Use FastAPI `TestClient` to test route handlers, database reads/writes, and auth middleware.
- **AI Mocking:** Do not hit live LLM endpoints during standard CI. Use a `mock_provider.py` to return deterministic AI responses for integration testing of the Tutor service.

## 3. End-to-End (E2E) Testing
- **Framework:** Playwright (recommended) for full browser testing.
- **Critical Paths to Cover:**
  - Registration and Onboarding flow.
  - The Learning Loop (navigating to a topic, reading, and launching a workspace).
  - Problem execution (writing code, hitting run, and viewing tests pass/fail).
  - Extension handshake (mocking the `window.postMessage` bridge).

## 4. Regression Coverage
- **Bug Fix Protocol:** Every discovered bug (e.g., the 'Collections' identifier bug) must have a corresponding unit or integration test added to explicitly trigger the failure mode, ensuring it never regresses.
