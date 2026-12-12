-- One row per order. The "primary seller" is the seller with the largest item value,
-- used to attribute delivery performance in multi-seller orders (~1.3% of orders).
with items as (
    select i.*, p.category, p.weight_g
    from {{ ref('stg_order_items') }} i
    left join {{ ref('stg_products') }} p using (product_id)
),
seller_value as (
    select order_id, seller_id, sum(price) as seller_value
    from items
    group by 1, 2
),
primary_seller as (
    select order_id, seller_id as primary_seller_id
    from seller_value
    qualify row_number() over (partition by order_id order by seller_value desc, seller_id) = 1
),
primary_category as (
    select order_id, category as primary_category
    from items
    qualify row_number() over (partition by order_id order by price desc, order_item_id) = 1
)
select
    order_id,
    count(*)                         as n_items,
    count(distinct seller_id)        as n_sellers,
    sum(price)                       as items_value,
    sum(freight_value)               as freight_value,
    sum(coalesce(weight_g, 0))       as total_weight_g,
    max(shipping_limit_at)           as shipping_limit_at,
    any_value(ps.primary_seller_id)  as primary_seller_id,
    any_value(pc.primary_category)   as primary_category
from items
left join primary_seller ps using (order_id)
left join primary_category pc using (order_id)
group by order_id
