#!/bin/sh
# Official postgres image sources non-executable init scripts, so this file
# must remain safe when sourced by docker-entrypoint.sh.
set -eu

export EP_RUNTIME_DB_PASSWORD="$(cat /run/secrets/postgres_runtime_password)"
export EP_MIGRATION_DB_PASSWORD="$(cat /run/secrets/postgres_migration_password)"

psql --username "$POSTGRES_USER" --dbname "$POSTGRES_DB" --set ON_ERROR_STOP=1 <<'SQL'
\getenv runtime_password EP_RUNTIME_DB_PASSWORD
\getenv migration_password EP_MIGRATION_DB_PASSWORD
\getenv database_name POSTGRES_DB
SELECT format('CREATE ROLE expensepilot_runtime LOGIN PASSWORD %L', :'runtime_password') \gexec
SELECT format('CREATE ROLE expensepilot_migrator LOGIN PASSWORD %L', :'migration_password') \gexec
SELECT format('GRANT CONNECT ON DATABASE %I TO expensepilot_runtime, expensepilot_migrator', :'database_name') \gexec
SELECT format('REVOKE CONNECT ON DATABASE %I FROM PUBLIC', datname)
  FROM pg_database WHERE datallowconn AND datname <> current_database() \gexec
GRANT USAGE ON SCHEMA public TO expensepilot_runtime;
REVOKE CREATE ON SCHEMA public FROM PUBLIC;
GRANT CREATE ON SCHEMA public TO expensepilot_migrator;
ALTER DEFAULT PRIVILEGES FOR ROLE expensepilot_migrator IN SCHEMA public
  GRANT SELECT, INSERT, UPDATE, DELETE ON TABLES TO expensepilot_runtime;
ALTER DEFAULT PRIVILEGES FOR ROLE expensepilot_migrator IN SCHEMA public
  GRANT USAGE, SELECT ON SEQUENCES TO expensepilot_runtime;
SQL

unset EP_RUNTIME_DB_PASSWORD EP_MIGRATION_DB_PASSWORD
