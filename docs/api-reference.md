# API Reference

Anonix Gateway exposes four endpoint groups:

* **Health & Readiness:** `/healthz`, `/readyz`
* **First-Run Setup & Admin Login:** `/api/setup/*`, `/api/admin/login`
* **Data Plane:** `POST /v1/mask`, `/proxy/{prefix}/*` *(controlled by `ANONIX_DATA_PLANE_ENABLED`)*
* **Control Plane:** `/api/admin/*` *(controlled by `ANONIX_CONTROL_PLANE_ENABLED`)*

---

## Health & Readiness

| Method | Path | Auth | Response |
| :--- | :--- | :--- | :--- |
| `GET` | `/healthz` | None | `200 OK` — Liveness probe: `{"status":"ok","version":"0.1.6"}` |
| `GET` | `/readyz` | None | `200 OK` — Readiness probe verifying DB connectivity: `{"status":"ready","version":"0.1.6"}`; returns `503 Service Unavailable` if the database is unreachable |

*(The `version` field reflects the installed `anonix-gateway` package version, i.e., `anonix_gateway.__version__`.)*

---

## First-Run Setup & Admin Login

| Method | Path | Auth | Description |
| :--- | :--- | :--- | :--- |
| `GET` | `/api/setup/status` | None | Returns `{"bootstrapped": bool, "tenancy_mode": str}` |
| `POST` | `/api/setup/bootstrap` | None (one-time) | Creates initial org and `platform_admin`, returning `201 Created` with an admin JWT (`409 Conflict` if already bootstrapped) |
| `POST` | `/api/admin/login` | None | Authenticates a local admin and returns an HS256 Bearer JWT |

---

## Data Plane Headers Reference

### Request Headers

| Header | Used By | Required? | Description & Example |
| :--- | :--- | :--- | :--- |
| `X-API-Key` | API Key auth | Conditional *(1 of 3 auth modes)* | Opaque API key (`axk_...`); alternative to `Authorization: Bearer axk_...`. |
| `Authorization` | OIDC / JWT or API Key | Conditional *(1 of 3 auth modes)* | `Bearer <oidc_jwt>` for OIDC authentication, or `Bearer axk_...` for API Key authentication. |
| `X-Anonix-User` | Trusted-Proxy auth | Required for Trusted-Proxy | Verified user ID injected by your edge proxy (e.g. `dr.smith@college.edu`). |
| `X-Anonix-Groups` | Trusted-Proxy auth | Required for role/policy resolution in Trusted-Proxy | Comma-separated verified groups injected by your edge proxy (e.g. `faculty-researchers,staff`). |
| `X-Anonix-Proxy-Secret` | Trusted-Proxy auth | Required for Trusted-Proxy | Shared secret verified in constant time (`hmac.compare_digest`) alongside the provider's source CIDR allowlist. |
| `X-Anonix-Policy` | `POST /v1/mask` only | Optional | Target policy name or UUID. If omitted (and not set in a JSON envelope), the gateway auto-selects the caller's highest-priority `GroupMapping.policy_id`. |
| `X-Anonix-Format` | `POST /v1/mask` only | Optional | Explicit payload format override (`json`, `xml`, `yaml`, `csv`); takes precedence over `Content-Type` *(a `format` field inside a JSON envelope overrides this for envelope payloads)*. |
| `X-Anonix-Tenant` | Both `/v1/mask` & `/proxy/*` | Optional (`single_org`) / Recommended (`multi_tenant`) | Target tenant slug when `ANONIX_TENANCY_MODE=multi_tenant` (defaults to `default` if omitted; ignored in `single_org` mode). |
| `Content-Type` | `POST /v1/mask` | Recommended | Used to auto-detect input format (`application/json`, `application/xml`, `application/yaml`, `text/csv`) when `X-Anonix-Format` and envelope `format` are omitted; defaults to `json`. |

### Response Headers

Returned on all masked `200` responses from `/v1/mask` and masked upstream responses from `/proxy/*`:

| Header | Description |
| :--- | :--- |
| `X-Anonix-Request-ID` | UUID linking the response to its Zero-PII `AuditEvent` record. |
| `X-Anonix-Role` | Resolved policy role (`default` if `GroupMapping.policy_role` is blank). |
| `X-Anonix-Policy` | Name of the `MaskingPolicy` applied. |
| `X-Anonix-Policy-Version` | Immutable active policy version number (`1`, `2`, ...). |

