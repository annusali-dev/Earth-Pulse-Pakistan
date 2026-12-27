"""Creates the RabbitMQ exchanges, queues and bindings. Safe to run repeatedly."""
import pika

from app.config.settings import settings

EXCHANGE = "earthpulse.exchange"
QUEUE = "earthpulse.processing.queue"
RETRY_QUEUE = "earthpulse.retry.queue"
DLX = "earthpulse.dlx"
DLQ = "earthpulse.dlq"
SOURCES = ("firms", "usgs", "gdacs", "openweather", "csv")


def connect() -> pika.BlockingConnection:
    credentials = pika.PlainCredentials(settings.rabbitmq_user, settings.rabbitmq_password)
    return pika.BlockingConnection(pika.ConnectionParameters(
        host=settings.rabbitmq_host, port=settings.rabbitmq_port, credentials=credentials, heartbeat=600))


def declare(channel) -> None:
    channel.exchange_declare(EXCHANGE, exchange_type="topic", durable=True)
    channel.exchange_declare(DLX, exchange_type="fanout", durable=True)

    channel.queue_declare(DLQ, durable=True)
    channel.queue_bind(DLQ, DLX)

    # The delivery limit stops a batch that keeps crashing workers.
    channel.queue_declare(QUEUE, durable=True, arguments={
        "x-queue-type": "quorum",
        "x-delivery-limit": 10,
        "x-dead-letter-exchange": DLX,
    })
    for source in SOURCES:
        channel.queue_bind(QUEUE, EXCHANGE, routing_key=f"earthpulse.source.{source}")

    # Failed messages wait here, then expire back into the main queue.
    channel.queue_declare(RETRY_QUEUE, durable=True, arguments={
        "x-message-ttl": settings.retry_delay_seconds * 1000,
        "x-dead-letter-exchange": "",
        "x-dead-letter-routing-key": QUEUE,
    })


if __name__ == "__main__":
    connection = connect()
    declare(connection.channel())
    connection.close()
    print("RabbitMQ topology ready")
