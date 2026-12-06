CREATE OR REPLACE VIEW analytics.mart_supplier_sales AS

WITH supplier_stats AS (
    SELECT
        MIN(row_id) AS supplier_id,
        supplier_email,
        supplier_name,
        supplier_country AS country,
        COUNT(*) AS sales_count,
        SUM(sale_quantity) AS total_quantity,
        SUM(sale_total_price) AS total_revenue,
        AVG(product_price) AS avg_product_price
    FROM public.mock_data
    GROUP BY
        supplier_email,
        supplier_name,
        supplier_country
),

ranked AS (
    SELECT *,
        ROW_NUMBER() OVER (
            ORDER BY total_revenue DESC, supplier_id
        ) AS position
    FROM supplier_stats
)

SELECT
    'supplier_average_price'::text AS report_type,
    supplier_id,
    supplier_name,
    country,
    sales_count,
    total_quantity,
    total_revenue,
    avg_product_price,
    NULL::bigint AS position
FROM supplier_stats

UNION ALL

SELECT
    'top5_suppliers',
    supplier_id,
    supplier_name,
    country,
    sales_count,
    total_quantity,
    total_revenue,
    avg_product_price,
    position
FROM ranked
WHERE position <= 5

UNION ALL

SELECT
    'sales_by_country',
    NULL::bigint,
    NULL::text,
    country,
    SUM(sales_count),
    SUM(total_quantity),
    SUM(total_revenue),
    NULL::numeric,
    NULL::bigint
FROM supplier_stats
GROUP BY country;
