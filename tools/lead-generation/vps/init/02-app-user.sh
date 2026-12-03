#!/bin/bash
# Runs once, after 01-leads.sql. Creates the least-privilege user that n8n and
# NocoDB use: it can read and write rows, but cannot drop tables or change the schema.
set -euo pipefail

psql -v ON_ERROR_STOP=1 \
     -v app_user="$LEADS_APP_USER" -v app_password="$LEADS_APP_PASSWORD" \
     --username "$POSTGRES_USER" --dbname "$POSTGRES_DB" <<'SQL'
CREATE ROLE :"app_user" LOGIN PASSWORD :'app_password';
GRANT CONNECT ON DATABASE leads TO :"app_user";
GRANT USAGE ON SCHEMA public TO :"app_user";
GRANT SELECT, INSERT, UPDATE, DELETE ON ALL TABLES IN SCHEMA public TO :"app_user";
ALTER DEFAULT PRIVILEGES IN SCHEMA public
    GRANT SELECT, INSERT, UPDATE, DELETE ON TABLES TO :"app_user";
SQL
echo "App user $LEADS_APP_USER created"
