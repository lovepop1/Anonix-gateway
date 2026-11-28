# Anonix Gateway — Complete Setup & Operations Guide

Welcome to **Anonix Gateway**. This guide assumes **zero prior knowledge** of Anonix or Anonix Gateway and walks you through every architecture concept, deployment topology, authentication mode, and troubleshooting step from scratch.

---

## Table of Contents

1. [How Anonix Gateway Works (5-Minute Mental Model)](#1-how-anonix-gateway-works-5-minute-mental-model)
2. [Choose Your Deployment Scenario](#2-choose-your-deployment-scenario)
3. [Prerequisites](#3-prerequisites)
4. [Scenario 1: Bundled Docker Compose (Fastest End-to-End Stack)](#4-scenario-1-bundled-docker-compose-fastest-end-to-end-stack)
5. [Scenario 2: Enterprise BYOD (Your Existing PostgreSQL & Redis)](#5-scenario-2-enterprise-byod-your-existing-postgresql--redis)
6. [Scenario 3: Single-Node PyPI CLI (No Docker)](#6-scenario-3-single-node-pypi-cli-no-docker)
7. [Scenario 4: Production HTTPS / TLS (3 Options)](#7-scenario-4-production-https--tls-3-options)
8. [Scenario 5: Multi-Tenant Mode](#8-scenario-5-multi-tenant-mode)
9. [Scenario 6: Developing From Source (Backend + React Console)](#9-scenario-6-developing-from-source-backend--react-console)
10. [First-Run Configuration Walkthrough (Zero to Masked Traffic)](#10-first-run-configuration-walkthrough-zero-to-masked-traffic)
11. [Complete Environment Variable Reference (`ANONIX_*`)](#11-complete-environment-variable-reference-anonix_)
12. [Health Probes, Upgrades & Troubleshooting](#12-health-probes-upgrades--troubleshooting)

---

## 1. How Anonix Gateway Works (5-Minute Mental Model)

Anonix Gateway sits between **consumers** (partner apps, internal analytics tools, ETL jobs, AI pipelines) and **your data/APIs**, masking sensitive fields **strictly in RAM** before responses leave your network:

```text
  Consumer App ──(JWT / API Key / Trusted-Proxy)──▶ ANONIX GATEWAY
                                                         │
                         ┌───────────────────────────────┴───────────────────────────────┐
                         ▼                                                               ▼
               [ Mode 1: /proxy/{prefix}/* ]                                   [ Mode 2: POST /v1/mask ]
               Fetches live JSON/XML/YAML/CSV                                  Masks caller-submitted
               from your internal backend API,                                 JSON/XML/YAML/CSV payload
               masks it in RAM, returns masked                                 in RAM, returns masked
               output to the consumer.                                         output to the consumer.
```

### Key Concepts
* **Control Plane vs. Data Plane:**
  * **Control Plane (`/setup`, `/`, `/api/admin/*`):** Web Admin Console where `platform_admin`, `policy_author`, and `auditor` users manage policies, auth providers, group mappings, API keys, upstreams, routes, and audit logs.
  * **Data Plane (`/v1/mask`, `/proxy/*`):** High-throughput runtime endpoints called by applications and services.
* **Policies (`MaskingPolicy`):** Declarative YAML rules powered by [`anonix`](https://pypi.org/project/anonix/) (see [Policy & `anonix` Reference](docs/policies.md)).
* **Group Mappings:** Bind an authenticated caller's group (from OIDC/JWT, API Key, or Trusted-Proxy) to `(Policy + optional Role + Priority)`.
* **Fail-Closed Guarantee:** Missing/invalid auth $\rightarrow$ `401`; unmapped group or unauthorized policy $\rightarrow$ `403`; masking error or unexpected unstructured upstream response $\rightarrow$ raw payload is **dropped** and `502` is returned. **Zero PII is ever written to disk or the gateway database.**

---

## 2. Choose Your Deployment Scenario

| Scenario | Database | Cache / Rate Limit | Best For | Jump To |
| :--- | :--- | :--- | :--- | :--- |
| **1. Bundled Docker Compose** | Bundled Postgres 16 | Built-in in-memory *(or `+ docker-compose.redis.yml`)* | Single-host Docker, evaluation, demos | [Scenario 1](#4-scenario-1-bundled-docker-compose-fastest-production-like-stack) |
| **2. Enterprise BYOD** | Your RDS / Cloud SQL / Postgres | Built-in in-memory, your Redis, or `+ docker-compose.redis.yml` | Production, Kubernetes, HA replicas | [Scenario 2](#5-scenario-2-enterprise-byod-your-existing-postgresql--redis) |
| **3. PyPI CLI (No Docker)** | Auto SQLite `./data/anonix.db` *(or Postgres)* | Built-in in-memory *(or Redis)* | Single VM, air-gapped hosts, quick local use | [Scenario 3](#6-scenario-3-single-node-pypi-cli-no-docker) |
| **4. Production TLS** | Any of the above | Any of the above | Public/internal HTTPS endpoints | [Scenario 4](#7-scenario-4-production-https--tls-3-options) |
| **5. Multi-Tenant** | Postgres *(recommended)* | Redis *(recommended)* | SaaS / isolated business units (`X-Anonix-Tenant`) | [Scenario 5](#8-scenario-5-multi-tenant-mode) |

---

## 3. Prerequisites

* **For Docker deployments (Scenarios 1 & 2):** Docker Engine 24+ and Docker Compose v2 (`docker compose version`).
* **For CLI / Source deployments (Scenarios 3 & 6):** Python **3.11+** (`python --version`), `pip`, and (for frontend source builds) Node.js **20+**.
* **For BYOD deployments (Scenario 2):** An empty PostgreSQL 14+ database and a user with DDL (`CREATE TABLE`, `ALTER TABLE`) privileges.

---

## 4. Scenario 1: Bundled Docker Compose (Fastest Production-Like Stack)

Running `docker compose up -d` starts the **2 core services** with built-in in-memory rate limiting:
* `postgres` (PostgreSQL 16)
* `gateway` (Anonix Gateway API + React Admin Console)

It does **not** start Redis or the mock demo upstream by default:
* **Need multi-replica shared rate limiting?** Add `-f docker-compose.redis.yml` to include bundled Redis 7.
* **Want a mock `/students/{id}` test API?** Add `--profile demo`.

### Linux / macOS
```bash
git clone https://github.com/lovepop1/Anonix-gateway.git
cd Anonix-gateway
cp .env.example .env

# Start Postgres + Gateway (built-in in-memory rate limiting)
docker compose up -d --build
docker compose ps
```

### Windows (PowerShell)
> **Important for Windows:** Hyper-V / WinNAT often reserves ports `8000` and `8080`. Override `ANONIX_PORT` if binding fails:
```powershell
git clone https://github.com/lovepop1/Anonix-gateway.git
cd Anonix-gateway
copy .env.example .env

$env:ANONIX_PORT="9000"

docker compose up -d --build
docker compose ps
```

*(Optional: If you don't have an internal API handy yet and want a mock `/students/{id}` backend to test `/proxy/*` against, add `--profile demo`: `docker compose --profile demo up -d --build`.)*

### Verify
* `http://localhost:8000/healthz` (or `:9000/healthz`) $\rightarrow$ `{"status":"ok","version":"0.1.3"}`
* `http://localhost:8000` (or `:9000`) $\rightarrow$ Opens the **First-Run Setup Wizard** (`/setup`).
* Stop & keep data: `docker compose down`
* Stop & wipe volumes (fresh reset): `docker compose down -v` *(add `--profile demo` if you started the optional demo; Docker stores Postgres data in named volumes, so always run `down -v` before starting fresh in a new folder of the same name)*

---

## 5. Scenario 2: Enterprise BYOD (Your Existing PostgreSQL & Redis)

Use `docker-compose.byod.yml` to run **only** the stateless Anonix Gateway container(s) against your managed database (AWS RDS, Azure Database for PostgreSQL, GCP Cloud SQL, or on-prem Postgres).

### Step 1: Prepare Database & Secrets
1. Create an empty database (e.g. `anonix`) and user (`anonix_user`) on your PostgreSQL server.
2. Generate cryptographic secrets (either via `anonix-gateway keygen` or Python):
   ```bash
   pip install anonix-gateway
   anonix-gateway keygen
   ```
   Copy the output `ANONIX_MASTER_KEY` and `ANONIX_ADMIN_JWT_SECRET`.

### Step 2: Configure `.env`
```env
ANONIX_ENV=production
ANONIX_PORT=8000
ANONIX_DATABASE_URL=postgresql+asyncpg://anonix_user:YOUR_DB_PASSWORD@db.company.internal:5432/anonix
# Optional: omit ANONIX_REDIS_URL if single-replica or using built-in in-memory rate limiting
ANONIX_REDIS_URL=redis://redis.company.internal:6379/0
ANONIX_MASTER_KEY=your-fernet-key-from-keygen
ANONIX_ADMIN_JWT_SECRET=your-jwt-secret-from-keygen
ANONIX_ALLOW_PRIVATE_UPSTREAMS=true
```
> **Note:** In `ANONIX_ENV=production`, startup **fails closed** if `ANONIX_MASTER_KEY` or `ANONIX_ADMIN_JWT_SECRET` is missing.

### Step 3: Start the Gateway
```bash
# BYOD Postgres + in-memory rate limiting (or external ANONIX_REDIS_URL in .env):
docker compose -f docker-compose.byod.yml up -d --build

# OR BYOD Postgres + bundled Docker Redis:
docker compose -f docker-compose.byod.yml -f docker-compose.redis.yml up -d --build
```
Schema tables are initialized automatically on boot. For controlled CI/CD rollouts across multiple replicas, run `alembic upgrade head` once before starting the new replica set.

---

## 6. Scenario 3: Single-Node PyPI CLI (No Docker)

Ideal for standalone Linux/Windows VMs, local evaluation, or air-gapped environments.

```bash
python -m venv .venv
# Linux/macOS: source .venv/bin/activate
# Windows:     .\.venv\Scripts\Activate.ps1

pip install anonix-gateway
anonix-gateway init
anonix-gateway serve --port 8000
```

* **`anonix-gateway init`**:
  * Creates `.env` with fresh `ANONIX_MASTER_KEY` and `ANONIX_ADMIN_JWT_SECRET` (unless `.env` already exists).
  * Creates SQLite database at `./data/anonix.db` (unless `ANONIX_DATABASE_URL` is set).
  * Prompts for Organization Name, `platform_admin` email, and password.
* **`anonix-gateway keygen`**: Prints fresh keys to stdout without touching files.
* **`anonix-gateway migrate`**: Ensures DB schema tables exist.
* **`anonix-gateway serve`**: Starts Uvicorn (`--host`, `--port`, `--ssl-certfile`, `--ssl-keyfile`).

> **Scope of the CLI:** The `anonix-gateway` CLI manages server lifecycle and initial setup (`keygen`, `init`, `migrate`, `serve`). Once running, policies, group mappings, API keys, auth providers, upstreams, proxy routes, and additional admin users are managed through the **Web Admin Console** or the **REST API (`/api/admin/*`)** using a Bearer JWT from `POST /api/admin/login` (see [API Reference](docs/api-reference.md)).

### Headless / Unattended CLI Setup (CI or Cloud-Init)
Skip interactive `init` by setting bootstrap environment variables before `serve`:
```bash
export ANONIX_ENV=production
eval "$(anonix-gateway keygen)"
export ANONIX_BOOTSTRAP_ADMIN_EMAIL=admin@company.com
export ANONIX_BOOTSTRAP_ADMIN_PASSWORD='StrongPassword123!'
export ANONIX_BOOTSTRAP_ORG_NAME='Acme Corp'
anonix-gateway serve --port 8000
```

---

## 7. Scenario 4: Production HTTPS / TLS (3 Options)

On your laptop (`http://localhost:8000` or `:9000`), plain HTTP is expected because there is no public domain name. To go live on **`https://mask.company.com`** in production:
1. **DNS (address lookup):** Point your domain (e.g. `mask.company.com`) to your server's IP in DNS. *(DNS only maps the name to an IP — it does not encrypt traffic.)*
2. **TLS Front Door (the `https://` padlock):** Pick **one** option below to encrypt traffic with a TLS certificate and forward requests to Anonix Gateway (`8000`):

| Pattern | Best For | Where TLS Terminates | Works With |
| :--- | :--- | :--- | :--- |
| **Option A: Caddy (`--profile tls`)** | Single-server Docker with a public domain | Caddy container (ports `80`/`443`) $\rightarrow$ HTTP to `gateway:8000` | `docker-compose.yml` |
| **Option B: Enterprise LB / Ingress** | AWS ALB, GCP LB, Kubernetes Ingress, NGINX, Kong | Corporate edge / LB $\rightarrow$ HTTP to `gateway:8000` | Docker, BYOD, or CLI |
| **Option C: Direct Native TLS** | Standalone VMs / air-gapped hosts without a proxy | `anonix-gateway serve` (Uvicorn TLS directly) | PyPI CLI (`serve`) |

### Option A: Automatic Let's Encrypt HTTPS via Caddy (Single-Host Docker)
`docker-compose.yml` includes an optional `caddy` service (`caddy:2-alpine`) using `Caddyfile`:
```caddy
{$ANONIX_DOMAIN:localhost} {
    reverse_proxy gateway:8000
}
```
1. Point your domain's DNS `A`/`AAAA` record (e.g. `mask.company.com`) to your Docker host's public IP and ensure inbound ports **`80`** and **`443`** are open (required for Let's Encrypt ACME verification).
2. Start the stack with `--profile tls`:
   ```bash
   ANONIX_DOMAIN=mask.company.com docker compose --profile tls up -d
   ```
   *(Caddy automatically provisions and renews Let's Encrypt TLS certificates and persists them in the `anonix_caddy_data` volume.)*
3. **Local / Internal Note:** If `ANONIX_DOMAIN` is left as `localhost` (or is unreachable from the internet), Caddy cannot obtain a Let's Encrypt cert and instead issues a certificate from Caddy's **internal self-signed CA** (browsers and `curl` will show an untrusted-cert warning unless you trust Caddy's local root CA).
4. **Hardening Tip:** In production with Caddy, keep port `8000` bound only to localhost or firewalled so external clients must enter via HTTPS (`443`). *(Note: `caddy` is defined in `docker-compose.yml`, not `docker-compose.byod.yml`.)*

### Option B: Corporate Load Balancer / Ingress (AWS ALB, NGINX, Kong, Traefik)
Recommended for cloud, Kubernetes, and enterprise deployments where your organization manages wildcard/ACM/Vault certificates at the edge:
1. Terminate HTTPS (`443`) at your load balancer or Ingress controller using your corporate certificate.
2. Forward plain HTTP traffic over the private network/VPC to Anonix Gateway on port `8000`, and configure health checks against `GET /healthz` or `GET /readyz`.
3. If your edge proxy also authenticates callers and injects identity headers (`X-Anonix-User`, `X-Anonix-Groups`, `X-Anonix-Proxy-Secret`), see [`examples/nginx-trusted-proxy.conf`](examples/nginx-trusted-proxy.conf) and configure a **Trusted-Proxy** provider in the **AUTH** tab.

### Option C: Direct Native TLS on Gateway (Standalone VM / Air-Gapped Host)
Use this when running `anonix-gateway serve` directly on a VM without Caddy, NGINX, or a cloud load balancer:
```bash
anonix-gateway serve \
  --port 8443 \
  --ssl-certfile /etc/certs/fullchain.pem \
  --ssl-keyfile /etc/certs/privkey.pem
```
Or set `ANONIX_SSL_CERTFILE` and `ANONIX_SSL_KEYFILE` in `.env` (both must be provided together; providing only one raises a CLI parameter error).

For internal testing with a self-signed certificate:
```bash
openssl req -x509 -newkey rsa:2048 -nodes -keyout key.pem -out cert.pem -days 365 -subj "/CN=localhost"
anonix-gateway serve --port 8443 --ssl-certfile cert.pem --ssl-keyfile key.pem
```

> **Docker Warning:** Do **not** set `ANONIX_SSL_CERTFILE`/`ANONIX_SSL_KEYFILE` inside `docker-compose.yml` or `docker-compose.byod.yml`. Their container healthcheck probes `http://localhost:8000/healthz` over plain HTTP, so switching Uvicorn to HTTPS inside the container will fail the healthcheck. Always use **Option A (Caddy)** or **Option B (External LB/Ingress)** for Docker deployments.

### Enterprise Multi-Server & Control/Data Plane Split (Optional)
* **Multiple Replicas (HA):** Run `/setup` **once** against your shared PostgreSQL DB, then start 2+ `anonix-gateway` containers/VMs with the **same `.env`** (`ANONIX_DATABASE_URL`, `ANONIX_REDIS_URL`, `ANONIX_MASTER_KEY`, `ANONIX_ADMIN_JWT_SECRET`) behind your Load Balancer.
* **Isolating Admin Console from Public Internet:** On public API servers, set `ANONIX_CONTROL_PLANE_ENABLED=false` in `.env` (disables `/`, `/setup`, `/api/admin/*` $\rightarrow$ `404`). On your private/VPN admin server, keep `ANONIX_CONTROL_PLANE_ENABLED=true` (and optionally `ANONIX_DATA_PLANE_ENABLED=false`) pointing at the same PostgreSQL DB.

---

## 8. Scenario 5: Multi-Tenant Mode

By default, `ANONIX_TENANCY_MODE=single_org` routes all traffic to the `default` tenant. To isolate multiple organizations on one cluster:
1. Set `ANONIX_TENANCY_MODE=multi_tenant` in `.env`.
2. Callers include `X-Anonix-Tenant: <tenant-slug>` on Data Plane requests (`/v1/mask`, `/proxy/*`).

---

## 9. Scenario 6: Developing From Source (Backend + React Console)

```bash
git clone https://github.com/lovepop1/Anonix-gateway.git
cd Anonix-gateway

# 1. Backend
python -m venv .venv
# Activate .venv, then:
pip install -e ".[dev]"
export ANONIX_CORS_ORIGINS=http://localhost:5173
export ANONIX_ALLOW_PRIVATE_UPSTREAMS=true
anonix-gateway serve --port 9000

# 2. Frontend (separate terminal, optional hot-reload)
cd console
npm install
npm run dev
```
To rebuild the bundled console static assets for production packaging:
```bash
cd console
npm run typecheck && npm run build
# Copy console/dist/* into src/anonix_gateway/static/
```
Run checks:
```bash
ruff check src tests
ruff format --check src tests
mypy src
pytest -v
```

---

## 10. First-Run Configuration Walkthrough (Zero to Masked Traffic)

Once the gateway is running, open `http://localhost:8000` (or your configured port/domain):

1. **Bootstrap Admin (`/setup`):** Enter your Organization Name, Admin Email, and Password (`min 8 chars`), then sign in.
2. **Create a Policy (`POLICIES` tab):**
   * Click **New Policy**, give it a name (e.g. `student-policy`), paste YAML (see [Policy Reference](docs/policies.md) or `examples/policies/`), and test it immediately in the **Live Playground**.
   * Save and ensure a version is **Active**.
3. **Configure Caller Authentication (`AUTH` and/or `KEYS` tabs):**
   * **API Keys (`KEYS` tab):** Create a key, assign groups (e.g. `research-team`), and copy the `axk_...` secret (shown once).
     * *Allowed Policies:* Leave **all unchecked** to allow any policy granted by the key's `GroupMapping`s, or check specific policies to lock this key down to only those policies.
   * **OIDC/JWT (`AUTH` tab):** Add your Okta / Google / Entra ID / Keycloak issuer URL, optional audience, and `groups` claim name.
   * **Trusted-Proxy (`AUTH` tab):** Add allowed proxy CIDRs and a shared secret (`X-Anonix-Proxy-Secret`).
4. **Create Group Mapping (`MAPPINGS` tab):**
   * Map `external_group` (`research-team`) $\rightarrow$ `policy` (`student-policy`) + optional `policy_role` (`researcher`) + `priority` (`10`; **higher number wins** if a caller belongs to multiple groups).
5. **Register Upstream & Proxy Route (`UPSTREAMS` & `ROUTES` tabs):**
   * *(Skip this step if you only need direct `POST /v1/mask` masking.)*
   * **Upstream:** Name `demo-api`, Base URL `http://demo-upstream:8080` (Docker) or `http://127.0.0.1:9080` (local), Outbound Auth `None` (or `bearer` / `api_key_header` / `basic` encrypted with `ANONIX_MASTER_KEY`).
   * **Proxy Route:** Prefix `/students`, Upstream `demo-api`, Policy `student-policy`.
     * **Strip prefix:** Leave **unchecked** if the upstream path includes the prefix (e.g. `demo-upstream` serves `/students/{id}`). Check **Strip prefix** if `/proxy/api/users` should hit upstream `/users`.
6. **Send Traffic & Verify Audit Log (`AUDIT` tab):**
   * `POST /v1/mask` with `X-API-Key: axk_...` — omit `"policy"` to auto-select the caller's highest-priority `GroupMapping`, or include `"policy"` / `X-Anonix-Policy` to target a specific mapped policy (`403` if unmapped).
   * `GET /proxy/students/101` with `X-API-Key: axk_...` $\rightarrow$ `200 OK` with role-masked JSON.
   * Unauthenticated requests $\rightarrow$ `401 Unauthorized`.
   * Check `AUDIT` tab $\rightarrow$ records caller, auth method, policy, role, status, latency with **zero PII**.

---

## 11. Complete Environment Variable Reference (`ANONIX_*`)

| Variable | Default | Where You Get It / Description |
| :--- | :--- | :--- |
| `ANONIX_ENV` | `development` | Set to `production` on real servers (enforces `ANONIX_MASTER_KEY` & `ANONIX_ADMIN_JWT_SECRET`). `development` auto-generates keys locally in `./data/.anonix_secrets.json`. |
| `ANONIX_HOST` | `0.0.0.0` | ASGI bind host. |
| `ANONIX_PORT` | `8000` | ASGI bind port. |
| `ANONIX_LOG_LEVEL` | `INFO` | `DEBUG`, `INFO`, `WARNING`, `ERROR`. |
| `ANONIX_TENANCY_MODE` | `single_org` | `single_org` or `multi_tenant` (`X-Anonix-Tenant`). |
| `ANONIX_DATABASE_URL` | *(SQLite in `data_dir`)* | **Bundled Docker:** Pre-set. **CLI:** Leave blank for SQLite. **BYOD:** `postgresql+asyncpg://user:pass@host:5432/db` from your DBA / RDS / Cloud SQL. |
| `ANONIX_REDIS_URL` | *(empty)* | From your Redis server (`redis://host:6379/0`) only when running 2+ gateway servers for shared rate limits. Omit for built-in in-memory rate limiting. |
| `ANONIX_MASTER_KEY` | *(auto in dev)* | **Run `anonix-gateway keygen` once.** Encrypts upstream/proxy secrets in DB and salts pseudonymization. |
| `ANONIX_ADMIN_JWT_SECRET` | *(auto in dev)* | **Run `anonix-gateway keygen` once.** Signs/verifies Admin Console login tokens. |
| `ANONIX_DATA_DIR` | `./data` | Local folder for SQLite DB and dev `.anonix_secrets.json`. |
| `ANONIX_ALLOW_PRIVATE_UPSTREAMS` | `false` (`true` in Compose) | Set `true` if `/proxy/*` calls internal company APIs on private IPs (`10.x`, `192.168.x`, `127.0.0.1`); cloud metadata IPs stay blocked. |
| `ANONIX_BOOTSTRAP_ADMIN_EMAIL` | *(empty)* | Optional email for unattended CLI/Docker setup (skips `/setup` UI). |
| `ANONIX_BOOTSTRAP_ADMIN_PASSWORD` | *(empty)* | Optional password (`min 8 chars`) for unattended setup. |
| `ANONIX_BOOTSTRAP_ORG_NAME` | `Default Organization` | Initial organization name for unattended setup. |
| `ANONIX_ADMIN_TOKEN_TTL_MINUTES` | `480` | Admin session JWT lifetime in minutes. |
| `ANONIX_RATE_LIMIT_PER_MINUTE` | `120` | Data-plane per-caller request limit per minute. |
| `ANONIX_MAX_PAYLOAD_BYTES` | `10485760` | Max request/response payload size (10 MiB). |
| `ANONIX_CORS_ORIGINS` | *(empty)* | Comma-separated allowed CORS origins (for separate frontend dev). |
| `ANONIX_SSL_CERTFILE` / `ANONIX_SSL_KEYFILE` | *(empty)* | PEM cert/key paths from your IT team/`certbot` for direct native TLS (CLI only). |
| `ANONIX_DOMAIN` | `localhost` | Your DNS domain (e.g. `mask.company.com`) for Caddy `--profile tls`. |
| `ANONIX_CONTROL_PLANE_ENABLED` | `true` | Set `false` on public Data Plane servers to disable `/`, `/setup`, and `/api/admin/*`. |
| `ANONIX_DATA_PLANE_ENABLED` | `true` | Set `false` on private Admin Console servers to disable `/v1/mask` and `/proxy/*`. |

---

## 12. Health Probes, Upgrades & Troubleshooting

### Health & Readiness Probes
* `GET /healthz` $\rightarrow$ Liveness probe (`200 OK` if ASGI process is up).
* `GET /readyz` $\rightarrow$ Readiness probe (`200 OK` if database connection succeeds).

### Common Issues & Fixes

| Symptom | Cause | Fix |
| :--- | :--- | :--- |
| Windows port bind error on `8000` / `8080` | Hyper-V / WinNAT port reservation | Set `$env:ANONIX_PORT="9000"` and `$env:ANONIX_DEMO_PORT="9080"` before `docker compose up`. |
| Gateway exits immediately in `production` | Missing `ANONIX_MASTER_KEY` or `ANONIX_ADMIN_JWT_SECRET` | Run `anonix-gateway keygen` and add both to `.env` or secret manager. |
| `401 Unauthorized` on `/v1/mask` or `/proxy/*` | Missing/invalid `X-API-Key`, expired OIDC JWT, or wrong `X-Anonix-Proxy-Secret` | Check caller credentials and `AUTH` / `KEYS` tab configuration. |
| `403 Forbidden` on `/v1/mask` or `/proxy/*` | Caller's groups have no `GroupMapping` for the target policy, or `blocked_subpaths` matched | Add a `GroupMapping` in `MAPPINGS` linking the caller's group to the route/request policy. |
| `404 Not Found` from upstream on `/proxy/*` | `Strip prefix` setting mismatch | Toggle **Strip prefix** on the `ProxyRoute` depending on whether the upstream expects the prefix. |
| `502 Bad Gateway` on `/proxy/*` | SSRF guard blocked private upstream IP, upstream unreachable, or masking failed (`on_error: raise`) | Set `ANONIX_ALLOW_PRIVATE_UPSTREAMS=true` for VPC/local upstreams; verify upstream health and policy selectors. |