**Automatic security hardening headers:** All responses include `X-Content-Type-Options: nosniff`, `X-Frame-Options: DENY`, and `Referrer-Policy: no-referrer`. All `/v1/*`, `/proxy/*`, and `/api/*` responses also include `Cache-Control: no-store`.

---

## Data Plane: Direct Masking (`POST /v1/mask`)

Masks an in-memory `JSON`, `XML`, `YAML`, or `CSV` payload according to the caller's resolved `GroupMapping` and active `MaskingPolicy`. Requires caller authentication via API Key, OIDC/JWT, or Trusted-Proxy headers.

### Accepted Input Modes

1. **JSON Envelope mode:** Send `Content-Type: application/json` with a JSON object containing `"payload"` (and optional `"policy"` or `"policy_id"`, plus optional `"format": "json" | "xml" | "yaml" | "csv"`):
   ```json
   {
     "policy": "pii-masking-policy",
     "format": "json",
     "payload": { "name": "Jane Doe", "email": "jane.doe@example.com", "ssn": "123-45-6789" }
   }
   ```
   *(If `"payload"` is a string, it is encoded as UTF-8 and parsed using `"format"`; otherwise it is serialized as JSON.)*
2. **Raw Payload mode:** Send the raw JSON, XML, YAML, or CSV document directly in the request body with `Content-Type` (plus optional `X-Anonix-Policy` and `X-Anonix-Format` headers).

> **Windows PowerShell 5.1 Tip:** PowerShell 5.1 strips escaped double quotes (`\"`) when passing inline JSON strings to native binaries. Pipe JSON into `curl.exe --data-binary "@-"` instead:
> ```powershell
> '{"policy":"pii-masking-policy","format":"json","payload":{"email":"jane@example.com","ssn":"123-45-6789"}}' | `
>   curl.exe -s -i -X POST http://localhost:8000/v1/mask `
>     -H "X-API-Key: axk_your_key_here" `
>     -H "Content-Type: application/json" `
>     --data-binary "@-"
> ```

### 1. JSON Envelope with API Key (Explicit `policy`)

```bash
curl -i -X POST http://localhost:8000/v1/mask \
  -H "X-API-Key: axk_your_key_here" \
  -H "Content-Type: application/json" \
  -d '{
    "policy": "pii-masking-policy",
    "format": "json",
    "payload": {
      "name": "Jane Doe",
      "email": "jane.doe@example.com",
      "ssn": "123-45-6789"
    }
  }'
```

Example response (assuming a policy that suppresses `$.ssn` and masks `$.email`):

```http
HTTP/1.1 200 OK
Content-Type: application/json
Cache-Control: no-store
Referrer-Policy: no-referrer
X-Content-Type-Options: nosniff
X-Frame-Options: DENY
X-Anonix-Request-ID: 740b102e-2640-4e72-ba6b-2432a04ce036
X-Anonix-Role: researcher
X-Anonix-Policy: pii-masking-policy
X-Anonix-Policy-Version: 1

{
  "name": "Jane Doe",
  "email": "j***@example.com"
}
```

### 2. Raw JSON (No Envelope) with OIDC/JWT & Auto-Selected Policy

Omitting `X-Anonix-Policy` lets the gateway pick the policy from the caller's highest-priority `GroupMapping`:

```bash
curl -i -X POST http://localhost:8000/v1/mask \
  -H "Authorization: Bearer <oidc_jwt>" \
  -H "Content-Type: application/json" \
  -d '{
    "name": "Jane Doe",
    "email": "jane.doe@example.com",
    "ssn": "123-45-6789"
  }'
```

### 3. Raw XML with API Key

```bash
curl -i -X POST http://localhost:8000/v1/mask \
  -H "X-API-Key: axk_your_key_here" \
  -H "X-Anonix-Policy: pii-masking-policy" \
  -H "Content-Type: application/xml" \
  -d '<patient><name>Jane Doe</name><email>jane.doe@example.com</email><ssn>123-45-6789</ssn></patient>'
```

### 4. Raw YAML

Uses `Content-Type: application/yaml` (you can also pass `-H "X-Anonix-Format: yaml"` to force YAML detection explicitly):

```bash
curl -i -X POST http://localhost:8000/v1/mask \
  -H "X-API-Key: axk_your_key_here" \
  -H "X-Anonix-Policy: pii-masking-policy" \
  -H "Content-Type: application/yaml" \
  -H "X-Anonix-Format: yaml" \
  --data-binary $'name: Jane Doe\nemail: jane.doe@example.com\nssn: "123-45-6789"\n'
