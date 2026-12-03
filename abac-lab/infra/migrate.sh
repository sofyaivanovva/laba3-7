#!/bin/sh
set -eu
export FLYWAY_PASSWORD="$(cat /run/secrets/db-password)"
exec /flyway/flyway migrate
