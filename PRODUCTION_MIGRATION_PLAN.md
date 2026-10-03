# Production Migration Plan

## 1. Database Evaluation: SQLite vs. Firestore vs. PostgreSQL
**Current State:** Local SQLite database (`dsa_coach.db`) with SQLAlchemy ORM.

**Evaluation:**
- *Firestore:* Excellent for rapid, schemaless development and real-time syncing. However, a DSA platform requires complex relational queries (e.g., "Find all problems in the 'Arrays' topic that the user has attempted more than 3 times but hasn't mastered, excluding ones solved in the last week"). This makes NoSQL highly inefficient and hard to maintain for learning analytics.
- *PostgreSQL:* The clear winner. It supports complex relational mapping (SQLAlchemy natively ports over), robust transactional integrity for billing/progress, and advanced JSONB querying for test cases and AI contexts.

**Decision:** Migrate to **Managed PostgreSQL** (e.g., Google Cloud SQL, Supabase, Neon) while leveraging **Firebase Authentication** for identity management.

## 2. Execution Environment Isolation
**Current State:** Python code is executed in local subprocesses directly on the FastAPI server (`python_runner.py`).
**Production Risk:** High risk of Remote Code Execution (RCE) and Resource Exhaustion (Fork bombs).

**Migration Strategy:**
- Move execution out of the main API server.
- Implement isolated sandboxing using Docker/gVisor or serverless functions like Google Cloud Run / AWS Lambda.
- The API will dispatch execution payloads to the sandboxed runner and await the results with strict timeout and memory limits.

## 3. Deployment Architecture
- **Frontend:** Deploy Vite React build to Vercel, Firebase Hosting, or Cloudflare Pages.
- **Backend (API):** Deploy FastAPI to Google Cloud Run or AWS ECS (Fargate) for scalable, stateless request handling.
- **AI Gateway:** Keep backend as the secure middleman to NVIDIA NIM / OpenAI to protect API keys and apply prompt guardrails.

## 4. Migration Phases
1. **Auth Swap:** Replace local JWT logic with Firebase Auth verification middleware.
2. **Database Migration:** Point SQLAlchemy to a staging PostgreSQL instance; run Alembic (or baseline scripts) to build schema.
3. **Execution Sandbox:** Containerize `python_runner.py` into a microservice.
4. **CI/CD:** Establish GitHub Actions for automated testing and deployment.
