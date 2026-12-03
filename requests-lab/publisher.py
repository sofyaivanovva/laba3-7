"""Отправляет сохранённые события. Недоступность брокера не блокирует HTTP."""
import json
import logging
import time

import pika
import psycopg
from psycopg.rows import dict_row

from messaging import QUEUE, declare_queues, rabbit_connection
from vault_client import database_config

log = logging.getLogger(__name__)


def publish_one(db, channel):
    with db.transaction():
        row = db.execute("SELECT event_id, payload FROM request_outbox WHERE published_at IS NULL "
                         "ORDER BY created_at, event_id LIMIT 1 FOR UPDATE SKIP LOCKED").fetchone()
        if row is None:
            return False
        channel.basic_publish(exchange="", routing_key=QUEUE,
                              body=json.dumps(row["payload"], ensure_ascii=False).encode(),
                              properties=pika.BasicProperties(delivery_mode=2, content_type="application/json",
                                                              message_id=str(row["event_id"])), mandatory=True)
        db.execute("UPDATE request_outbox SET published_at = CURRENT_TIMESTAMP WHERE event_id = %s",
                   (row["event_id"],))
    return True


def main():
    logging.basicConfig(level=logging.WARNING)
    settings = database_config()
    while True:
        try:
            with psycopg.connect(**settings, row_factory=dict_row, connect_timeout=5) as db:
                with rabbit_connection() as connection:
                    channel = connection.channel()
                    declare_queues(channel)
                    channel.confirm_delivery()
                    while True:
                        sent = publish_one(db, channel)
                        connection.process_data_events(time_limit=0)
                        if not sent:
                            time.sleep(1)
        except (pika.exceptions.AMQPError, psycopg.Error, OSError):
            log.warning("Отправка недоступна; сохранённые события будут отправлены повторно")
            time.sleep(3)


if __name__ == "__main__":
    main()
