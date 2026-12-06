CREATE OR REPLACE VIEW analytics.mart_product_quality AS

WITH product_quality AS (
    SELECT
        row_id AS product_id,
        product_name,
        product_category AS category,
        product_brand AS brand,
        product_rating AS rating,
        product_reviews AS reviews,
        sale_quantity AS total_quantity
    FROM public.mock_data
),

ranked AS (
    SELECT *,
        ROW_NUMBER() OVER (
            ORDER BY rating DESC NULLS LAST, product_id
        ) AS highest_position,

        ROW_NUMBER() OVER (
            ORDER BY rating ASC NULLS LAST, product_id
        ) AS lowest_position,

        ROW_NUMBER() OVER (
            ORDER BY reviews DESC NULLS LAST, product_id
        ) AS reviews_position
    FROM product_quality
)

SELECT
    'highest_rating'::text AS report_type,
    product_id,
    product_name,
    category,
    brand,
    rating,
    reviews,
    total_quantity,
    highest_position AS position,
    NULL::double precision AS correlation
FROM ranked
WHERE highest_position <= 10

UNION ALL

SELECT
    'lowest_rating',
    product_id,
    product_name,
    category,
    brand,
    rating,
    reviews,
    total_quantity,
    lowest_position,
    NULL::double precision
FROM ranked
WHERE lowest_position <= 10

UNION ALL

SELECT
    'most_reviews',
    product_id,
    product_name,
    category,
    brand,
    rating,
    reviews,
    total_quantity,
    reviews_position,
    NULL::double precision
FROM ranked
WHERE reviews_position <= 10

UNION ALL

SELECT
    'rating_sales_correlation',
    NULL::bigint,
    NULL::text,
    NULL::text,
    NULL::text,
    NULL::numeric,
    NULL::integer,
    NULL::integer,
    NULL::bigint,
    CORR(
        rating::double precision,
        total_quantity::double precision
    )
FROM product_quality;
