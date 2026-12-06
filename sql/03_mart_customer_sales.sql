CREATE OR REPLACE VIEW analytics.mart_customer_sales AS

WITH customer_stats AS (
    SELECT
        MIN(row_id) AS customer_id,
        customer_email,
        CONCAT(
            customer_first_name,
            ' ',
            customer_last_name
        ) AS customer_name,
        customer_country AS country,
        COUNT(*) AS sales_count,
        SUM(sale_quantity) AS total_quantity,
        SUM(sale_total_price) AS total_revenue,
        AVG(sale_total_price) AS avg_check
    FROM public.mock_data
    GROUP BY
        customer_email,
        customer_first_name,
        customer_last_name,
        customer_country
),

ranked AS (
    SELECT *,
        ROW_NUMBER() OVER (
            ORDER BY total_revenue DESC, customer_id
        ) AS position
    FROM customer_stats
)

SELECT
    'customer_average_check'::text AS report_type,
    customer_id,
    customer_name,
    country,
    1::bigint AS customer_count,
    sales_count,
    total_quantity,
    total_revenue,
    avg_check,
    NULL::bigint AS position
FROM customer_stats

UNION ALL

SELECT
    'top10_customers',
    customer_id,
    customer_name,
    country,
    1::bigint,
    sales_count,
    total_quantity,
    total_revenue,
    avg_check,
    position
FROM ranked
WHERE position <= 10

UNION ALL

SELECT
    'customers_by_country',
    NULL::bigint,
    NULL::text,
    country,
    COUNT(*),
    SUM(sales_count),
    SUM(total_quantity),
    SUM(total_revenue),
    SUM(total_revenue) / NULLIF(SUM(sales_count), 0),
    NULL::bigint
FROM customer_stats
GROUP BY country;
