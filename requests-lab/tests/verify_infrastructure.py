"""Проверка реальных Flyway, PostgreSQL и Vault после python start.py."""
from pathlib import Path
import subprocess


ROOT = Path(__file__).resolve().parents[1]


def compose(*arguments, check=True):
    return subprocess.run(["docker", "compose", *arguments], cwd=ROOT, check=check,
                          capture_output=True, text=True)


def sql(statement):
    return compose("exec", "-T", "db", "psql", "-U", "postgres", "-d", "requests",
                   "-tAc", statement).stdout.strip()


def main():
    versions = sql("SELECT version FROM flyway_schema_history WHERE success ORDER BY installed_rank").splitlines()
    assert versions == ["1", "2", "3"], f"Ожидались три успешные миграции, получено: {versions}"
    count = sql("SELECT count(*) FROM work_requests")
    compose("run", "--rm", "migrate")
    assert sql("SELECT count(*) FROM work_requests") == count, "Повтор миграций изменил данные"
    assert sql("SELECT count(*) FROM flyway_schema_history WHERE success") == "3"
    print("Flyway: версии 1, 2 и 3 успешны, повторный запуск не дублирует данные.")

    policy_check = """
import json, os
from pathlib import Path
from urllib.error import HTTPError
from urllib.request import Request, urlopen
from vault_client import database_config

config = database_config()
assert config['user'] == 'requests' and config['password']
token = Path(os.environ['VAULT_TOKEN_FILE']).read_text().strip()
url = os.environ['VAULT_ADDR'] + '/v1/secret/data/forbidden-test'
for method in ('GET', 'POST'):
    body = json.dumps({'data': {'test': 'permission-check'}}).encode() if method == 'POST' else None
    request = Request(url, method=method, data=body, headers={'X-Vault-Token': token, 'Content-Type': 'application/json'})
    try:
        urlopen(request, timeout=5)
    except HTTPError as error:
        assert error.code == 403, 'Ожидался запрет доступа'
    else:
        raise AssertionError('Токен приложения имеет лишние права')
print('Vault: секрет прочитан, чтение других путей и запись запрещены.')
"""
    result = compose("exec", "-T", "app", "python", "-c", policy_check)
    print(result.stdout.strip())
    result = compose("run", "--rm", "--no-deps", "-e", "VAULT_ADDR=http://127.0.0.1:1",
                     "app", "python", "-c", "from app import create_app; create_app()", check=False)
    assert result.returncode != 0 and "Vault недоступен" in result.stderr
    print("Без доступного Vault новое приложение не запускается. Пароль-заглушка не используется.")


if __name__ == "__main__":
    main()
