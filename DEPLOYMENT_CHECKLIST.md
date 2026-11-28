# Deployment & Verification Checklist — DSA AI Coach

## 1. Environment & Secrets
- `.env.example` documents all variables (`DSA_DATABASE_URL`, `DSA_REDIS_URL`, `DSA_MONGODB_URL`, `DSA_GITHUB_CLIENT_ID`, `DSA_BILLING_MODE`, `DSA_STRIPE_*`).
- Never commit `.env` or real `k8s/secret.yaml` credentials.

## 2. Reproducible Quality Gates (`.github/workflows/ci.yml`)
- Backend Lint: `python -m ruff check src`
- Backend Suite: `python -m pytest tests/ -q`
- Deterministic LLM Eval Gate (mock): `python -m src.infrastructure.ai.evals.runner --mode mock --judge deterministic`
- Frontend Lint: `npm --prefix frontend run lint`
- Frontend Build: `npm --prefix frontend run build`
- Container Builds: `docker build .` and `docker build -f frontend/Dockerfile frontend`

## 3. Probes & Isolation
- Liveness: `GET /health/live`
- Readiness: `GET /health/ready` (verifies database & Redis)
- Network Isolation: `k8s/networkpolicy.yaml` restricts backend egress to DB, Redis, MongoDB, DNS, and HTTPS (443).
- Note: Configuration and Kubernetes manifests are validated locally; live cluster deployment requires cluster credentials and external secrets provisioning.
