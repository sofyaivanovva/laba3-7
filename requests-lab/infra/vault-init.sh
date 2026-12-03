#!/bin/sh
set -eu
export VAULT_TOKEN="$(cat /run/secrets/vault-root-token)"
vault kv put secret/requests-db username=requests password="$(cat /run/secrets/db-password)" >/dev/null
vault policy write requests-app /bootstrap/app-policy.hcl >/dev/null
vault token create -policy=requests-app -no-default-policy -ttl=24h -field=token > /runtime/app-token
# Токен читает непривилегированный пользователь приложения в локальном контейнере.
chmod 644 /runtime/app-token
echo "Секрет записан. Токен приложения создан с правом чтения одного секрета."
