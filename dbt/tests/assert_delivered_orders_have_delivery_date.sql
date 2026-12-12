-- A delivered order should have a delivery timestamp. Olist has a handful that do not;
-- we warn rather than fail and exclude them from delivery analysis.
{{ config(severity='warn') }}
select order_id from {{ ref('fct_orders') }}
where order_status = 'delivered' and delivered_at is null
