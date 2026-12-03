"""Проверка запущенного приложения: python tests/smoke.py."""
import json
from urllib.error import HTTPError
from urllib.request import Request, urlopen


def call(method, path, data=None):
    body = None if data is None else json.dumps(data).encode()
    request = Request("http://127.0.0.1:5001" + path, data=body, method=method,
                      headers={"Content-Type": "application/json"})
    try:
        with urlopen(request, timeout=10) as response:
            return response.status, json.load(response)
    except HTTPError as error:
        return error.code, json.load(error)


def main():
    code, health = call("GET", "/health")
    assert code == 200 and health == {"status": "ok"}, (code, health)
    code, _ = call("POST", "/api/requests", {"title": " ", "work_type": "plumbing", "district": "north"})
    assert code == 400
    title = "Тест: '); DROP TABLE work_requests; --"
    code, created = call("POST", "/api/requests", {"title": title, "work_type": "electrical", "district": "north"})
    assert code == 201 and created["title"] == title and created["status"] == "created"
    request_id = created["id"]
    code, _ = call("PATCH", f"/api/requests/{request_id}/status", {"status": "confirmed"})
    assert code == 409, "Нельзя пропускать этапы"
    for status in ("in_progress", "completed", "confirmed"):
        code, changed = call("PATCH", f"/api/requests/{request_id}/status", {"status": status})
        assert code == 200 and changed["status"] == status
    code, _ = call("PATCH", "/api/requests/999999999/status", {"status": "in_progress"})
    assert code == 404
    code, rows = call("GET", "/api/requests")
    assert code == 200 and any(row["id"] == request_id and row["title"] == title for row in rows)
    print(f"Проверки API пройдены. Тестовая заявка №{request_id} оставлена для просмотра.")


if __name__ == "__main__":
    main()
