import subprocess
import json
import math

from pathlib import Path
from decimal import Decimal


ROOT = Path(__file__).resolve().parents[1]

EXPECTED = {
    "mart_product_sales": {
        "product_statistics": 10000,
        "top10_products": 10,
        "revenue_by_category": 3,
        "statistics_by_product_name": 3,
    },
    "mart_customer_sales": {
        "customer_average_check": 10000,
        "top10_customers": 10,
        "customers_by_country": 204,
    },
    "mart_time_sales": {
        "monthly_trends": 12,
        "yearly_trends": 1,
    },
    "mart_store_sales": {
        "store_average_check": 10000,
        "top5_stores": 5,
        "sales_by_country": 200,
        "sales_by_city": 9852,
    },
    "mart_supplier_sales": {
        "supplier_average_price": 10000,
        "top5_suppliers": 5,
        "sales_by_country": 203,
    },
    "mart_product_quality": {
        "highest_rating": 10,
        "lowest_rating": 10,
        "most_reviews": 10,
        "rating_sales_correlation": 1,
    }
}


def query(sql):

    output = subprocess.check_output(
        [
            "docker", "compose", "exec", "-T",
            "postgres", "psql",
            "-U", "postgres",
            "-d", "bigdata",
            "-v", "ON_ERROR_STOP=1",
            "-At",
            "-c", sql
        ],
        cwd=ROOT,
        text=True
    )

    return [
        json.loads(line, parse_float=Decimal)
        for line in output.splitlines()
        if line.strip()
    ]


def main():

    print("=== VALIDATING DATA MARTS ===")

    views = query("""
        SELECT row_to_json(t)
        FROM (
            SELECT table_name
            FROM information_schema.views
            WHERE table_schema = 'analytics'
        ) t
    """)

    assert {
        row["table_name"] for row in views
    } == set(EXPECTED)

    total_rows = 0

    for table, expected in EXPECTED.items():

        rows = query(f"""
            SELECT row_to_json(t)
            FROM (
                SELECT report_type, COUNT(*) AS rows_count
                FROM analytics.{table}
                GROUP BY report_type
            ) t
        """)

        actual = {
            row["report_type"]: row["rows_count"]
            for row in rows
        }

        assert actual == expected, (
            table, expected, actual
        )

        count = sum(actual.values())
        total_rows += count

        print(f"PASS: {table}: {count} rows")

    assert total_rows == 50539

    reports = [
        ("mart_product_sales", "revenue_by_category"),
        ("mart_product_sales", "statistics_by_product_name"),
        ("mart_customer_sales", "customers_by_country"),
        ("mart_time_sales", "monthly_trends"),
        ("mart_time_sales", "yearly_trends"),
        ("mart_store_sales", "sales_by_country"),
        ("mart_store_sales", "sales_by_city"),
        ("mart_supplier_sales", "sales_by_country"),
    ]

    for table, report in reports:

        row = query(f"""
            SELECT row_to_json(t)
            FROM (
                SELECT
                    SUM(sales_count) AS sales,
                    SUM(total_quantity) AS quantity,
                    SUM(total_revenue) AS revenue
                FROM analytics.{table}
                WHERE report_type = '{report}'
            ) t
        """)[0]

        assert row["sales"] == 10000
        assert row["quantity"] == 54623
        assert row["revenue"] == Decimal("2529852.12")

        print(f"PASS: totals {table}/{report}")

    correlation = query("""
        SELECT row_to_json(t)
        FROM (
            SELECT correlation
            FROM analytics.mart_product_quality
            WHERE report_type = 'rating_sales_correlation'
        ) t
    """)

    assert len(correlation) == 1

    assert math.isclose(
        float(correlation[0]["correlation"]),
        0.0010049778011457131,
        rel_tol=1e-8,
        abs_tol=1e-12
    )

    print("PASS: rating-sales correlation")
    print("Total data mart rows:", total_rows)
    print("=== ALL MART VALIDATION CHECKS PASSED ===")


if __name__ == "__main__":
    main()