```

### 5. Raw CSV

Use `--data-binary` so line breaks are preserved (standard `-d` strips newlines):

```bash
curl -i -X POST http://localhost:8000/v1/mask \
  -H "X-API-Key: axk_your_key_here" \
  -H "X-Anonix-Policy: pii-masking-policy" \
  -H "Content-Type: text/csv" \
  -H "X-Anonix-Format: csv" \
  --data-binary $'name,email,ssn\nJane Doe,jane.doe@example.com,123-45-6789\n'
```

### 6. Trusted-Proxy Headers (`POST /v1/mask`, Edge Proxy → Anonix Internal Call)

> **Security Note:** End clients must **never** hold or send `X-Anonix-Proxy-Secret`. Your edge proxy (NGINX, Kong, Envoy, AWS ALB) strips any client-supplied `X-Anonix-*` headers and injects these headers over a private network matching the provider's CIDR allowlist.

```bash
curl -i -X POST http://gateway-api:8000/v1/mask \
  -H "X-Anonix-User: dr.smith@college.edu" \
  -H "X-Anonix-Groups: faculty-researchers,staff" \
  -H "X-Anonix-Proxy-Secret: your-shared-secret" \
  -H "X-Anonix-Policy: pii-masking-policy" \
  -H "Content-Type: application/json" \
  -d '{"name": "Jane Doe", "email": "jane.doe@example.com", "ssn": "123-45-6789"}'
```

### 7. Multi-Tenant Request (`ANONIX_TENANCY_MODE=multi_tenant`)

Include `X-Anonix-Tenant` to target a specific tenant slug instead of `default`:

```bash
curl -i -X POST http://localhost:8000/v1/mask \
  -H "X-Anonix-Tenant: college-a" \
  -H "X-API-Key: axk_your_key_here" \
  -H "Content-Type: application/json" \
  -d '{"name": "Jane Doe", "email": "jane.doe@example.com", "ssn": "123-45-6789"}'
