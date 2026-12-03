"""Проверяет изменения атрибутов и правил в БД без перезапуска и повторного входа."""
import json
from pathlib import Path
import subprocess

from smoke import Client

ROOT = Path(__file__).resolve().parents[1]


def sql(statement):
    result = subprocess.run(['docker', 'compose', 'exec', '-T', 'db', 'psql', '-U', 'postgres', '-d', 'requests',
                             '-v', 'ON_ERROR_STOP=1', '-tA'], input=statement, cwd=ROOT,
                            check=True, capture_output=True, text=True)
    return result.stdout.strip()


def json_literal(value):
    return "'" + json.dumps(value, ensure_ascii=False).replace("'", "''") + "'::jsonb"


def container_state():
    container_id = subprocess.run(['docker', 'compose', 'ps', '-q', 'app'], cwd=ROOT,
                                  check=True, capture_output=True, text=True).stdout.strip()
    started = subprocess.run(['docker', 'inspect', '--format', '{{.State.StartedAt}}', container_id],
                             check=True, capture_output=True, text=True).stdout.strip()
    return container_id, started


def main():
    client = Client()
    assert client.login('worker_plumbing_central') == 200
    before = client.rows()
    assert before and all(r['work_type'] == 'plumbing' and r['district'] == 'central' for r in before)
    target = next(r for r in before if r['status'] == 'created')
    uid = client.send('/api/me')[1]['id']
    rid = target['id']
    original_user = json.loads(sql(f'SELECT row_to_json(t) FROM (SELECT work_type, attributes FROM app_users WHERE id={uid}) t;'))
    original_rule = json.loads(sql("SELECT row_to_json(t) FROM (SELECT conditions, enabled FROM access_rules WHERE name='worker_view') t;"))
    original_attributes = json.loads(sql(f'SELECT attributes FROM work_requests WHERE id={rid};'))
    process_id = sql('SELECT pg_postmaster_start_time();')
    container_id = container_state()
    try:
        sql(f"UPDATE app_users SET work_type='electrical' WHERE id={uid};")
        electrical = client.rows()
        assert electrical and all(r['work_type'] == 'electrical' and r['district'] == 'central' for r in electrical)
        assert client.send('/api/me')[1]['work_type'] == 'electrical'
        assert client.send(f'/api/requests/{rid}')[0] == 403
        assert client.send(f'/api/requests/{rid}/status', 'PATCH', {'status': 'in_progress'})[0] == 403
        sql(f"UPDATE app_users SET work_type='plumbing' WHERE id={uid};")
        assert {r['id'] for r in client.rows()} == {r['id'] for r in before}
        print('В той же сессии смена отдела переключила список с сантехники на электрику и запретила прежнюю заявку.', flush=True)

        sql("UPDATE access_rules SET enabled=FALSE WHERE name='worker_view';")
        assert client.rows() == []
        assert client.send(f'/api/requests/{rid}')[0] == 403
        assert client.send(f'/api/requests/{rid}/status', 'PATCH', {'status': 'in_progress'})[0] == 403
        sql("UPDATE access_rules SET enabled=TRUE WHERE name='worker_view';")
        assert {r['id'] for r in client.rows()} == {r['id'] for r in before}
        print('Отключение и включение правила в БД изменило права без повторного входа.', flush=True)

        conditions = original_rule['conditions'] + [
            {'left': {'subject': 'clearance'}, 'op': 'eq', 'right': {'object': 'clearance'}}
        ]
        sql(f"UPDATE access_rules SET conditions={json_literal(conditions)} WHERE name='worker_view';")
        assert client.rows() == []
        sql(f"UPDATE app_users SET attributes=attributes || '{{\"clearance\":\"local\"}}'::jsonb WHERE id={uid};")
        sql(f"UPDATE work_requests SET attributes=attributes || '{{\"clearance\":\"local\"}}'::jsonb WHERE id={rid};")
        rows = client.rows()
        assert [r['id'] for r in rows] == [rid]
        assert rows[0]['allowed_statuses'] == ['in_progress']
        sql(f"UPDATE app_users SET attributes=attributes || '{{\"clearance\":\"other\"}}'::jsonb WHERE id={uid};")
        assert client.rows() == []
        assert container_state() == container_id
        assert sql('SELECT pg_postmaster_start_time();') == process_id
        print('Новое условие по дополнительному атрибуту работает без изменения кода. Приложение и БД не перезапускались.', flush=True)
    finally:
        work_type = original_user['work_type'].replace("'", "''")
        enabled = 'TRUE' if original_rule['enabled'] else 'FALSE'
        sql(f"BEGIN; UPDATE app_users SET work_type='{work_type}', attributes={json_literal(original_user['attributes'])} WHERE id={uid}; "
            f"UPDATE access_rules SET conditions={json_literal(original_rule['conditions'])},enabled={enabled} WHERE name='worker_view'; "
            f"UPDATE work_requests SET attributes={json_literal(original_attributes)} WHERE id={rid}; COMMIT;")
    assert {r['id'] for r in client.rows()} == {r['id'] for r in before}
    print('Исходные атрибуты и правила восстановлены.', flush=True)


if __name__ == '__main__':
    main()
