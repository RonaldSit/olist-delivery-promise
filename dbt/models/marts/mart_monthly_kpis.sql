select
    purchase_month,
    count(*)                                             as orders,
    sum(items_value)                                     as gmv,
    avg(case when is_late then 1.0 else 0.0 end)         as late_rate,
    avg(review_score)                                    as avg_review_score,
    avg(case when is_five_star then 1.0 else 0.0 end)    as five_star_rate,
    avg(promised_days)                                   as avg_promised_days,
    avg(lead_days)                                       as avg_lead_days
from {{ ref('fct_orders') }}
where order_status = 'delivered' and delivered_at is not null
  and purchase_month between '2017-01-01' and '2018-08-01'
group by 1
order by 1
