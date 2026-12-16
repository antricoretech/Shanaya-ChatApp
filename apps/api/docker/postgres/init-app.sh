#!/usr/bin/env bash
set -euo pipefail
# The application role is distinct from the image's bootstrap superuser.
psql --set ON_ERROR_STOP=1 --username "$POSTGRES_USER" --dbname postgres <<'SQL'
\getenv app_user SHANAYA_DB_USER
\getenv app_database SHANAYA_DB_NAME
\getenv app_password SHANAYA_DB_PASSWORD
CREATE ROLE :"app_user" LOGIN NOSUPERUSER NOCREATEDB NOCREATEROLE NOREPLICATION PASSWORD :'app_password';
CREATE DATABASE :"app_database" OWNER :"app_user";
\c :"app_database"
GRANT ALL ON SCHEMA public TO :"app_user";
ALTER DEFAULT PRIVILEGES IN SCHEMA public GRANT ALL ON TABLES TO :"app_user";
ALTER DEFAULT PRIVILEGES IN SCHEMA public GRANT ALL ON SEQUENCES TO :"app_user";
CREATE EXTENSION IF NOT EXISTS vector;
SQL
