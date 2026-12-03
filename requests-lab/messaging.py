"""Формат события и подключение к общей очереди заявок."""
import json
import os
from uuid import UUID, uuid4

QUEUE = "work-requests.created"
ERROR_QUEUE = "work-requests.invalid"


def make_event(row):
    return {"version": 1, "type": "request.created", "event_id": str(uuid4()),
            "request_id": row["id"], "title": row["title"],
            "work_type": row["work_type"], "district": row["district"]}


def parse_event(body):
    if not isinstance(body, bytes) or len(body) > 16384:
        raise ValueError("Неверный размер сообщения")
    try:
        event = json.loads(body)
        if not isinstance(event, dict) or set(event) != {
            "version", "type", "event_id", "request_id", "title", "work_type", "district"
        }:
            raise ValueError("Неверный набор полей")
        if type(event["version"]) is not int or event["version"] != 1 or event["type"] != "request.created":
            raise ValueError("Неизвестная версия события")
        if not isinstance(event["event_id"], str) or str(UUID(event["event_id"])) != event["event_id"]:
            raise ValueError("Неверный идентификатор события")
        if type(event["request_id"]) is not int or not 0 < event["request_id"] < 2**63:
            raise ValueError("Неверный номер заявки")
        if not isinstance(event["title"], str) or not 1 <= len(event["title"].strip()) <= 120 or len(event["title"]) > 120:
            raise ValueError("Неверное название")
        if event["work_type"] not in ("plumbing", "electrical") or event["district"] not in ("central", "north", "south"):
            raise ValueError("Неверный вид работ или район")
    except (UnicodeDecodeError, json.JSONDecodeError, TypeError, AttributeError) as error:
        raise ValueError("Некорректное сообщение") from error
    return event


def rabbit_connection():
    import pika
    credentials = pika.PlainCredentials(os.environ["RABBITMQ_USER"], os.environ["RABBITMQ_PASSWORD"])
    return pika.BlockingConnection(pika.ConnectionParameters(
        host=os.environ.get("RABBITMQ_HOST", "requests-broker"), credentials=credentials,
        heartbeat=30, socket_timeout=5, blocked_connection_timeout=10,
        connection_attempts=1,
    ))


def declare_queues(channel):
    channel.exchange_declare(exchange="work-requests.errors", exchange_type="direct", durable=True)
    channel.queue_declare(queue=ERROR_QUEUE, durable=True)
    channel.queue_bind(queue=ERROR_QUEUE, exchange="work-requests.errors", routing_key=QUEUE)
    channel.queue_declare(queue=QUEUE, durable=True,
                          arguments={"x-dead-letter-exchange": "work-requests.errors"})
