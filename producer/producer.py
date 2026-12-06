import csv
import json
import os
import time

from pathlib import Path
from datetime import datetime
from decimal import Decimal
from kafka import KafkaProducer


DATA_DIR = Path(os.getenv("DATA_DIR", "/data"))

BOOTSTRAP_SERVERS = os.getenv(
    "KAFKA_BOOTSTRAP_SERVERS",
    "kafka:29092"
)

TOPIC = os.getenv(
    "KAFKA_TOPIC",
    "pet-sales"
)

BATCH_SIZE = int(os.getenv("BATCH_SIZE", "100"))
BATCH_DELAY = float(os.getenv("BATCH_DELAY", "0.1"))

MAX_ROWS = int(os.getenv("MAX_ROWS", "0"))

FILES = [
    "MOCK_DATA.csv",
    *[f"MOCK_DATA ({i}).csv" for i in range(1, 10)]
]

INTEGER_FIELDS = {
    "id",
    "customer_age",
    "product_quantity",
    "sale_customer_id",
    "sale_seller_id",
    "sale_product_id",
    "sale_quantity",
    "product_reviews",
}

DECIMAL_FIELDS = {
    "product_price",
    "sale_total_price",
    "product_weight",
    "product_rating",
}

DATE_FIELDS = {
    "sale_date",
    "product_release_date",
    "product_expiry_date",
}


def normalize(field, value):

    if value is None or value == "":
        return None

    if field in INTEGER_FIELDS:
        return int(value)

    if field in DECIMAL_FIELDS:

        number = Decimal(value)

        scale = (
            Decimal("0.01")
            if field in {
                "product_price",
                "sale_total_price"
            }
            else Decimal("0.000001")
        )

        if number != number.quantize(scale):
            raise ValueError(
                f"Precision loss: {field}={value}"
            )

        return float(number)

    if field in DATE_FIELDS:
        return datetime.strptime(
            value,
            "%m/%d/%Y"
        ).date().isoformat()

    return value


def read_rows():

    row_id = 0

    for filename in FILES:

        path = DATA_DIR / filename

        with path.open(
            encoding="utf-8-sig",
            newline=""
        ) as source:

            reader = csv.DictReader(source)

            assert len(reader.fieldnames) == 50

            for original in reader:

                row_id += 1

                row = {
                    field: normalize(field, value)
                    for field, value in original.items()
                }

                row["row_id"] = row_id
                row["source_file"] = filename

                yield row


def main():

    producer = KafkaProducer(
        bootstrap_servers=BOOTSTRAP_SERVERS,
        acks="all",
        retries=5,
        max_in_flight_requests_per_connection=1,
        value_serializer=lambda value: json.dumps(
            value,
            ensure_ascii=False
        ).encode("utf-8"),
        key_serializer=lambda value: str(
            value
        ).encode("utf-8")
    )

    sent = 0
    total_quantity = 0
    total_revenue = Decimal("0")
    futures = []

    print("=== KAFKA PRODUCER STARTED ===")
    print("Bootstrap servers:", BOOTSTRAP_SERVERS)
    print("Topic:", TOPIC)

    try:

        for row in read_rows():

            future = producer.send(
                TOPIC,
                key=row["row_id"],
                value=row
            )

            futures.append(future)

            sent += 1

            total_quantity += row["sale_quantity"]

            total_revenue += Decimal(
                str(row["sale_total_price"])
            )

            if len(futures) >= BATCH_SIZE:

                for item in futures:
                    item.get(timeout=60)

                futures.clear()

                print(f"Confirmed messages: {sent}")

                time.sleep(BATCH_DELAY)

            if MAX_ROWS > 0 and sent >= MAX_ROWS:
                break

        for item in futures:
            item.get(timeout=60)

        producer.flush()

        if MAX_ROWS == 0:

            assert sent == 10000
            assert total_quantity == 54623
            assert total_revenue == Decimal("2529852.12")

        print("\n=== PRODUCER COMPLETED ===")
        print("Messages sent:", sent)
        print("Total quantity:", total_quantity)
        print("Total revenue:", total_revenue)

    finally:
        producer.close()


if __name__ == "__main__":
    main()
