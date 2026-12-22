
import json
import os
import time

import redis


redis_client = redis.Redis.from_url(
    os.getenv("REDIS_URL", "redis://redis:6379/0"),
    decode_responses=True
)


def listen_for_events():
    while True:
        try:
            pubsub = redis_client.pubsub()
            pubsub.subscribe("warehouse:events")

            print("Notifier подписан на warehouse:events", flush=True)

            for message in pubsub.listen():
                if message["type"] != "message":
                    continue

                event = json.loads(message["data"])

                print(
                    f"Получено событие: "
                    f"тип={event['type']}, "
                    f"товар ID={event['product_id']}",
                    flush=True
                )

        except (redis.RedisError, json.JSONDecodeError) as error:
            print(f"Ошибка Notifier: {error}", flush=True)
            time.sleep(3)


if __name__ == "__main__":
    listen_for_events()
