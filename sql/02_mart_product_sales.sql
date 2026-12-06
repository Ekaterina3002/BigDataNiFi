CREATE SCHEMA IF NOT EXISTS analytics;

CREATE OR REPLACE VIEW analytics.mart_product_sales AS

WITH product_stats AS (
    SELECT
        row_id AS product_id,
        product_name,
        product_category AS category,
        product_brand AS brand,
        COUNT(*) AS sales_count,
        SUM(sale_quantity) AS total_quantity,
        SUM(sale_total_price) AS total_revenue,
        AVG(product_rating) AS avg_rating,
        SUM(product_reviews) AS total_reviews
    FROM public.mock_data
    GROUP BY
        row_id,
        product_name,
        product_category,
        product_brand
),

ranked AS (
    SELECT *,
        ROW_NUMBER() OVER (
            ORDER BY total_quantity DESC, product_id
        ) AS position
    FROM product_stats
)

SELECT
    'product_statistics'::text AS report_type,
    product_id,
    product_name,
    category,
    brand,
    sales_count,
    total_quantity,
    total_revenue,
    avg_rating,
    total_reviews,
    NULL::bigint AS position
FROM product_stats

UNION ALL

SELECT
    'top10_products',
    product_id,
    product_name,
    category,
    brand,
    sales_count,
    total_quantity,
    total_revenue,
    avg_rating,
    total_reviews,
    position
FROM ranked
WHERE position <= 10

UNION ALL

SELECT
    'revenue_by_category',
    NULL::bigint,
    NULL::text,
    category,
    NULL::text,
    SUM(sales_count),
    SUM(total_quantity),
    SUM(total_revenue),
    NULL::numeric,
    NULL::numeric,
    NULL::bigint
FROM product_stats
GROUP BY category

UNION ALL

SELECT
    'statistics_by_product_name',
    NULL::bigint,
    product_name,
    NULL::text,
    NULL::text,
    SUM(sales_count),
    SUM(total_quantity),
    SUM(total_revenue),
    AVG(avg_rating),
    SUM(total_reviews),
    NULL::bigint
FROM product_stats
GROUP BY product_name;
