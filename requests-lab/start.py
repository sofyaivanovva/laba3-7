"""Подготовка локальных секретов и запуск учебного приложения."""
import os
from pathlib import Path
import secrets
import subprocess
import sys


def prepare_secrets(folder, database_exists):
    if database_exists and not (folder / "db-password").is_file():
        sys.exit("Сохранённая БД уже существует, но потерян пароль .secrets/db-password. "
                 "Восстанови этот файл из копии. Новый пароль не создан.")
    folder.mkdir(mode=0o700, exist_ok=True)
    for name in ("admin-password", "db-password", "vault-root-token"):
        path = folder / name
        if not path.exists():
            with path.open("x", encoding="utf-8") as file:
                file.write(secrets.token_hex(24))
        if os.name != "nt":
            # Каталог закрыт для других пользователей, файлы читаются bootstrap-контейнерами.
            path.chmod(0o644)

def main():
    root = Path(__file__).resolve().parent
    try:
        subprocess.run(["docker", "info"], check=True, capture_output=True)
        volumes = subprocess.run(
            ["docker", "volume", "ls", "--filter", "label=com.docker.compose.project=ssrpo-requests-lab",
             "--filter", "label=com.docker.compose.volume=pgdata", "-q"],
            check=True, capture_output=True, text=True,
        )
        prepare_secrets(root / ".secrets", database_exists=bool(volumes.stdout.strip()))
        network = subprocess.run(["docker", "network", "inspect", "ssrpo-events"], capture_output=True)
        if network.returncode != 0:
            subprocess.run(["docker", "network", "create", "--internal", "ssrpo-events"], check=True,
                           capture_output=True)
        subprocess.run(["docker", "compose", "up", "--build", "--force-recreate", "-d"],
                       cwd=root, check=True)
    except FileNotFoundError:
        sys.exit("Не найден Docker. Установи и запусти Docker Desktop или OrbStack.")
    except subprocess.CalledProcessError:
        sys.exit("Запуск не завершён. Проверь, запущен ли Docker, и сообщения контейнеров.")
    print("Контейнеры запускаются. Адрес приложения: http://localhost:5001")
    print("Проверка готовности: docker compose ps")


if __name__ == "__main__":
    main()
