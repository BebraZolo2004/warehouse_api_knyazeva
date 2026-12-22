
import json
import os
import time

import redis


redis_client = redis.Redis.from_url(
    os.getenv("REDIS_URL", "redis://redis:6379/0"),
    decode_responses=True
)

STREAM_NAME = "warehouse:events:stream"
GROUP_NAME = "warehouse-notifiers"
CONSUMER_NAME = "notifier-1"


def listen_for_events():
    while True:
        try:
            try:
                redis_client.xgroup_create(
                    STREAM_NAME,
                    GROUP_NAME,
                    id="0",
                    mkstream=True
                )
            except redis.ResponseError as error:
                if "BUSYGROUP" not in str(error):
                    raise

            print(
                "Notifier подписан на Redis Stream",
                flush=True
            )

            while True:
                messages = redis_client.xreadgroup(
                    GROUP_NAME,
                    CONSUMER_NAME,
                    {STREAM_NAME: ">"},
                    count=10,
                    block=5000
                )

                for stream, entries in messages:
                    for message_id, fields in entries:
                        event = json.loads(fields["data"])

                        print(
                            f"Получено событие: "
                            f"тип={event['type']}, "
                            f"товар ID={event['product_id']}, "
                            f"метка={event.get('tag') or ''}",
                            flush=True
                        )

                        redis_client.xack(
                            STREAM_NAME,
                            GROUP_NAME,
                            message_id
                        )

        except (redis.RedisError, json.JSONDecodeError) as error:
            print(f"Ошибка Notifier: {error}", flush=True)
            time.sleep(3)


if __name__ == "__main__":
    listen_for_events()
