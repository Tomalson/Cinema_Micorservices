import json
import time

import pika

RABBITMQ_HOST = "rabbitmq"
QUEUE_NAME = "ticket_notifications"


def handle_message(ch: pika.adapters.blocking_connection.BlockingChannel, method, properties, body: bytes) -> None:
    try:
        payload = json.loads(body.decode("utf-8"))
        booking_id = payload.get("booking_id")
        print(f"WYSYŁAM MAILA: Bilet {booking_id} został zarezerwowany!")
        ch.basic_ack(delivery_tag=method.delivery_tag)
    except json.JSONDecodeError:
        print("Nieprawidlowy format wiadomosci")
        ch.basic_nack(delivery_tag=method.delivery_tag, requeue=False)


def consume_notifications() -> None:
    while True:
        connection = None
        try:
            connection = pika.BlockingConnection(
                pika.ConnectionParameters(host=RABBITMQ_HOST)
            )
            channel = connection.channel()
            channel.queue_declare(queue=QUEUE_NAME, durable=True)
            channel.basic_qos(prefetch_count=1)
            channel.basic_consume(queue=QUEUE_NAME, on_message_callback=handle_message)
            print("Notification Service nasluchuje kolejki ticket_notifications...")
            channel.start_consuming()
        except pika.exceptions.AMQPError as exc:
            print(f"Blad polaczenia z RabbitMQ: {exc}. Ponawiam za 5s...")
            time.sleep(5)
        finally:
            if connection is not None and connection.is_open:
                connection.close()


if __name__ == "__main__":
    consume_notifications()
