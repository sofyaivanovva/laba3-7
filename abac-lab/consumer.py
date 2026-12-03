"""Получает новые заявки и подтверждает сообщение только после commit."""
import logging
import time

import pika
import psycopg

from messaging import QUEUE, declare_queues, parse_event, rabbit_connection
from vault_client import database_config

log = logging.getLogger(__name__)


def save_event(db, event):
    with db.transaction():
        db.execute("INSERT INTO work_requests (title, work_type, district, source_event_id, source_request_id) "
                   "VALUES (%s, %s, %s, %s, %s) ON CONFLICT (source_event_id) DO NOTHING",
                   (event["title"], event["work_type"], event["district"],
                    event["event_id"], event["request_id"]))


def main():
    logging.basicConfig(level=logging.WARNING)
    settings = database_config()
    while True:
        try:
            with psycopg.connect(**settings, connect_timeout=5) as db:
                with rabbit_connection() as connection:
                    channel = connection.channel()
                    declare_queues(channel)
                    channel.basic_qos(prefetch_count=1)

                    def receive(ch, method, _properties, body):
                        try:
                            event = parse_event(body)
                        except ValueError:
                            log.warning("Некорректное сообщение направлено в очередь ошибок")
                            ch.basic_reject(delivery_tag=method.delivery_tag, requeue=False)
                            return
                        save_event(db, event)
                        ch.basic_ack(delivery_tag=method.delivery_tag)

                    channel.basic_consume(queue=QUEUE, on_message_callback=receive, auto_ack=False)
                    channel.start_consuming()
        except (pika.exceptions.AMQPError, psycopg.Error, OSError):
            log.warning("Получение недоступно; неподтверждённые сообщения будут обработаны повторно")
            time.sleep(3)


if __name__ == "__main__":
    main()
