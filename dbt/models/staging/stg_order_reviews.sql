-- ~0.6% of orders carry more than one review. Keep the most recent answer per order
-- so the mart has exactly one satisfaction score per order.
with ranked as (
    select
        review_id,
        order_id,
        cast(review_score as integer)              as review_score,
        review_comment_title,
        review_comment_message,
        cast(review_creation_date as timestamp)    as review_created_at,
        cast(review_answer_timestamp as timestamp) as review_answered_at,
        row_number() over (
            partition by order_id
            order by review_answer_timestamp desc, review_id
        ) as rn
    from {{ source('olist', 'order_reviews') }}
)
select * exclude (rn)
from ranked
where rn = 1
