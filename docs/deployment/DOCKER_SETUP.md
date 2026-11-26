# Docker Compose setup

This guide runs a separate ExpensePilot stack. It never points at the existing local `expense_pilot` database. The Compose stack creates its own named PostgreSQL volume and an `expensepilot` database by default.

## Requirements

- Docker Engine with Compose v2 (current Compose plugin; `env_file.required` requires Compose 2.24 or newer).
- A host reverse proxy that terminates HTTPS for production. The frontend container is published only on `127.0.0.1:8080` by default.
- Three local secret files, excluded from Git and images: PostgreSQL password, Redis password, and JWT signing secret.

Use random URL-safe secrets (hex is suitable) so the Redis ACL file parser and shell tooling do not need to interpret punctuation. On Linux:

```sh
mkdir -p .secrets
umask 077
openssl rand -hex 32 > .secrets/postgres_password
openssl rand -hex 32 > .secrets/redis_password
openssl rand -hex 48 > .secrets/jwt_secret
chmod 600 .secrets/*
```

On PowerShell, use `New-Item -ItemType Directory .secrets` and `openssl rand -hex 32 | Set-Content -NoNewline .secrets/postgres_password` (repeat with the sizes above), then restrict file ACLs to the operator account. Do not paste secrets into shell history or commit the files.

Copy `.env.production.example` to `.env.production` and restrict its file ACLs. Set `FRONTEND_ORIGINS` to the public HTTPS application origin, then review the remaining values against [Environment variables](ENVIRONMENT_VARIABLES.md). The example contains placeholder DB/Redis URLs that the container entrypoint replaces; `JWT_SECRET_KEY` is populated from the mounted secret before settings load. Do not place credentials in `VITE_*` variables.

## First startup and migration

Build images and start only the stateful services first:

```sh
docker compose --env-file .env.production build
docker compose --env-file .env.production up -d postgres redis
docker compose --env-file .env.production ps
```

Back up any existing target database before schema changes. Confirm the Compose database name and secret-file paths. Then run the dedicated migration operation once:

```sh
docker compose --env-file .env.production --profile ops run --rm migrate
```

The command uses the repository migration router to choose the fresh lineage for an empty database and the supported legacy lineage for a recognized revision. It refuses unknown, unversioned non-empty, and ambiguous schemas. It does not drop, recreate, or stamp a database. Application replicas never run migrations at startup.

After reviewing the migration output, start services:

```sh
docker compose --env-file .env.production up -d backend celery_worker celery_beat frontend
docker compose --env-file .env.production ps
```

Open the application through the HTTPS reverse proxy. For a local smoke view, `http://127.0.0.1:8080` reaches the frontend container; production cookie settings require HTTPS, so do not treat plain HTTP as an auth verification environment.

## Operations

- `docker compose --env-file .env.production logs --tail=200 backend celery_worker celery_beat`
- `docker compose --env-file .env.production restart backend celery_worker celery_beat frontend`
- `docker compose --env-file .env.production stop` stops services but preserves named volumes.
- Never use `docker compose down -v` against an environment with data. Removing a named volume destroys its contents.
- To update, build the new images, back up PostgreSQL, run the one-off migration, then recreate application services. Review [Production deployment](PRODUCTION_DEPLOYMENT.md) first.

The `data` network has no published ports but permits outbound connections for configured LLM providers. The `ingress` network is internal. Only the frontend is published to loopback. The frontend has a fixed private IP so the API trusts forwarded headers from that reverse proxy only; change `FRONTEND_PROXY_IP` and `INGRESS_SUBNET` together if the default subnet conflicts with the host network.
