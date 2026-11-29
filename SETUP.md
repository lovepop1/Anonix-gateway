# Anonix Gateway — Complete Setup & Operations Manual

Welcome to **Anonix Gateway**. This manual assumes **no prior knowledge** of Anonix, Docker, reverse proxies, or TLS. Every concept, prerequisite, environment variable, deployment topology, and operational workflow is documented step by step.

---

## Table of Contents

1. [Core Concepts (Plain-English Overview)](#1-core-concepts-plain-english-overview)
2. [Choose Your Deployment Topology](#2-choose-your-deployment-topology)
3. [Prerequisites & Firewall Ports](#3-prerequisites--firewall-ports)
4. [Topology 1: Local Laptop Evaluation (Docker Compose)](#4-topology-1-local-laptop-evaluation-docker-compose)
5. [Topology 2: Single Cloud Server + Automatic HTTPS (Caddy)](#5-topology-2-single-cloud-server--automatic-https-caddy)
6. [Topology 3: Enterprise BYOD, High Availability (HA) & Plane Isolation](#6-topology-3-enterprise-byod-high-availability-ha--plane-isolation)
7. [Topology 4: Single-Node PyPI CLI (No Docker) & Direct TLS](#7-topology-4-single-node-pypi-cli-no-docker--direct-tls)
8. [Multi-Tenant Mode & Developing From Source](#8-multi-tenant-mode--developing-from-source)
9. [First-Run Configuration & Day-to-Day Usage Walkthrough](#9-first-run-configuration--day-to-day-usage-walkthrough)
10. [Complete Environment Variable Reference (`ANONIX_*`)](#10-complete-environment-variable-reference-anonix_)
11. [Health Probes, Upgrades, Backups & Troubleshooting](#11-health-probes-upgrades-backups--troubleshooting)

---

## 1. Core Concepts (Plain-English Overview)

### What Anonix Gateway Does
Anonix Gateway sits in front of your applications and internal APIs and masks sensitive fields **strictly in RAM** before any response leaves your network:

```text
  Consumer App ──(OIDC JWT / API Key / Trusted-Proxy)──▶ ANONIX GATEWAY
                                                               │
                               ┌───────────────────────────────┴───────────────────────────────┐
                               ▼                                                               ▼
                     [ Mode 1: /proxy/{prefix}/* ]                                   [ Mode 2: POST /v1/mask ]
                     Fetches live JSON/XML/YAML/CSV                                  Masks caller-submitted
                     from your internal backend API,                                 JSON/XML/YAML/CSV payload
                     masks it in RAM, returns masked                                 in RAM, returns masked
                     output to the consumer.                                         output to the consumer.
```

### The Moving Parts Explained Simply

| Term | What It Actually Is & Why It Exists |
| :--- | :--- |
| **Control Plane** | The Admin Web Console (`/`, `/setup`, `/api/admin/*`) where `platform_admin`, `policy_author`, and `auditor` users log in to manage policies, auth providers, group mappings, API keys, upstreams, routes, and audit logs. |
| **Data Plane** | The runtime masking endpoints (`/v1/mask` and `/proxy/*`) called by partner apps, ETL pipelines, and internal services. |
| **PostgreSQL (or SQLite)** | **Required.** Stores gateway configuration (policies, versions, group mappings, API key hashes, encrypted upstream credentials, admin users, and zero-PII audit metadata). Zero raw or masked payload PII is ever written to the database. |
| **Redis** | **Optional.** Used *only* as a shared rate-limit counter (`ANONIX_RATE_LIMIT_PER_MINUTE`) when running **2 or more** gateway instances behind a load balancer. Single-instance deployments use the built-in in-memory rate limiter with zero external cache needed. |
| **DNS vs. TLS (`https://`)** | **DNS** (e.g. `mask.company.com -> 203.0.113.50`) only maps a hostname to an IP address; it does not encrypt traffic. **TLS (`https://`)** uses a certificate to encrypt traffic in transit and prove the server's identity. Locally on your laptop (`http://localhost`), plain HTTP is normal; in production, a TLS front door (Caddy, Cloud Load Balancer, NGINX, or `--ssl-certfile`) provides `https://`. |
| **`development` vs. `production`** | In `ANONIX_ENV=development`, the gateway auto-generates and persists `ANONIX_MASTER_KEY` and `ANONIX_ADMIN_JWT_SECRET` in `./data/.anonix_secrets.json` for convenience. In `ANONIX_ENV=production`, startup **fails closed** unless you explicitly provide both keys (generated once via `anonix-gateway keygen`) so multiple replicas share identical secrets. |
| **High Availability (HA)** | Running **2 or more** identical `anonix-gateway` instances behind a load balancer, all connected to **1 shared PostgreSQL database** (and **1 shared Redis** for global rate limits). If one instance crashes or restarts during a deploy, traffic continues with zero downtime. |

---

## 2. Choose Your Deployment Topology

| Topology | Database | Rate Limiter | HTTPS / TLS | Best For | Jump To |
| :--- | :--- | :--- | :--- | :--- | :--- |
| **1. Local Laptop Evaluation** | Bundled Postgres 16 | Built-in in-memory | Plain HTTP (`localhost`) | Testing, demos, policy authoring | [Topology 1](#4-topology-1-local-laptop-evaluation-docker-compose) |
| **2. Single Server + Caddy** | Bundled Postgres 16 | Built-in in-memory | Automatic Let's Encrypt (`--profile tls`) | Single cloud VM with a public domain | [Topology 2](#5-topology-2-single-cloud-server--automatic-https-caddy) |
| **3. Enterprise BYOD / HA / Split** | Your RDS / Cloud SQL / Postgres | Your Redis, `+ docker-compose.redis.yml`, or in-memory | Cloud Load Balancer / NGINX / Ingress | Production, HA clusters, VPN-isolated Admin | [Topology 3](#6-topology-3-enterprise-byod-high-availability-ha--plane-isolation) |
| **4. PyPI CLI (No Docker)** | Auto SQLite `./data/anonix.db` *(or Postgres)* | Built-in in-memory *(or Redis)* | Direct `--ssl-certfile` / `--ssl-keyfile` or LB | Air-gapped VMs, non-Docker hosts | [Topology 4](#7-topology-4-single-node-pypi-cli-no-docker--direct-tls) |

---

## 3. Prerequisites & Firewall Ports

* **Docker topologies (1, 2, 3):** Docker Engine 24+ and Docker Compose v2 (`docker compose version`).
* **CLI / Source topologies (4, 8):** Python **3.11+** (`python --version`), `pip`, and (for frontend source builds) Node.js **20+**.
* **BYOD PostgreSQL (3):** An empty PostgreSQL 14+ database and a database user with DDL privileges (`CREATE TABLE`, `ALTER TABLE`).

### Standard Production Firewall Rules

| Port | Direction | Who Should Reach It | Purpose |
| :--- | :--- | :--- | :--- |
| **`443`** | Inbound | Public internet (or internal consumers) | Standard `https://` traffic (Caddy or Load Balancer). |
| **`80`** | Inbound | Public internet *(only if using Caddy Let's Encrypt)* | Standard `http://` ACME domain verification & redirect to `443`. |
| **`8000`** | Internal only | **Load Balancer / Caddy only** (block from public internet) | Anonix Gateway ASGI listen port. |
| **`5432` / `6379`** | Internal only | **Gateway containers only** (block from public internet) | PostgreSQL and optional Redis. |

---

## 4. Topology 1: Local Laptop Evaluation (Docker Compose)

Running `docker compose up -d` starts **2 core containers** (`postgres` + `gateway`) with built-in in-memory rate limiting. It does **not** start Redis or the mock demo upstream unless explicitly requested.

### Linux / macOS
```bash
git clone https://github.com/lovepop1/Anonix-gateway.git
cd Anonix-gateway
cp .env.example .env

docker compose up -d --build
docker compose ps
```

### Windows (PowerShell)
> **Windows Port Note:** Hyper-V / WinNAT frequently reserves ports `8000` and `8080`. Override `ANONIX_PORT` (and `ANONIX_DEMO_PORT` if using `--profile demo`) before starting:
```powershell
git clone https://github.com/lovepop1/Anonix-gateway.git
cd Anonix-gateway
copy .env.example .env

$env:ANONIX_PORT="9000"
docker compose up -d --build
docker compose ps
```

### Optional Add-Ons
* **Include Mock Demo Backend (`/students/{id}` for testing `/proxy/*`):**
  ```bash
  docker compose --profile demo up -d --build
  ```
* **Include Bundled Redis (to test Redis rate limiting locally):**
  ```bash
  docker compose -f docker-compose.yml -f docker-compose.redis.yml up -d --build
  ```

### Verify & Reset
* Liveness / readiness: `http://localhost:8000/healthz` (or `:9000/healthz`) and `/readyz`.
* Admin Console & `/setup` wizard: `http://localhost:8000` (or `:9000`).
* **Stop and keep database:** `docker compose down`
* **Stop and wipe database completely:** `docker compose down -v` *(add `--profile demo` if you started the demo; Docker persists Postgres in named volumes even if you delete the project folder, so always run `down -v` before starting fresh)*.

---

## 5. Topology 2: Single Cloud Server + Automatic HTTPS (Caddy)

Use this when deploying on a single Linux VM (AWS EC2, DigitalOcean, Azure VM, etc.) with a public domain name and you want HTTPS certificates provisioned and renewed automatically for free.

### Step 1: Configure Firewall & DNS
1. In your cloud firewall, allow inbound TCP **`22`** (SSH), **`80`** (HTTP), and **`443`** (HTTPS). Keep **`8000`** closed to the public.
2. In your DNS provider (Cloudflare, Route53, GoDaddy, Namecheap), create an **`A` record**:
   * **Name:** `mask` (for `mask.company.com`)
   * **Value:** `<YOUR_SERVER_PUBLIC_IP>`

### Step 2: Clone & Generate Production Keys
```bash
git clone https://github.com/lovepop1/Anonix-gateway.git
cd Anonix-gateway
cp .env.example .env

# Generate ANONIX_MASTER_KEY and ANONIX_ADMIN_JWT_SECRET
docker compose run --rm gateway anonix-gateway keygen
```

### Step 3: Edit `.env`
```env
ANONIX_ENV=production
ANONIX_DOMAIN=mask.company.com
ANONIX_MASTER_KEY=<paste ANONIX_MASTER_KEY from keygen>
ANONIX_ADMIN_JWT_SECRET=<paste ANONIX_ADMIN_JWT_SECRET from keygen>
ANONIX_ALLOW_PRIVATE_UPSTREAMS=true
```

### Step 4: Start with `--profile tls`
```bash
docker compose --profile tls up -d --build
docker compose ps
```
**How routing works automatically:** `docker-compose.yml` starts `caddy` (`caddy:2-alpine`) on ports `80` and `443` alongside `gateway` on the same private Docker network. [`Caddyfile`](Caddyfile) (`{$ANONIX_DOMAIN:localhost} { reverse_proxy gateway:8000 }`) automatically obtains a Let's Encrypt TLS certificate for `mask.company.com` and forwards all HTTPS requests to `gateway:8000`.

> **Localhost / Private Network Note:** If `ANONIX_DOMAIN` is left as `localhost` or cannot be reached from the public internet on ports `80`/`443`, Let's Encrypt cannot verify the domain and Caddy falls back to an internal self-signed CA (browsers will warn unless you trust Caddy's root certificate).

Open **`https://mask.company.com`** in your browser to complete `/setup` once.

---

## 6. Topology 3: Enterprise BYOD, High Availability (HA) & Plane Isolation

Use [`docker-compose.byod.yml`](docker-compose.byod.yml) when running against your own managed PostgreSQL (AWS RDS, Azure Database for PostgreSQL, GCP Cloud SQL, or on-prem) and optionally your own Redis.

### Step 1: Prepare Shared Infrastructure & Keys
1. Provision an empty PostgreSQL database (e.g. `anonix`) and user with DDL privileges.
2. *(For HA with 2+ gateway instances)* Provision a Redis instance so rate limits (`ANONIX_RATE_LIMIT_PER_MINUTE`) are enforced globally across all replicas rather than per-process.
3. Generate **one** shared pair of secrets (every gateway instance sharing this database **must** use the exact same keys):
   ```bash
   pip install anonix-gateway
   anonix-gateway keygen
   ```

### Step 2: Choose Standard HA Cluster (6A) OR Split Control/Data Plane (6B)

#### Option 6A: Unified HA Cluster (`https://mask.company.com`)
Use the **same `.env`** on every gateway server (or Kubernetes/ECS task definition with `replicas: 2+`):
```env
ANONIX_ENV=production
ANONIX_PORT=8000
ANONIX_DATABASE_URL=postgresql+asyncpg://anonix_user:STRONG_PASS@db.company.internal:5432/anonix
# Optional: omit for in-memory rate limiting on a single replica
ANONIX_REDIS_URL=redis://redis.company.internal:6379/0
ANONIX_MASTER_KEY=<shared-fernet-key>
ANONIX_ADMIN_JWT_SECRET=<shared-jwt-secret>
ANONIX_ALLOW_PRIVATE_UPSTREAMS=true
```
Start each gateway host:
```bash
docker compose -f docker-compose.byod.yml up -d
# Or pair BYOD Postgres with bundled Docker Redis on a single Docker host:
docker compose -f docker-compose.byod.yml -f docker-compose.redis.yml up -d
```
Attach your corporate HTTPS Load Balancer / Ingress (`443`) forwarding to port `8000` with health probe `GET /healthz` (or `GET /readyz`).

> **Important:** Complete `/setup` **only once** (or set `ANONIX_BOOTSTRAP_ADMIN_*` on first boot). Because every replica shares the same PostgreSQL database, all replicas immediately see the organization, admins, policies, mappings, and keys.

#### Option 6B: Strict Control Plane / Data Plane Isolation (Recommended for Public APIs)
To ensure the Admin Console (`/`, `/setup`, `/api/admin/*`) is **never** reachable from the public internet, run two deployments of the same image against the **same PostgreSQL database**:

1. **Public Data Plane Replicas** (behind public `https://api.company.com`):
   ```env
   ANONIX_ENV=production
   ANONIX_DATABASE_URL=postgresql+asyncpg://anonix_user:STRONG_PASS@db.company.internal:5432/anonix
   ANONIX_REDIS_URL=redis://redis.company.internal:6379/0
   ANONIX_MASTER_KEY=<shared-fernet-key>
   ANONIX_ADMIN_JWT_SECRET=<shared-jwt-secret>
   ANONIX_CONTROL_PLANE_ENABLED=false
   ANONIX_DATA_PLANE_ENABLED=true
   ```
   Only `/v1/mask`, `/proxy/*`, `/healthz`, and `/readyz` are mounted; `/`, `/setup`, and `/api/admin/*` return `404`.

2. **Private / VPN Control Plane Instance** (behind internal `https://admin.company.internal`, reachable only over corporate VPN):
   ```env
   ANONIX_ENV=production
   ANONIX_DATABASE_URL=postgresql+asyncpg://anonix_user:STRONG_PASS@db.company.internal:5432/anonix
   ANONIX_MASTER_KEY=<shared-fernet-key>
   ANONIX_ADMIN_JWT_SECRET=<shared-jwt-secret>
   ANONIX_CONTROL_PLANE_ENABLED=true
   ANONIX_DATA_PLANE_ENABLED=false
   ```
   Admins sign in at `https://admin.company.internal` to manage policies (including Live Playground), API keys, and audit logs; the public Data Plane replicas immediately read those active policies and keys from PostgreSQL.

*(For a ready-to-run single-host reference Compose + Caddy configuration of this split topology, see [`examples/docker-compose.split.yml`](examples/docker-compose.split.yml) and [`examples/Caddyfile.split`](examples/Caddyfile.split).)*

*(For controlled multi-replica CI/CD schema upgrades, run `alembic upgrade head` once before rolling out new replica containers.)*

---

## 7. Topology 4: Single-Node PyPI CLI (No Docker) & Direct TLS

Requires **Python 3.11+**:

```bash
python -m venv .venv
# Linux/macOS: source .venv/bin/activate
# Windows:     .\.venv\Scripts\Activate.ps1

pip install anonix-gateway
anonix-gateway init
anonix-gateway serve --port 8000
```

### CLI Commands Reference
* **`anonix-gateway keygen`**: Prints fresh `ANONIX_MASTER_KEY` and `ANONIX_ADMIN_JWT_SECRET` without modifying files.
* **`anonix-gateway init`**: Creates `.env` with fresh secrets (if missing), initializes the DB schema (SQLite `./data/anonix.db` by default unless `ANONIX_DATABASE_URL` is set), and prompts for Organization Name + initial `platform_admin`.
* **`anonix-gateway migrate`**: Ensures DB schema tables exist.
* **`anonix-gateway serve`**: Starts Uvicorn (`--host`, `--port`, `--ssl-certfile`, `--ssl-keyfile`).

> **Scope of the CLI:** The CLI manages server lifecycle and initial setup. Policies, group mappings, API keys, auth providers, upstreams, proxy routes, and additional admin users are managed via the **Web Admin Console** or the **`/api/admin/*` REST API** (see [API Reference](docs/api-reference.md)).

### Headless / Unattended Setup (CI or Cloud-Init)
```bash
export ANONIX_ENV=production
eval "$(anonix-gateway keygen)"
export ANONIX_BOOTSTRAP_ADMIN_EMAIL=admin@company.com
export ANONIX_BOOTSTRAP_ADMIN_PASSWORD='StrongPassword123!'
export ANONIX_BOOTSTRAP_ORG_NAME='Acme Corp'
anonix-gateway serve --port 8000
```

### Direct Native HTTPS on a VM (Without Caddy or a Load Balancer)
Obtain PEM certificates from your IT team or `certbot` (`sudo certbot certonly --standalone -d mask.company.com`), set `ANONIX_ENV=production` in `.env`, and start directly on port `443`:
```bash
anonix-gateway serve \
  --port 443 \
  --ssl-certfile /etc/letsencrypt/live/mask.company.com/fullchain.pem \
  --ssl-keyfile /etc/letsencrypt/live/mask.company.com/privkey.pem
```
*(Or set `ANONIX_SSL_CERTFILE` and `ANONIX_SSL_KEYFILE` in `.env`; both must be provided together.)*

> **Docker Warning:** Do **not** set `ANONIX_SSL_CERTFILE` / `ANONIX_SSL_KEYFILE` inside `docker-compose.yml` or `docker-compose.byod.yml`. Their container healthcheck probes `http://localhost:8000/healthz` over plain HTTP, so enabling Uvicorn TLS inside the container will mark it unhealthy. Use **Caddy (`--profile tls`)** or an **external Load Balancer / Ingress** for Docker deployments.

---

## 8. Multi-Tenant Mode & Developing From Source

### Multi-Tenant Mode
By default, `ANONIX_TENANCY_MODE=single_org` routes all requests to the `default` tenant. To isolate multiple organizations on one deployment:
1. Set `ANONIX_TENANCY_MODE=multi_tenant` in `.env`.
2. Callers include `X-Anonix-Tenant: <tenant-slug>` on Data Plane requests (`/v1/mask`, `/proxy/*`).

### Developing From Source (Backend + React Console)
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
Rebuild bundled console assets and run all verification checks:
```bash
cd console && npm run typecheck && npm run build && cd ..
# Sync console/dist/* into src/anonix_gateway/static/
ruff check src tests && ruff format --check src tests && mypy src && pytest -v
```

---

## 9. First-Run Configuration & Day-to-Day Usage Walkthrough

1. **One-Time `/setup`:** Open your gateway URL (`https://mask.company.com` or `http://localhost:9000`). Create your Organization and initial `platform_admin`. Once created, `/setup` permanently locks (`409 Conflict`).
2. **Add Team Admins (`USERS` tab):** Create additional `platform_admin`, `policy_author` (policies + playground only), or `auditor` (read-only policies + audit log) accounts.
3. **Create & Test Policy (`POLICIES` tab):**
   * Author YAML (`version: "1.0"`, see [Policy & `anonix` Reference](docs/policies.md) and [`examples/policies/`](examples/policies/)).
   * Test JSON, XML, YAML, or CSV in the **Live Policy Playground** before saving.
   * Every edit publishes a new immutable revision (`v1`, `v2`, ...); click any version button to activate or roll back instantly.
4. **Configure Caller Authentication (`AUTH` and/or `KEYS` tabs):**
   * **API Keys (`KEYS` tab):** Create a key, assign comma-separated groups, and copy the `axk_...` secret (shown once). Leave **Allowed Policies** unchecked to allow any policy granted by the key's `GroupMapping`s, or check specific policies to restrict the key further.
   * **OIDC / JWT (`AUTH` tab):** Add your Okta, Google, Microsoft Entra ID, Keycloak, or Auth0 issuer URL, optional audience, and `groups` claim.
   * **Trusted-Proxy (`AUTH` tab):** Behind NGINX/Kong/ALB, configure allowed proxy CIDRs and shared secret (`X-Anonix-Proxy-Secret`); see [`examples/nginx-trusted-proxy.conf`](examples/nginx-trusted-proxy.conf).
5. **Create Group Mappings (`MAPPINGS` tab):**
   * Map `external_group` $\rightarrow$ `policy` + optional `policy_role` (leave blank for unscoped/default rules) + `priority` (**higher integer wins** if a caller belongs to multiple mapped groups).
   * Deleting a policy cascades to its `GroupMapping`s (callers then fail closed with `403`), unless a `ProxyRoute` still references that policy (`RESTRICT`).
6. **Register Upstreams & Proxy Routes (`UPSTREAMS` & `ROUTES` tabs — skip if using `/v1/mask` only):**
   * **Upstream:** Set Base URL (e.g. `http://demo-upstream:8080` or `https://internal-api.company.internal`) and optional encrypted outbound auth (`bearer`, `api_key_header`, `basic`).
   * **Proxy Route:** Set prefix (served at `/proxy{prefix}/*`), upstream, policy, `allowed_methods`, `blocked_subpaths`, `on_unstructured` (`fail_closed` recommended), and **Strip prefix** (uncheck if the upstream expects the prefix path; check if `/proxy/api/users` should hit upstream `/users`).
7. **Call the Data Plane & Inspect `AUDIT`:**
   * **`POST /v1/mask`:** Send JSON (`{"format":"json","payload":{...}}` or raw body) or XML/YAML/CSV (`Content-Type` + optional `X-Anonix-Format`). Omit `"policy"` / `X-Anonix-Policy` to auto-select the caller's highest-priority `GroupMapping` policy, or specify one explicitly (`403` if unmapped).
   * **`/proxy/{prefix}/*`:** Authenticate with `X-API-Key: axk_...`, `Authorization: Bearer ...`, or Trusted-Proxy headers.
   * **`AUDIT` tab:** Displays caller, auth method, resolved role, format, HTTP status, and latency with **zero PII**.

---

## 10. Complete Environment Variable Reference (`ANONIX_*`)

| Variable | Default | Where You Get It / Purpose |
| :--- | :--- | :--- |
| `ANONIX_ENV` | `development` | Set `production` on real servers (enforces keys); `development` auto-generates local secrets. |
| `ANONIX_HOST` | `0.0.0.0` | ASGI bind host. |
| `ANONIX_PORT` | `8000` | ASGI bind port (`docker-compose.yml` maps `${ANONIX_PORT:-8000}:8000`). |
| `ANONIX_LOG_LEVEL` | `INFO` | `DEBUG`, `INFO`, `WARNING`, `ERROR`. |
| `ANONIX_TENANCY_MODE` | `single_org` | `single_org` (`default` tenant) or `multi_tenant` (`X-Anonix-Tenant`). |
| `ANONIX_DATABASE_URL` | *(SQLite in `data_dir`)* | **Bundled Docker:** Pre-set. **CLI:** Blank for SQLite. **BYOD:** `postgresql+asyncpg://user:pass@host:5432/db` from your DBA/cloud provider. |
| `ANONIX_REDIS_URL` | *(empty)* | `redis://host:6379/0` for shared multi-replica rate limiting. Omit for built-in in-memory limiting. |
| `ANONIX_MASTER_KEY` | *(auto in dev)* | Generate once via `anonix-gateway keygen`. Encrypts stored secrets and salts pseudonymization. |
| `ANONIX_ADMIN_JWT_SECRET` | *(auto in dev)* | Generate once via `anonix-gateway keygen`. Signs/verifies Admin Console JWTs. |
| `ANONIX_DATA_DIR` | `./data` | Directory for local SQLite DB and dev `.anonix_secrets.json`. |
| `ANONIX_ALLOW_PRIVATE_UPSTREAMS` | `false` (`true` in Compose) | Set `true` to allow `/proxy/*` to reach private/VPC/loopback IPs; metadata IPs stay blocked. |
| `ANONIX_BOOTSTRAP_ADMIN_EMAIL` | *(empty)* | Optional email for unattended first-run bootstrap (skips `/setup`). |
| `ANONIX_BOOTSTRAP_ADMIN_PASSWORD` | *(empty)* | Optional password (`min 8 chars`) for unattended bootstrap. |
| `ANONIX_BOOTSTRAP_ORG_NAME` | `Default Organization` | Organization name used by headless bootstrap. |
| `ANONIX_ADMIN_TOKEN_TTL_MINUTES` | `480` | Admin session JWT lifetime in minutes (8 hours). |
| `ANONIX_RATE_LIMIT_PER_MINUTE` | `120` | Data-plane per-caller requests allowed per minute. |
| `ANONIX_MAX_PAYLOAD_BYTES` | `10485760` | Maximum inbound/upstream payload size in bytes (10 MiB). |
| `ANONIX_CORS_ORIGINS` | *(empty)* | Comma-separated allowed CORS origins (for separate frontend dev). |
| `ANONIX_SSL_CERTFILE` / `ANONIX_SSL_KEYFILE` | *(empty)* | PEM cert/key paths from IT/`certbot` for direct native TLS (CLI only). |
| `ANONIX_DOMAIN` | `localhost` | Public DNS domain for Caddy `--profile tls`. |
| `ANONIX_CONTROL_PLANE_ENABLED` | `true` | Set `false` on public Data Plane servers to disable `/`, `/setup`, and `/api/admin/*`. |
| `ANONIX_DATA_PLANE_ENABLED` | `true` | Set `false` on private Admin servers to disable `/v1/mask` and `/proxy/*`. |

---

## 11. Health Probes, Upgrades, Backups & Troubleshooting

### Health & Readiness Probes
* `GET /healthz` $\rightarrow$ Liveness probe (`200 OK` when ASGI server is running).
* `GET /readyz` $\rightarrow$ Readiness probe (`200 OK` when database query succeeds; `503` otherwise).

### Upgrades & Backups
* **Database Backup:** Back up only your PostgreSQL database (or `./data/anonix.db`) and your `.env` secrets (`ANONIX_MASTER_KEY` + `ANONIX_ADMIN_JWT_SECRET`). Without `ANONIX_MASTER_KEY`, encrypted upstream/proxy credentials cannot be decrypted.
* **Upgrading:** Pull the latest image or `pip install -U anonix-gateway`, run `alembic upgrade head` (or let startup initialize schema), and restart containers.

### Troubleshooting Matrix

| Symptom | Cause | Resolution |
| :--- | :--- | :--- |
| Windows port bind error on `8000` / `8080` | Hyper-V / WinNAT port reservation | Set `$env:ANONIX_PORT="9000"` (and `$env:ANONIX_DEMO_PORT="9080"`) before `docker compose up`. |
| Old policies/users appear after deleting folder | Docker Compose kept the named `anonix_pg_data` volume | Run `docker compose down -v` inside the folder before starting fresh. |
| Gateway exits immediately in `production` | Missing `ANONIX_MASTER_KEY` or `ANONIX_ADMIN_JWT_SECRET` | Run `anonix-gateway keygen` and add both to `.env` or secret manager. |
| `400 Unexpected UTF-8 BOM` (Windows PowerShell) | `Set-Content -Encoding utf8` in PS 5.1 writes a BOM | Write JSON files without BOM (`[System.Text.UTF8Encoding]::new($false)`). |
| `401 Unauthorized` on `/v1/mask` or `/proxy/*` | Missing/invalid/revoked API key, expired JWT, or bad proxy secret | Check credentials and `AUTH` / `KEYS` configuration. |
| `403 Forbidden` on `/v1/mask` or `/proxy/*` | Unmapped group, cross-policy request, `allowed_policy_ids` lock, or `blocked_subpaths` | Add a `GroupMapping` for the caller's group to the target policy, or check key/route restrictions. |
| `404` on `/v1/mask` before `/setup` | `default` tenant not created yet | Complete `/setup` once (or configure `ANONIX_BOOTSTRAP_ADMIN_*`). |
| `404` from upstream on `/proxy/*` | `Strip prefix` setting mismatch | Toggle **Strip prefix** on the `ProxyRoute` to match what the upstream expects. |
| `502 Bad Gateway` on `/proxy/*` | SSRF guard blocked private IP, upstream unreachable, or masking failed | Set `ANONIX_ALLOW_PRIVATE_UPSTREAMS=true` for VPC/local upstreams; verify upstream health and policy selectors. |