```

---

## Data Plane: Reverse Proxy (`/proxy/{prefix}/*`)

Authenticates the caller, matches an active `ProxyRoute`, fetches the upstream response in RAM, masks it with `anonix`, and fails closed if masking fails or an unsupported content type is returned.

### Path Mapping & Header Behavior

* **Route matching (longest-prefix-wins):** Requests to `/proxy<route_prefix><subpath>?<query>` match the active `ProxyRoute` with the longest matching `route_prefix` (for example, `/students/grades` beats `/students`).
* **`strip_prefix` behavior:**
  * `strip_prefix = true`: forwards `<subpath>?<query>` to `<upstream.base_url>` (e.g. route prefix `/students` turns `/proxy/students/101?expand=true` into `<upstream.base_url>/101?expand=true`).
  * `strip_prefix = false`: forwards `<route_prefix><subpath>?<query>` to `<upstream.base_url>` (e.g. `/proxy/students/101?expand=true` becomes `<upstream.base_url>/students/101?expand=true`).
* **Header stripping & outbound auth:** Before forwarding to the upstream, Anonix automatically strips hop-by-hop headers (`Connection`, `Keep-Alive`, `Proxy-Authenticate`, `Proxy-Authorization`, `TE`, `Trailers`, `Transfer-Encoding`, `Upgrade`, `Host`, `Content-Length`) and inbound caller authentication headers (`Authorization`, `X-API-Key`, `X-Anonix-User`, `X-Anonix-Groups`, `X-Anonix-Proxy-Secret`). If the configured `Upstream` has an outbound credential (`bearer`, `basic`, or `api_key_header`), Anonix decrypts it in RAM and injects it into the outbound request.

### 1. API Key

*(Both `X-API-Key: axk_...` and `Authorization: Bearer axk_...` are accepted.)*

```bash
curl -i http://localhost:8000/proxy/students/101 \
  -H "X-API-Key: axk_your_key_here"
```

### 2. OIDC / JWT

```bash
curl -i http://localhost:8000/proxy/students/101 \
  -H "Authorization: Bearer <oidc_jwt>"
```

### 3. Trusted-Proxy Headers (Edge Proxy → Anonix Internal Call)

```bash
curl -i http://gateway-api:8000/proxy/students/101 \
  -H "X-Anonix-User: dr.smith@college.edu" \
  -H "X-Anonix-Groups: faculty-researchers,staff" \
  -H "X-Anonix-Proxy-Secret: your-shared-secret"
```

### 4. Multi-Tenant Proxy Request (`ANONIX_TENANCY_MODE=multi_tenant`)

```bash
curl -i http://localhost:8000/proxy/students/101 \
  -H "X-Anonix-Tenant: college-a" \
  -H "X-API-Key: axk_your_key_here"
```

---

## Data Plane HTTP Status Codes

| Status | Meaning |
| :--- | :--- |
| `200` *(or upstream status on `/proxy/*`)* | Masked response returned with `X-Anonix-*` headers (or `204` / empty body passed through on `/proxy/*` without masking). |
| `400 Bad Request` | Empty request body, invalid JSON syntax, or masking execution error on `POST /v1/mask`. |
| `401 Unauthorized` | Missing, invalid, revoked, or expired API key; invalid/expired OIDC JWT (or no enabled OIDC provider); or failed Trusted-Proxy CIDR/shared-secret check. |
| `403 Forbidden` | Caller has no group claims, no matching `GroupMapping`, cross-policy request not allowed by caller mappings, `ApiKey.allowed_policy_ids` violation, or `ProxyRoute.blocked_subpaths` match. |
| `404 Not Found` | Unknown or inactive tenant (`multi_tenant`), unknown policy name/ID, or no matching active `ProxyRoute` prefix. |
| `405 Method Not Allowed` | HTTP method is not in `ProxyRoute.allowed_methods`. |
| `409 Conflict` | Target `MaskingPolicy` has no active version (or `POST /api/setup/bootstrap` was already completed). |
| `413 Payload Too Large` | Request body exceeds `ANONIX_MAX_PAYLOAD_BYTES` (default `10485760` bytes / 10 MiB). |
| `429 Too Many Requests` | Per-caller rate limit exceeded (`ANONIX_RATE_LIMIT_PER_MINUTE`, default `120` requests/min). |
| `502 Bad Gateway` | Upstream is inactive or unreachable, upstream URL failed SSRF validation, upstream returned an unstructured/unsupported content type under `on_unstructured=fail_closed`, or proxy masking failed (raw upstream body is dropped). |
| `504 Gateway Timeout` | Upstream did not respond within `Upstream.timeout_seconds`. |

---

## Control Plane (`/api/admin/*`)

All `/api/admin/*` endpoints require `Authorization: Bearer <admin_jwt>` obtained from `POST /api/admin/login` (or the initial `POST /api/setup/bootstrap`). Access is enforced by Control Plane RBAC with three roles:

* **`platform_admin`** — Full control over all admin endpoints (auth providers, API keys, upstreams, proxy routes, admin users, policies, group mappings, and audit logs).
* **`policy_author`** — Manage policies (create, version, activate, delete, playground) and read (`GET`) group mappings.
* **`auditor`** — Read-only (`GET`) access to policies and Zero-PII audit logs.

### Endpoint Summary

* **Policies:** `GET/POST /api/admin/policies`, `POST /api/admin/policies/{id}/versions`, `POST /api/admin/policies/{id}/versions/{ver}/activate`, `DELETE /api/admin/policies/{id}`, `POST /api/admin/policies/playground`
* **Auth Providers:** `GET/POST /api/admin/auth-providers`, `PATCH/DELETE /api/admin/auth-providers/{id}`
* **Group Mappings:** `GET/POST /api/admin/group-mappings`, `PATCH/DELETE /api/admin/group-mappings/{id}`
* **API Keys:** `GET/POST /api/admin/api-keys`, `PATCH/DELETE /api/admin/api-keys/{id}`, `POST /api/admin/api-keys/{id}/revoke`
* **Upstreams:** `GET/POST /api/admin/upstreams`, `PATCH/DELETE /api/admin/upstreams/{id}`
* **Proxy Routes:** `GET/POST /api/admin/routes`, `PATCH/DELETE /api/admin/routes/{id}`
* **Admin Users:** `GET/POST /api/admin/users`, `PATCH/DELETE /api/admin/users/{id}`
* **Audit Logs:** `GET /api/admin/audit?limit=50`
