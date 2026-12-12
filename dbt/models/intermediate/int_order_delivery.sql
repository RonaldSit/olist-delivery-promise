-- Delivery timeline per order, split into the seller's part (approval -> carrier hand-off)
-- and the carrier's part (hand-off -> customer). Day counts use calendar dates.
select
    o.order_id,
    o.purchased_at,
    o.approved_at,
    o.handed_to_carrier_at,
    o.delivered_at,
    o.promised_at,
    r.shipping_limit_at,
    date_diff('day', o.purchased_at::date, o.promised_at::date)           as promised_days,
    date_diff('day', o.purchased_at::date, o.delivered_at::date)          as lead_days,
    date_diff('day', o.approved_at::date, o.handed_to_carrier_at::date)   as seller_handling_days,
    date_diff('day', o.handed_to_carrier_at::date, o.delivered_at::date)  as carrier_transit_days,
    date_diff('day', o.promised_at::date, o.delivered_at::date)           as days_late,
    o.delivered_at::date > o.promised_at::date                             as is_late,
    o.handed_to_carrier_at > r.shipping_limit_at                           as seller_missed_handoff,
    -- data-quality flags: real timestamps that are out of order
    (o.handed_to_carrier_at < o.purchased_at)                              as dq_handoff_before_purchase,
    (o.delivered_at < o.handed_to_carrier_at)                              as dq_delivered_before_handoff
from {{ ref('stg_orders') }} o
left join {{ ref('int_order_items_rollup') }} r using (order_id)
