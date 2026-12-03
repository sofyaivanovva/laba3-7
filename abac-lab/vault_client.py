import json
import os
from pathlib import Path
from urllib.error import HTTPError, URLError
from urllib.request import HTTPRedirectHandler, Request, build_opener


class NoRedirect(HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        # Токен нельзя пересылать на адрес из перенаправления.
        return None


def read_database_secret(address, token):
    if not token.strip():
        raise RuntimeError("Не указан токен Vault")
    request = Request(address.rstrip("/") + "/v1/secret/data/requests-db",
                      headers={"X-Vault-Token": token, "Accept": "application/json"})
    try:
        with build_opener(NoRedirect).open(request, timeout=5) as response:
            secret = json.load(response)["data"]["data"]
        if not all(isinstance(secret.get(key), str) and secret[key].strip()
                   for key in ("username", "password")):
            raise ValueError("Отсутствуют поля секрета")
        return {"username": secret["username"], "password": secret["password"]}
    except HTTPError as error:
        raise RuntimeError(f"Vault отказал в чтении секрета: HTTP {error.code}") from None
    except (URLError, TimeoutError, OSError):
        raise RuntimeError("Vault недоступен. Проверь запуск контейнеров.") from None
    except (ValueError, KeyError, TypeError, AttributeError):
        raise RuntimeError("В Vault нет корректного секрета requests-db") from None


def database_config():
    token_file = Path(os.getenv("VAULT_TOKEN_FILE", "/run/vault/app-token"))
    try:
        token = token_file.read_text().strip()
    except OSError:
        raise RuntimeError("Не найден файл токена Vault. Запусти инициализацию.") from None
    secret = read_database_secret(os.getenv("VAULT_ADDR", "http://vault:8200"), token)
    return {"host": os.getenv("DB_HOST", "db"), "port": int(os.getenv("DB_PORT", "5432")),
            "dbname": os.getenv("DB_NAME", "requests"),
            "user": secret["username"], "password": secret["password"]}
