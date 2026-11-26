# Production deployment

ExpensePilot's checked-in Compose configuration is a single-host deployment baseline, not a managed high-availability design. It does not create cloud resources or configure a domain, TLS certificate, firewall, or external object store.

## Network and TLS

Point DNS at the Linux host and terminate TLS in an operator-managed reverse proxy (for example, Caddy, Nginx, or a platform ingress). Proxy to `127.0.0.1:8080`. Forward the original `Host`, set `X-Forwarded-Proto: https`, and overwrite any incoming client-supplied `X-Forwarded-For` with the address observed by the TLS proxy. Compose's API trusts forwarded headers only from its fixed frontend proxy address. Keep the proxy on the host; do not bind the Compose frontend to a public interface unless a reviewed firewall and TLS edge are in place. Postgres and Redis have no published host ports. The API is reachable only on Compose networks. Configure the external TLS edge to send HSTS for frontend HTML as well; FastAPI adds HSTS to API responses in production. Only enable `includeSubDomains` when every subdomain is HTTPS-ready.

Use the exact public HTTPS origin in `FRONTEND_ORIGINS`. The UI and API are same-origin through the Nginx `/api/` proxy, preserving HttpOnly refresh cookies and CSRF cookie/header behavior. Production settings reject debug mode, weak placeholder JWT keys, non-PostgreSQL databases, non-HTTPS or wildcard CORS origins, and insecure refresh cookies. The API adds HSTS when it is in production mode. Do not terminate TLS inside this Compose stack or send secure-cookie traffic over public HTTP.

## Initial deployment

Follow [Docker setup](DOCKER_SETUP.md), back up before running migrations, and use the dedicated `migrate` one-off operation. Verify `/api/v1/health/live` and `/api/v1/health/ready`; readiness reports only dependency status and returns 503 when Postgres or Redis is unavailable. `/health` is retained for compatibility. Startup independently rejects a database that is not at one recognized migration head.

## Updates and rollback

1. Inspect the release diff, migration revisions, dependency lockfiles, and image build results.
2. Capture and verify a database backup; preserve receipt storage as well.
3. Build and tag immutable backend/frontend images for the release.
4. Run the migration service once against the explicitly configured Compose database.
5. Recreate the API, worker, Beat, and frontend; inspect health and sanitized logs.
6. If application rollback is needed, return to the previous images only if they support the now-current schema. Migrations are forward-only and are not automatically downgraded. Restore a pre-migration backup only as a deliberate recovery operation with an understood data-loss window.

The backend fails at startup rather than racing migrations across replicas. Run exactly one Celery Beat process; multiple Beat instances could dispatch duplicate outbox work. Worker tasks are late-acknowledged and durable intent lives in PostgreSQL; confirm idempotency and task behavior for the deployed provider configuration before scaling workers.

The baseline Compose setup uses its configured PostgreSQL role for API access and one-off migrations. Before a security-hardened production rollout, separate a runtime role with only required DML privileges from the migration owner and test grants against disposable databases.

## Monitoring

Container logs are JSON structured by the API and avoid exception payloads, receipt text, and credentials. Collect stdout/stderr in the host's log system with access controls and retention. Monitor readiness, container restarts, database capacity, Redis memory/disk, receipt-volume capacity, Celery queue age, failed processing rows, and backup freshness. No metrics exporter or external alerting provider is configured by this milestone.

The current local receipt volume is private and persistent across container recreation on one Docker host, but it is not encrypted object storage and does not provide cross-host durability. For multi-host production, use private object storage with short-lived access and a reviewed storage adapter before moving API and worker services to separate hosts.
