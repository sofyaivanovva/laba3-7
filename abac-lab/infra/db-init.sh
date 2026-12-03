#!/bin/sh
set -eu
psql --username "$POSTGRES_USER" --dbname postgres \
  --set=ON_ERROR_STOP=1 --set=app_password="$(cat /run/secrets/db-password)" \
  --file=/bootstrap/db-user.sql
