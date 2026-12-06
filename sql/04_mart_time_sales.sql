CREATE OR REPLACE VIEW analytics.mart_time_sales AS

WITH monthly AS (
    SELECT
        DATE_TRUNC('month', sale_date)::date AS period_start,
        EXTRACT(YEAR FROM sale_date)::integer AS year,
        EXTRACT(MONTH FROM sale_date)::integer AS month,
        COUNT(*) AS sales_count,
        SUM(sale_quantity) AS total_quantity,
        SUM(sale_total_price) AS total_revenue,
        AVG(sale_total_price) AS avg_check,
        AVG(sale_quantity) AS avg_order_quantity
    FROM public.mock_data
    GROUP BY 1, 2, 3
),

monthly_comparison AS (
    SELECT *,
        LAG(total_revenue) OVER (
            ORDER BY period_start
        ) AS previous_revenue
    FROM monthly
),

yearly AS (
    SELECT
        DATE_TRUNC('year', sale_date)::date AS period_start,
        EXTRACT(YEAR FROM sale_date)::integer AS year,
        COUNT(*) AS sales_count,
        SUM(sale_quantity) AS total_quantity,
        SUM(sale_total_price) AS total_revenue,
        AVG(sale_total_price) AS avg_check,
        AVG(sale_quantity) AS avg_order_quantity
    FROM public.mock_data
    GROUP BY 1, 2
),

yearly_comparison AS (
    SELECT *,
        LAG(total_revenue) OVER (
            ORDER BY period_start
        ) AS previous_revenue
    FROM yearly
)

SELECT
    'monthly_trends'::text AS report_type,
    period_start,
    year,
    month,
    sales_count,
    total_quantity,
    total_revenue,
    avg_check,
    avg_order_quantity,
    previous_revenue,
    total_revenue - previous_revenue
        AS revenue_change,
    100 * (total_revenue - previous_revenue)
        / NULLIF(previous_revenue, 0)
        AS revenue_change_pct
FROM monthly_comparison

UNION ALL

SELECT
    'yearly_trends',
    period_start,
    year,
    NULL::integer,
    sales_count,
    total_quantity,
    total_revenue,
    avg_check,
    avg_order_quantity,
    previous_revenue,
    total_revenue - previous_revenue,
    100 * (total_revenue - previous_revenue)
        / NULLIF(previous_revenue, 0)
FROM yearly_comparison;
