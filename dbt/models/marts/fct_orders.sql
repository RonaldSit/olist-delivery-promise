-- Grain: one row per order. The analysis-ready fact table.
with payments as (
    select order_id, sum(payment_value) as payment_value,
           max(payment_installments) as max_installments,
           arg_max(payment_type, payment_value) as main_payment_type
    from {{ ref('stg_order_payments') }}
    group by 1
),
customer_seq as (
    select
        o.order_id,
        c.customer_unique_id,
        row_number() over (partition by c.customer_unique_id order by o.purchased_at, o.order_id) as customer_order_seq,
        lead(o.purchased_at) over (partition by c.customer_unique_id order by o.purchased_at, o.order_id) as next_purchase_at
    from {{ ref('stg_orders') }} o
    join {{ ref('stg_customers') }} c using (customer_id)
)
select
    o.order_id,
    o.customer_id,
    cs.customer_unique_id,
    cs.customer_order_seq,
    cs.customer_order_seq = 1                                        as is_first_order,
    date_diff('day', o.purchased_at, cs.next_purchase_at)            as days_to_next_purchase,
    o.order_status,
    date_trunc('month', o.purchased_at)::date                        as purchase_month,
    c.customer_state,
    s.seller_state,
    s.seller_state || '>' || c.customer_state                        as route,
    s.seller_state = c.customer_state                                as is_same_state,
    r.primary_seller_id                                              as seller_id,
    r.primary_category                                               as category,
    r.n_items,
    r.n_sellers,
    r.items_value,
    r.freight_value,
    r.total_weight_g,
    p.payment_value,
    p.max_installments,
    p.main_payment_type,
    d.purchased_at,
    d.approved_at,
    d.handed_to_carrier_at,
    d.delivered_at,
    d.promised_at,
    d.shipping_limit_at,
    d.promised_days,
    d.lead_days,
    d.seller_handling_days,
    d.carrier_transit_days,
    d.days_late,
    d.is_late,
    d.seller_missed_handoff,
    d.dq_handoff_before_purchase,
    d.dq_delivered_before_handoff,
    rv.review_score,
    rv.review_comment_message,
    rv.review_score = 5                                              as is_five_star,
    rv.review_score <= 2                                             as is_negative
from {{ ref('stg_orders') }} o
left join {{ ref('stg_customers') }} c using (customer_id)
left join {{ ref('int_order_items_rollup') }} r using (order_id)
left join {{ ref('stg_sellers') }} s on r.primary_seller_id = s.seller_id
left join payments p using (order_id)
left join {{ ref('int_order_delivery') }} d using (order_id)
left join {{ ref('stg_order_reviews') }} rv using (order_id)
left join customer_seq cs using (order_id)
