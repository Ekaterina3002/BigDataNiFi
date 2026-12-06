CREATE OR REPLACE VIEW analytics.mart_store_sales AS

WITH store_stats AS (
    SELECT
        MIN(row_id) AS store_id,
        store_email,
        store_name,
        store_country AS country,
        store_city AS city,
        COUNT(*) AS sales_count,
        SUM(sale_quantity) AS total_quantity,
        SUM(sale_total_price) AS total_revenue,
        AVG(sale_total_price) AS avg_check
    FROM public.mock_data
    GROUP BY
        store_email,
        store_name,
        store_country,
        store_city
),

ranked AS (
    SELECT *,
        ROW_NUMBER() OVER (
            ORDER BY total_revenue DESC, store_id
        ) AS position
    FROM store_stats
)

SELECT
    'store_average_check'::text AS report_type,
    store_id,
    store_name,
    country,
    city,
    sales_count,
    total_quantity,
    total_revenue,
    avg_check,
    NULL::bigint AS position
FROM store_stats

UNION ALL

SELECT
    'top5_stores',
    store_id,
    store_name,
    country,
    city,
    sales_count,
    total_quantity,
    total_revenue,
    avg_check,
    position
FROM ranked
WHERE position <= 5

UNION ALL

SELECT
    'sales_by_country',
    NULL::bigint,
    NULL::text,
    country,
    NULL::text,
    SUM(sales_count),
    SUM(total_quantity),
    SUM(total_revenue),
    SUM(total_revenue) / NULLIF(SUM(sales_count), 0),
    NULL::bigint
FROM store_stats
GROUP BY country

UNION ALL

SELECT
    'sales_by_city',
    NULL::bigint,
    NULL::text,
    country,
    city,
    SUM(sales_count),
    SUM(total_quantity),
    SUM(total_revenue),
    SUM(total_revenue) / NULLIF(SUM(sales_count), 0),
    NULL::bigint
FROM store_stats
GROUP BY country, city;
