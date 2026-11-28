# Docker, Kubernetes & Local Services Setup — DSA AI Coach

## 1. Local Docker Compose Stack

[docker-compose.yml](docker-compose.yml) defines the full multi-service local stack:
- `postgres` (`postgres:16-alpine`) — primary relational store (port `5433` -> `5432`)
- `redis` (`redis:7-alpine`) — rate limiting, OAuth state/PKCE cache, RAG cache, `arq` queue (port `6380` -> `6379`)
- `mongo` (`mongo:7`) — learning-session documents, telemetry events, and aggregation analytics (port `27017`)
- `web` — FastAPI backend + SSR `/catalog` route (port `8000`)
- `worker` — `arq` background worker + periodic revision cron (`WorkerSettings`)
- `frontend` — multi-stage Vite build served by Nginx with `/api`, `/ws`, and `/catalog` reverse proxying (port `5173` -> `80`)

### Quick Start
```bash
cp .env.example .env
# Edit .env with your own secrets / optional API keys
docker compose up --build -d
```

## 2. Optional Third-Party Credentials (Leave Empty Unless Configured)
- **LLM Live Mode**: `DSA_NIM_API_KEY` or `DSA_OPENAI_API_KEY`
- **GitHub OAuth (PKCE + State)**: `DSA_GITHUB_CLIENT_ID`, `DSA_GITHUB_CLIENT_SECRET`, `DSA_GITHUB_REDIRECT_URI` (default `http://localhost:5173/auth/callback`)
- **Stripe Sandbox Billing**: `DSA_BILLING_MODE=stripe_sandbox`, `DSA_STRIPE_SECRET_KEY=sk_test_...`, `DSA_STRIPE_WEBHOOK_SECRET=whsec_...`

## 3. Kubernetes Manifests (`k8s/`)
Deployment-ready manifests are provided under `k8s/` (for validation/deployment when targeting a cluster; not deployed to a live cluster from this repo):
- `k8s/namespace.yaml`, `k8s/configmap.yaml`, `k8s/secret.example.yaml`
- `k8s/postgres.yaml`, `k8s/redis.yaml`, `k8s/mongodb.yaml`
- `k8s/backend-deployment.yaml` (non-root container, `/health/live`, `/health/ready`)
- `k8s/worker-deployment.yaml` (`arq` worker + cron)
- `k8s/frontend-deployment.yaml`, `k8s/ingress.yaml`, `k8s/networkpolicy.yaml` (egress isolation)

Apply to an existing cluster (after creating real secrets from `k8s/secret.example.yaml`):
```bash
kubectl apply -f k8s/namespace.yaml
kubectl apply -f k8s/configmap.yaml
# Create real secret separately, then:
kubectl apply -f k8s/
```
