import csv
import json
import subprocess

from pathlib import Path
from datetime import datetime
from decimal import Decimal
from collections import Counter


ROOT = Path(__file__).resolve().parents[1]
DATA_DIR = ROOT / "исходные данные"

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
        return Decimal(str(value))

    if field in DATE_FIELDS:

        value = str(value)

        if "/" in value:
            return datetime.strptime(
                value, "%m/%d/%Y"
            ).date().isoformat()

        return value

    return str(value)


def main():

    expected = {}
    actual = {}

    source_duplicates = 0
    database_duplicates = 0
    invalid_row_ids = 0

    row_id = 0

    for filename in FILES:

        path = DATA_DIR / filename

        with path.open(
            encoding="utf-8-sig",
            newline=""
        ) as source:

            reader = csv.DictReader(source)

            assert len(reader.fieldnames) == 50

            count = 0

            for row in reader:

                row_id += 1
                count += 1

                key = (filename, int(row["id"]))

                if key in expected:
                    source_duplicates += 1

                expected[key] = (row_id, row)

            assert count == 1000

    output = subprocess.check_output(
        [
            "docker", "compose", "exec", "-T",
            "postgres", "psql",
            "-U", "postgres",
            "-d", "bigdata",
            "-v", "ON_ERROR_STOP=1",
            "-At",
            "-c",
            """
            SELECT row_to_json(m)
            FROM public.mock_data m
            ORDER BY row_id;
            """
        ],
        cwd=ROOT,
        text=True
    )

    for line in output.splitlines():

        if not line.strip():
            continue

        row = json.loads(
            line,
            parse_float=Decimal
        )

        key = (
            row["source_file"],
            int(row["id"])
        )

        if key in actual:
            database_duplicates += 1

        actual[key] = row

    missing = expected.keys() - actual.keys()
    extra = actual.keys() - expected.keys()

    differences = Counter()

    mismatched_rows = 0
    checked_fields = 0

    for key in expected.keys() & actual.keys():

        expected_id, original_row = expected[key]

        if int(actual[key]["row_id"]) != expected_id:
            invalid_row_ids += 1

        row_mismatch = False

        for field in original_row:

            original = normalize(
                field,
                original_row[field]
            )

            restored = normalize(
                field,
                actual[key][field]
            )

            checked_fields += 1

            if original != restored:

                differences[field] += 1
                row_mismatch = True

                if sum(differences.values()) <= 10:
                    print(
                        "MISMATCH:",
                        key,
                        field,
                        repr(original),
                        repr(restored)
                    )

        if row_mismatch:
            mismatched_rows += 1

    print("\n=== FULL DATA VALIDATION ===")

    print("Source files:", len(FILES))
    print("Expected rows:", len(expected))
    print("Actual rows:", len(actual))
    print("Checked attributes:", checked_fields)
    print("Missing rows:", len(missing))
    print("Extra rows:", len(extra))
    print("Source duplicates:", source_duplicates)
    print("Database duplicates:", database_duplicates)
    print("Invalid row IDs:", invalid_row_ids)
    print("Mismatched rows:", mismatched_rows)
    print("Mismatched attributes:", sum(differences.values()))

    if differences:
        print("Differences by field:", dict(differences))

    assert len(expected) == 10000
    assert len(actual) == 10000
    assert checked_fields == 500000
    assert not missing
    assert not extra
    assert source_duplicates == 0
    assert database_duplicates == 0
    assert invalid_row_ids == 0
    assert mismatched_rows == 0

    print("=== ALL DATA VALIDATION CHECKS PASSED ===")


if __name__ == "__main__":
    main()
