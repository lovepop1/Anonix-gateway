# Anonix Gateway Examples

Production-ready reference configurations and declarative `anonix` policy templates.

## Deployment Configs (`examples/deploy/`)

| File | Purpose |
| :--- | :--- |
| [`docker-compose.split.yml`](deploy/docker-compose.split.yml) | Reference split-plane deployment isolating the private Admin Console (`gateway-admin`) from public Data Plane traffic (`gateway-api`) over one shared PostgreSQL database. |
| [`Caddyfile.split`](deploy/Caddyfile.split) | Companion Caddy reverse-proxy config routing separate Admin and API domains for `docker-compose.split.yml`. |
| [`nginx-trusted-proxy.conf`](deploy/nginx-trusted-proxy.conf) | Example NGINX edge proxy configuration terminating TLS and injecting verified `X-Anonix-User`, `X-Anonix-Groups`, and `X-Anonix-Proxy-Secret` headers. |
| [`anonix-gateway.service`](deploy/anonix-gateway.service) | Linux `systemd` service unit for running the PyPI CLI (`pip install anonix-gateway`) on a VM without Docker. |

## Policy Starter Templates (`examples/policies/`)

Paste any template directly into the Admin Console **POLICIES** tab (and test it in the **Live Policy Playground**) or submit via `POST /api/admin/policies`:

| File | Domain / Regulation | Roles Included |
| :--- | :--- | :--- |
| [`ferpa_education.yaml`](policies/ferpa_education.yaml) | Student records (FERPA) | `researcher`, `advisor` |
| [`hipaa_healthcare.yaml`](policies/hipaa_healthcare.yaml) | Healthcare EHR records (HIPAA) | `researcher`, `billing` |
| [`gdpr_customer.yaml`](policies/gdpr_customer.yaml) | Customer PII (GDPR) | `support`, `analytics` |
| [`pci_financial.yaml`](policies/pci_financial.yaml) | Payment & banking records (PCI-DSS) | `analyst`, `auditor` |

See [`docs/policies.md`](../docs/policies.md) for the complete `MaskingPolicy` YAML specification and all 10 built-in techniques.
