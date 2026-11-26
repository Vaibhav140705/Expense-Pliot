# Environment variables and secrets

Development uses `backend/.env` as configured in `backend/app/core/settings.py`; `.env.example` is a placeholder reference. Start production configuration from the tracked `.env.production.example`; Compose reads the operator-maintained `.env.production` via both Compose `--env-file` (for interpolation) and service `env_file` (for application settings). Keep the copied file outside Git with restrictive permissions. Secret values are mounted from files under `.secrets/` and are excluded from Git and build contexts.

| Variable | Scope | Production guidance |
|---|---|---|
| `APP_NAME`, `APP_VERSION`, `API_V1_PREFIX` | Backend | Metadata and route prefix. |
| `ENVIRONMENT` | Backend | Set `production`; allowed values are development, test, production. |
| `DEBUG` | Backend | Set `false`. |
| `DATABASE_URL` | Backend/migration | Compose entrypoint builds it from `POSTGRES_*`; do not configure it to the local `expense_pilot` DB. |
| `POSTGRES_DB`, `POSTGRES_USER`, `POSTGRES_PASSWORD_FILE` | Compose | Use a dedicated DB/user and a mounted secret file. Compose maps the password file to Postgres' supported `_FILE` interface. |
| `JWT_SECRET_KEY_FILE` / `JWT_SECRET_KEY` | Backend | Compose reads the mounted secret file into the process environment immediately before start. Use a unique random value of at least 32 characters. Never expose it to Vite. |
| `JWT_ALGORITHM`, `ACCESS_TOKEN_EXPIRE_MINUTES`, `REFRESH_TOKEN_EXPIRE_DAYS` | Backend | Keep the approved signing algorithm and short access-token lifetime. |
| `REFRESH_COOKIE_NAME`, `CSRF_COOKIE_NAME`, `CSRF_HEADER_NAME`, `AUTH_COOKIE_PATH`, `COOKIE_SAMESITE`, `COOKIE_DOMAIN` | Backend | Keep Secure HttpOnly refresh cookie and CSRF protections. Same-origin Compose defaults normally need no cookie domain. |
| `FRONTEND_ORIGINS` | Backend | JSON list of explicit HTTPS origins; never wildcard with credentials. |
| `HOST`, `PORT`, `WEB_CONCURRENCY` | Backend | Compose binds to `0.0.0.0:8000`; tune process count to memory and connection limits. |
| `TRUSTED_PROXY_IPS` | Backend | Compose sets only the fixed frontend proxy address. Change together with `FRONTEND_PROXY_IP` and `INGRESS_SUBNET`. Never trust arbitrary public clients. |
| `LOG_LEVEL`, `DOCS_ENABLED`, `HSTS_MAX_AGE_SECONDS` | Backend | Use INFO/WARNING, disable API docs in production unless deliberately exposed, retain HSTS behind HTTPS. |
| `REDIS_URL`, `CELERY_BROKER_URL`, `CELERY_RESULT_BACKEND` | Backend/worker | Compose builds Redis URLs from the mounted Redis secret. Task results are ignored; no result backend is required. |
| `REDIS_PASSWORD_FILE`, `REDIS_USER`, `REDIS_DB`, `REDIS_SOCKET_TIMEOUT_SECONDS` | Compose/backend | Redis uses ACL authentication, persistence, a 384 MiB `noeviction` limit, and bounded connection timeouts. |
| `RATE_LIMIT_ENABLED`, `AUTH_RATE_LIMIT`, `UPLOAD_RATE_LIMIT`, `AI_RATE_LIMIT`, `RATE_LIMIT_WINDOW_SECONDS` | Backend | Rate limits default on in production and require Redis. Tune to traffic and trusted-proxy setup. |
| `RECEIPT_STORAGE_PATH`, `MAX_RECEIPT_UPLOAD_BYTES` | Backend/worker | Same path in API and workers, backed by shared persistent `receipt_data` volume. Nginx also allows 10 MiB request bodies; keep it aligned if the backend limit is changed. |
| `OCR_PROVIDER`, `OCR_REVIEW_CONFIDENCE_THRESHOLD`, `GOOGLE_APPLICATION_CREDENTIALS` | Backend/worker | Tesseract runs locally in the image. Google Vision remains optional and its credential path is not needed unless selected. |
| `AI_PROVIDER`, `OPENAI_API_KEY`, `OPENAI_MODEL`, `OPENAI_BASE_URL`, `GROQ_API_KEY`, `GROQ_MODEL`, `GROQ_BASE_URL`, `AI_REQUEST_TIMEOUT_SECONDS`, `AI_REVIEW_CONFIDENCE_THRESHOLD` | Backend/worker | Provider keys are optional, backend-only secrets. Add keys to the protected environment only when the selected provider is enabled. |
| `VITE_API_BASE_URL`, `VITE_CSRF_COOKIE_NAME`, `VITE_CSRF_HEADER_NAME` | Frontend build | Public configuration only. Default API base is relative `/api/v1`, routed by Nginx. Never put credentials or private API keys in any `VITE_*` value. |
| `APP_ENV_FILE`, `FRONTEND_BIND_ADDRESS`, `FRONTEND_PORT`, `INGRESS_SUBNET`, `FRONTEND_PROXY_IP`, `CELERY_WORKER_CONCURRENCY` | Compose CLI | Non-secret deployment settings; Compose reads them from the CLI `--env-file`. |

Generate secrets with a cryptographically secure generator such as `openssl rand -hex 32`; JWT can use 48 random bytes. Do not reuse development credentials, print values, commit them, or pass them through frontend build arguments. Restrict `.env.production` and secret-file ACLs to deployment operators. Rotate database/Redis credentials and JWT signing keys through an explicit maintenance procedure because JWT rotation invalidates outstanding access tokens.
