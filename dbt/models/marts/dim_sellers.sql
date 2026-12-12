-- Seller delivery scorecard over delivered orders (raw rates; shrinkage happens in analysis/).
select
    s.seller_id,
    s.seller_state,
    count(*)                                          as delivered_orders,
    sum(case when f.is_late then 1 else 0 end)        as late_orders,
    avg(case when f.is_late then 1.0 else 0.0 end)    as late_rate,
    avg(case when f.seller_missed_handoff then 1.0 else 0.0 end) as missed_handoff_rate,
    avg(f.seller_handling_days)                       as avg_handling_days,
    avg(f.review_score)                               as avg_review_score,
    sum(f.items_value)                                as gmv
from {{ ref('fct_orders') }} f
join {{ ref('stg_sellers') }} s using (seller_id)
where f.order_status = 'delivered' and f.delivered_at is not null
group by 1, 2
