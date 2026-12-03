"""Проверка ABAC через настоящие HTTP-запросы. Стенд должен быть запущен."""
import http.cookiejar
import json
import re
import urllib.error
import urllib.parse
import urllib.request

BASE = 'http://127.0.0.1:5002'


class Client:
    def __init__(self):
        self.opener = urllib.request.build_opener(urllib.request.HTTPCookieProcessor(http.cookiejar.CookieJar()))
        self.csrf = ''

    def send(self, path, method='GET', data=None, csrf=True):
        headers = {}
        if isinstance(data, dict):
            headers['Content-Type'] = 'application/json'
            data = json.dumps(data).encode()
        if csrf:
            headers['X-CSRF-Token'] = self.csrf
        request = urllib.request.Request(BASE + path, data=data, method=method, headers=headers)
        try:
            response = self.opener.open(request, timeout=10)
        except urllib.error.HTTPError as error:
            response = error
        with response:
            body = response.read().decode()
            if 'application/json' in response.headers.get('Content-Type', ''):
                body = json.loads(body)
            return response.status, body

    def login(self, username, password='demo12345'):
        status, page = self.send('/login')
        assert status == 200
        token = re.search(r'name="csrf_token" value="([^"]+)"', page).group(1)
        status, page = self.send('/login', 'POST', urllib.parse.urlencode({
            'username': username, 'password': password, 'csrf_token': token,
        }).encode())
        if status == 200:
            self.csrf = re.search(r'name="csrf-token" content="([^"]+)"', page).group(1)
        return status

    def rows(self):
        status, rows = self.send('/api/requests')
        assert status == 200, (status, rows)
        return rows


def expected(user, row):
    role, work, district = user
    if role == 'manager':
        return row['work_type'] == work
    if role == 'worker':
        return row['work_type'] == work and row['district'] == district
    return row['district'] == district and row['status'] == 'completed'


def main():
    anonymous = Client()
    assert anonymous.send('/health') == (200, {'status': 'ok'})
    assert anonymous.send('/api/requests')[0] == 401
    assert anonymous.send('/api/requests/1/status', 'PATCH', {'status': 'in_progress'})[0] == 401
    assert anonymous.send('/login', 'POST', b'username=manager_plumbing&password=demo12345', csrf=False)[0] == 403
    assert Client().login('manager_plumbing', 'wrong-password') == 401
    assert Client().login("' OR 1=1 --", 'demo12345') == 401
    print('Вход: анонимный доступ, неверный пароль, SQL-инъекция и отсутствие CSRF отклонены.')

    accounts = {
        'manager_plumbing': ('manager', 'plumbing', None),
        'manager_electrical': ('manager', 'electrical', None),
        'worker_plumbing_central': ('worker', 'plumbing', 'central'),
        'worker_plumbing_north': ('worker', 'plumbing', 'north'),
        'worker_electrical_central': ('worker', 'electrical', 'central'),
        'inspector_central': ('inspector', None, 'central'),
        'inspector_north': ('inspector', None, 'north'),
    }
    clients = {}
    for username in accounts:
        client = Client()
        assert client.login(username) == 200, username
        clients[username] = client
    all_rows = clients['manager_plumbing'].rows() + clients['manager_electrical'].rows()
    assert len(all_rows) >= 26
    denied = 0
    for username, attributes in accounts.items():
        client = clients[username]
        visible = client.rows()
        assert {r['id'] for r in visible} == {r['id'] for r in all_rows if expected(attributes, r)}, username
        for row in all_rows:
            code, _ = client.send(f"/api/requests/{row['id']}")
            assert code == (200 if expected(attributes, row) else 403), (username, row['id'], code)
            for status in ('in_progress', 'completed', 'confirmed'):
                role, work, district = attributes
                permitted = (role == 'worker' and row['work_type'] == work and row['district'] == district
                             and (row['status'], status) in (('created', 'in_progress'), ('in_progress', 'completed')))
                permitted |= role == 'inspector' and row['district'] == district and row['status'] == 'completed' and status == 'confirmed'
                if not permitted:
                    code, _ = client.send(f"/api/requests/{row['id']}/status", 'PATCH', {'status': status})
                    assert code == 403, (username, row['id'], status, code)
                    denied += 1
        for row in visible:
            role = attributes[0]
            expected_actions = []
            if role == 'worker' and row['status'] in ('created', 'in_progress'):
                expected_actions = [{'created': 'in_progress', 'in_progress': 'completed'}[row['status']]]
            if role == 'inspector':
                expected_actions = ['confirmed']
            assert row['allowed_statuses'] == expected_actions
    print(f'7 учётных записей: фильтрация и прямое чтение проверены; {denied} запрещённых изменений отклонены сервером.')

    worker = clients['worker_plumbing_central']
    row = next(r for r in worker.rows() if r['status'] == 'created')
    path = f"/api/requests/{row['id']}/status"
    assert worker.send(path, 'PATCH', {'status': 'in_progress'}, csrf=False)[0] == 403
    assert worker.send(path, 'PATCH', {'status': 'in_progress', 'role': 'manager'})[0] == 400
    for status in ('in_progress', 'completed'):
        code, updated = worker.send(path, 'PATCH', {'status': status})
        assert code == 200 and updated['status'] == status
    assert worker.send(path, 'PATCH', {'status': 'confirmed'})[0] == 403
    inspector = clients['inspector_central']
    assert any(r['id'] == row['id'] for r in inspector.rows())
    code, updated = inspector.send(path, 'PATCH', {'status': 'confirmed'})
    assert code == 200 and updated['status'] == 'confirmed'
    assert all(r['id'] != row['id'] for r in inspector.rows())
    assert inspector.send(path, 'PATCH', {'status': 'confirmed'})[0] == 403
    assert clients['manager_plumbing'].send(f"/api/requests/{row['id']}")[1]['status'] == 'confirmed'
    assert clients['manager_plumbing'].send('/api/requests/999999')[0] == 404
    assert worker.send('/logout', 'POST', b'', csrf=False)[0] == 403
    assert worker.send('/logout', 'POST', b'')[0] == 200
    assert worker.send('/api/requests')[0] == 401
    print('Полный цикл исполнителя и проверяющего, запрет самоподтверждения и выход проверены.')
    print(f"Тестовая заявка №{row['id']} оставлена подтверждённой. Повторный тест использует другую созданную заявку.")


if __name__ == '__main__':
    main()
