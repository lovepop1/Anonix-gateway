# Anonix Gateway — Demo Videos

Step-by-step narrated video walkthroughs covering every deployment topology, inbound authentication mode, reverse proxy route, and Admin Console governance feature of **Anonix Gateway** (plus companion videos for the core **`anonix`** Python library).

> **Watch on YouTube:** [youtube.com/@Anonix-j4n](https://www.youtube.com/@Anonix-j4n) · **Setup Reference:** [`SETUP.md`](../SETUP.md) · **API Reference:** [`docs/api-reference.md`](../docs/api-reference.md)

---

## Video Index

| # | Video | Focus / Topology | Duration | Watch |
| :-: | :--- | :--- | :-: | :-: |
| **01** | [Zero-Docker PyPI CLI, Auto-SQLite & Native Direct HTTPS](#01--zero-docker-pypi-cli-auto-sqlite--native-direct-https) | `pip install anonix-gateway`, SQLite persistence, `--ssl-certfile` | `3:02` | [▶ YouTube](https://www.youtube.com/watch?v=BzK4UoICm2g) |
| **02** | [Bundled Docker Compose (Postgres 16, `/setup` Lock & Optional Redis)](#02--bundled-docker-compose-postgres-16-setup-lock--optional-redis) | 2-container Docker stack, HTTP `409` bootstrap lock, Redis add-on | `2:19` | [▶ YouTube](https://www.youtube.com/watch?v=GpuMzsLSYM0) |
| **03** | [Single Cloud VM + Automatic HTTPS via Caddy (`--profile tls`)](#03--single-cloud-vm--automatic-https-via-caddy---profile-tls) | `ANONIX_ENV=production`, `keygen`, 3-line `Caddyfile`, port `443` | `2:17` | [▶ YouTube](https://www.youtube.com/watch?v=SRW-lEY69Z0) |
| **04** | [Enterprise BYOD PostgreSQL (Docker & Standalone `pip` Sharing 1 DB)](#04--enterprise-byod-postgresql-docker--standalone-pip-sharing-1-db) | External RDS/Postgres, headless CI bootstrap, multi-runtime HA | `2:22` | [▶ YouTube](https://www.youtube.com/watch?v=B3vOMsma-RI) |
| **05** | [Split Control & Data Plane Isolation (Pure Env Vars + Docker HA)](#05--split-control--data-plane-isolation-pure-env-vars--docker-ha) | 2-env-var plane split, Docker Split Plane + Caddy, `404` isolation, live `v1→v2` sync | `3:25` | [▶ YouTube](https://www.youtube.com/watch?v=1uUSK5MJvoU) |
| **06** | [All 3 Inbound Auth Modes & Fail-Closed Reverse Proxy (`/proxy/*`)](#06--all-3-inbound-auth-modes--fail-closed-reverse-proxy-proxy) | Scoped API Keys, Trusted-Proxy CIDR/Secret, OIDC/JWT, `/proxy/*` (`405`/`403`) | `2:42` | [▶ YouTube](https://www.youtube.com/watch?v=FncsoAZ-56Q) |
| **07** | [Admin Console Deep Dive (`k`-Anonymity, Rollback, RBAC & Multi-Tenant)](#07--admin-console-deep-dive-k-anonymity-rollback-rbac--multi-tenant) | Canonical `1.0` policy, XML Playground, 1-click rollback, 3-tier RBAC, 2-tenant isolation | `3:27` | [▶ YouTube](https://www.youtube.com/watch?v=5lxBNkH1jqk) |
| **08** | [Core `anonix` Library: All 10 Masking Techniques & 4 Formats](#08--core-anonix-library-all-10-masking-techniques--4-formats) | `pip install anonix`, CLI (`techniques`, `formats`, `validate`, `schema`), JSON/XML/YAML/CSV, `--dry-run` & `--report` | `3:04` | [▶ YouTube](https://www.youtube.com/watch?v=W1f_0BPLolQ) |
| **09** | [Core `anonix` Library: Roles, Subtree Scopes, `k`-Anonymity & Plugins](#09--core-anonix-library-roles-subtree-scopes-k-anonymity--plugins) | Phase 0 scopes, `k_anonymity` (`verify` vs `enforce`), `on_error: raise`, `unmatched_fields: redact`, `@register_technique` + `--plugin` | `2:35` | [▶ YouTube](https://www.youtube.com/watch?v=uTFL2aluqsY) |

---

## 01 — Zero-Docker PyPI CLI, Auto-SQLite & Native Direct HTTPS

[![Video 01 — Zero-Docker PyPI CLI, Auto-SQLite & Native Direct HTTPS](thumbnails/01_thumb.jpg)](https://www.youtube.com/watch?v=BzK4UoICm2g)

* **Watch:** [https://www.youtube.com/watch?v=BzK4UoICm2g](https://www.youtube.com/watch?v=BzK4UoICm2g) (`3:02`)
* **What it demonstrates:** Installing `anonix-gateway` from PyPI into an empty folder (zero Docker, zero `git clone`), interactive `anonix-gateway init` creating `.env` + `./data/anonix.db`, fail-closed `401` vs masked `200 OK` on `POST /v1/mask`, zero-PII audit logs, SQLite persistence across restarts, and direct HTTPS termination via `--ssl-certfile` / `--ssl-keyfile`.

```bash
pip install anonix-gateway
anonix-gateway init
anonix-gateway serve --port 9000
# Direct HTTPS without Caddy/NGINX:
anonix-gateway serve --port 9443 --ssl-certfile cert.pem --ssl-keyfile key.pem
```

---

## 02 — Bundled Docker Compose (Postgres 16, `/setup` Lock & Optional Redis)

[![Video 02 — Bundled Docker Compose](thumbnails/02_thumb.jpg)](https://www.youtube.com/watch?v=GpuMzsLSYM0)

* **Watch:** [https://www.youtube.com/watch?v=GpuMzsLSYM0](https://www.youtube.com/watch?v=GpuMzsLSYM0) (`2:19`)
* **What it demonstrates:** Launching the core 2-container stack (`postgres` + `gateway`), completing the one-time `/setup` wizard and verifying `/api/setup/bootstrap` permanently locks with `HTTP 409 Conflict`, testing live masking in the Playground and via `curl`, and adding optional Redis (`docker-compose.redis.yml`) for shared multi-replica rate limiting.

```bash
cp .env.example .env
docker compose up -d --build
# Optional shared Redis rate-limit store:
docker compose -f docker-compose.yml -f docker-compose.redis.yml up -d
```

---

## 03 — Single Cloud VM + Automatic HTTPS via Caddy (`--profile tls`)

[![Video 03 — Single Cloud VM + Automatic HTTPS via Caddy](thumbnails/03_thumb.jpg)](https://www.youtube.com/watch?v=SRW-lEY69Z0)

* **Watch:** [https://www.youtube.com/watch?v=SRW-lEY69Z0](https://www.youtube.com/watch?v=SRW-lEY69Z0) (`2:17`)
* **What it demonstrates:** Production fail-closed startup (`ANONIX_ENV=production`), generating cryptographic secrets with `anonix-gateway keygen`, the 3-line [`Caddyfile`](../Caddyfile), and running `docker compose --profile tls up -d` for automatic HTTPS/HTTP3 on port `443` (with automatic Let's Encrypt certificates on any public DNS `A` record).

```bash
docker compose run --rm --no-deps gateway anonix-gateway keygen
docker compose --profile tls up -d --build
```

---

## 04 — Enterprise BYOD PostgreSQL (Docker & Standalone `pip` Sharing 1 DB)

[![Video 04 — Enterprise BYOD PostgreSQL](thumbnails/04_thumb.jpg)](https://www.youtube.com/watch?v=B3vOMsma-RI)

* **Watch:** [https://www.youtube.com/watch?v=B3vOMsma-RI](https://www.youtube.com/watch?v=B3vOMsma-RI) (`2:22`)
* **What it demonstrates:** Connecting [`docker-compose.byod.yml`](../docker-compose.byod.yml) to an external PostgreSQL instance (simulated RDS), automated headless CI bootstrap (`ANONIX_BOOTSTRAP_ADMIN_*`), zero TLS vars in `.env` when behind a corporate load balancer, and proving a standalone `pip` node shares the exact same policies, API keys, and audit ledger in real time.

```bash
docker compose -f docker-compose.byod.yml up -d --build
```

---

## 05 — Split Control & Data Plane Isolation (Pure Env Vars + Docker HA)

[![Video 05 — Split Control & Data Plane Isolation](thumbnails/05_thumb.jpg)](https://www.youtube.com/watch?v=1uUSK5MJvoU)

* **Watch:** [https://www.youtube.com/watch?v=1uUSK5MJvoU](https://www.youtube.com/watch?v=1uUSK5MJvoU) (`3:25`)
* **What it demonstrates:**
  * **Part A (Pure 2-Env-Var Split — Zero Docker):** Splitting the Control Plane (`ANONIX_CONTROL_PLANE_ENABLED=true`, `ANONIX_DATA_PLANE_ENABLED=false`) and Data Plane (`ANONIX_CONTROL_PLANE_ENABLED=false`, `ANONIX_DATA_PLANE_ENABLED=true`) across two lightweight processes sharing one database.
  * **Part B (Docker HA Split Plane + Caddy):** Running [`examples/deploy/docker-compose.split.yml`](../examples/deploy/docker-compose.split.yml), proving `404 Not Found` cross-plane isolation on both `admin.localhost` and `api.localhost`, and verifying instant `v1 → v2` policy sync across planes.

```bash
docker compose --env-file .env -f examples/deploy/docker-compose.split.yml up -d --build
```

---

## 06 — All 3 Inbound Auth Modes & Fail-Closed Reverse Proxy (`/proxy/*`)

[![Video 06 — All 3 Inbound Auth Modes & Reverse Proxy](thumbnails/06_thumb.jpg)](https://www.youtube.com/watch?v=FncsoAZ-56Q)

* **Watch:** [https://www.youtube.com/watch?v=FncsoAZ-56Q](https://www.youtube.com/watch?v=FncsoAZ-56Q) (`2:42`)
* **What it demonstrates:** Policy-scoped API Keys (`403` lock + `401` instant revocation), Trusted-Proxy Headers (CIDR allowlist + constant-time `X-Anonix-Proxy-Secret`), OIDC/JWT provider configuration, and configuring `/proxy/{prefix}/*` in front of an internal REST API with `strip_prefix`, method allowlists (`405`), and blocked subpaths (`403`).

---

## 07 — Admin Console Deep Dive (`k`-Anonymity, Rollback, RBAC & Multi-Tenant)

[![Video 07 — Admin Console Deep Dive](thumbnails/07_thumb.jpg)](https://www.youtube.com/watch?v=5lxBNkH1jqk)

* **Watch:** [https://www.youtube.com/watch?v=5lxBNkH1jqk](https://www.youtube.com/watch?v=5lxBNkH1jqk) (`3:27`)
* **What it demonstrates:**
  * Canonical `anonix 1.0` enterprise policy with 4 roles (`operator` `passthrough: true`, `analyst`, `auditor`, `insurer`), 5 reusable profiles, 6 nested subtree scopes, `k_anonymity` (`k=2`, `strategy: enforce`), and multi-format XML Playground testing.
  * Immutable policy revisions (`v1 → v2`) with zero-restart 1-click rollback (`v2 → v1`).
  * 3-tier Admin Console RBAC (`platform_admin`, `policy_author`, read-only `auditor`).
  * True 2-tenant isolation (`ANONIX_TENANCY_MODE=multi_tenant`): provisioning `clinic-b` alongside `default`, isolated consoles & audit logs, `401 Unauthorized` cross-tenant key rejection, and `404 Not Found` on unknown tenant slugs.

<details>
<summary><strong>v0.1.6 Multi-Tenant Provisioning Snippet (shown in Video 07)</strong></summary>

```python
import asyncio
from anonix_gateway.db.models import AdminUser, Tenant
from anonix_gateway.db.session import get_session_factory, init_db
from anonix_gateway.security.crypto import hash_password

async def provision_tenant(slug: str, name: str, admin_email: str, admin_password: str) -> None:
    await init_db()
    async with get_session_factory()() as session:
        tenant = Tenant(slug=slug, name=name, is_active=True)
        session.add(tenant)
        await session.flush()
        session.add(
            AdminUser(
                tenant_id=tenant.id,
                email=admin_email,
                password_hash=hash_password(admin_password),
                role="platform_admin",
                is_active=True,
            )
        )
        await session.commit()

asyncio.run(provision_tenant("clinic-b", "Clinic B", "admin@clinic-b.org", "ClinicBPass123!"))
```

</details>

---

## 08 — Core `anonix` Library: All 10 Masking Techniques & 4 Formats

[![Video 08 — Core anonix Library: All 10 Masking Techniques & 4 Formats](thumbnails/08_thumb.jpg)](https://www.youtube.com/watch?v=W1f_0BPLolQ)

* **Watch:** [https://www.youtube.com/watch?v=W1f_0BPLolQ](https://www.youtube.com/watch?v=W1f_0BPLolQ) (`3:04`)
* **Repository:** [`lovepop1/Anonix`](https://github.com/lovepop1/Anonix) (`pip install anonix`)
* **What it demonstrates:** Standalone zero-server, zero-disk masking using the core `anonix` engine that powers Anonix Gateway — CLI discovery (`anonix techniques`, `anonix formats`, `anonix validate`, `anonix schema`), all 10 built-in techniques + 4 generalization hierarchies (`date`, `zip`, `age`, `icd10`), format-blind **JSON / XML / YAML / CSV** masking with identical deterministic HMAC pseudonyms, stdin/stdout CLI piping, `--dry-run` preview, and structured `--report report.json`.

```bash
pip install anonix
anonix techniques
anonix formats
anonix mask -i sample.csv -p policy.yaml -s my-hmac-salt --dry-run --report report.json
```

---

## 09 — Core `anonix` Library: Roles, Subtree Scopes, `k`-Anonymity & Plugins

[![Video 09 — Core anonix Library: Roles, Subtree Scopes, k-Anonymity & Plugins](thumbnails/09_thumb.jpg)](https://www.youtube.com/watch?v=uTFL2aluqsY)

* **Watch:** [https://www.youtube.com/watch?v=uTFL2aluqsY](https://www.youtube.com/watch?v=uTFL2aluqsY) (`2:35`)
* **Repository:** [`lovepop1/Anonix`](https://github.com/lovepop1/Anonix) (`pip install anonix`)
* **What it demonstrates:** Governance deep dive into the core `anonix` engine — role matrices & Phase 0 subtree scopes (`operator` `passthrough: true`, `analyst`, `auditor`, fail-closed `default:` dropping 3 of 4 subtrees), built-in record-level `k`-anonymity (`verify` vs progressive `enforce` hierarchy climbing), fail-closed safety (`on_error: raise`, strict allowlist `unmatched_fields: redact`, Python SDK `mode="dry_run"`), and a 25-line custom `@register_technique("mask_iban")` plugin loaded directly via CLI `--plugin`.

```bash
anonix mask --plugin iban_plugin.py -i wire.json -p iban_policy.yaml
```
