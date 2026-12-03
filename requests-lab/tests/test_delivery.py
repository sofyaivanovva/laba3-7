"""Интеграционная проверка №4. Обе папки проектов должны находиться рядом."""
import importlib.util
import json
from pathlib import Path
import subprocess
import time
from urllib.error import URLError
from uuid import uuid4

from smoke import call

ROOT = Path(__file__).resolve().parents[1]
PEER = ROOT.parent / 'abac-lab'


def compose(root, *args):
    return subprocess.run(['docker', 'compose', *args], cwd=root, check=True,
                          capture_output=True, text=True).stdout.strip()


def wait_for(check, label):
    deadline = time.monotonic() + 90
    while time.monotonic() < deadline:
        try:
            result = check()
            if result:
                return result
        except (subprocess.CalledProcessError, URLError):
            pass
        time.sleep(1)
    raise AssertionError('Не выполнено: ' + label)


def sql(root, statement):
    return compose(root, 'exec', '-T', 'db', 'psql', '-U', 'postgres', '-d', 'requests', '-tAc', statement)


def new_request(title):
    code, row = call('POST', '/api/requests', {'title': title, 'work_type': 'plumbing', 'district': 'central'})
    assert code == 201, (code, row)
    return row['id']


def copies(request_id):
    code, rows = manager.send('/api/requests')
    assert code == 200
    return [r for r in rows if r.get('source_request_id') == request_id]


def queue_count(queue):
    script = f'from messaging import rabbit_connection; c=rabbit_connection(); print(c.channel().queue_declare(queue={queue!r},passive=True).method.message_count); c.close()'
    return int(compose(ROOT, 'exec', '-T', 'publisher', 'python', '-c', script))


def republish(request_id):
    script = '''import json, pika, psycopg
from messaging import rabbit_connection, QUEUE
from vault_client import database_config
with psycopg.connect(**database_config()) as db:
    event = db.execute("SELECT payload FROM request_outbox WHERE (payload->>'request_id')::bigint = %s", (int(__import__('sys').argv[1]),)).fetchone()[0]
with rabbit_connection() as c:
    ch = c.channel(); ch.confirm_delivery()
    ch.basic_publish(exchange='',routing_key=QUEUE,body=json.dumps(event).encode(),mandatory=True,properties=pika.BasicProperties(delivery_mode=2))
'''
    compose(ROOT, 'exec', '-T', 'publisher', 'python', '-c', script, str(request_id))


def main():
    global manager
    spec = importlib.util.spec_from_file_location('peer_smoke', PEER / 'tests/smoke.py')
    peer_smoke = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(peer_smoke)
    manager = peer_smoke.Client()
    assert manager.login('manager_plumbing') == 200
    worker = peer_smoke.Client()
    assert worker.login('worker_plumbing_central') == 200
    other = peer_smoke.Client()
    assert other.login('worker_plumbing_north') == 200
    suffix = uuid4().hex[:8]
    try:
        compose(PEER, 'stop', 'consumer')
        first = new_request('Проверка очереди ' + suffix)
        wait_for(lambda: sql(ROOT, f"SELECT count(*) FROM request_outbox WHERE (payload->>'request_id')::bigint = {first} AND published_at IS NOT NULL") == '1', 'публикация при выключенном получателе')
        assert not copies(first)
        wait_for(lambda: queue_count('work-requests.created') >= 1, 'сообщение находится в очереди')
        compose(ROOT, 'restart', 'rabbitmq')
        wait_for(lambda: queue_count('work-requests.created') >= 1, 'сообщение сохранилось после перезапуска RabbitMQ')
        compose(PEER, 'start', 'consumer')
        imported = wait_for(lambda: copies(first), 'доставка после включения получателя')
        assert len(imported) == 1 and imported[0]['status'] == 'created'
        target_id = imported[0]['id']
        assert worker.send(f'/api/requests/{target_id}')[0] == 200
        assert other.send(f'/api/requests/{target_id}')[0] == 403
        assert worker.send(f'/api/requests/{target_id}/status', 'PATCH', {'status': 'in_progress'})[0] == 200
        republish(first)
        wait_for(lambda: queue_count('work-requests.created') == 0, 'обработка повтора')
        time.sleep(1)
        rows = copies(first)
        assert len(rows) == 1 and rows[0]['status'] == 'in_progress'
        print('Очередь сохранила заявку без получателя и после перезапуска RabbitMQ. Повтор не создал дубль и не сбросил статус.', flush=True)

        before = queue_count('work-requests.invalid')
        compose(ROOT, 'exec', '-T', 'publisher', 'python', '-c', "from messaging import rabbit_connection,QUEUE; c=rabbit_connection(); ch=c.channel(); ch.confirm_delivery(); ch.basic_publish(exchange='',routing_key=QUEUE,body=b'not-json',mandatory=True); c.close()")
        wait_for(lambda: queue_count('work-requests.invalid') == before + 1, 'некорректное сообщение в очереди ошибок')

        compose(ROOT, 'stop', 'rabbitmq')
        second = new_request('Проверка недоступного брокера ' + suffix)
        assert sql(ROOT, f"SELECT count(*) FROM request_outbox WHERE (payload->>'request_id')::bigint = {second} AND published_at IS NULL") == '1'
        assert not copies(second)
        compose(ROOT, 'start', 'rabbitmq')
        recovered = wait_for(lambda: copies(second), 'outbox отправлен после восстановления брокера')
        assert len(recovered) == 1 and recovered[0]['status'] == 'created'
        wait_for(lambda: sql(ROOT, f"SELECT count(*) FROM request_outbox WHERE (payload->>'request_id')::bigint = {second} AND published_at IS NOT NULL") == '1', 'подтверждение outbox')
        print('При выключенном брокере HTTP вернул 201; событие сохранилось в БД и доставилось после запуска. Некорректное сообщение изолировано.', flush=True)
        print(f'ABAC проверен для импортированной заявки. Тестовые исходные номера: {first}, {second}. Данные оставлены в БД.', flush=True)
    finally:
        compose(ROOT, 'start', 'rabbitmq')
        compose(PEER, 'start', 'consumer')


if __name__ == '__main__':
    main()
