-- Payment total should cover items + freight within R$1 for delivered orders,
-- except vouchers/instalment interest. Warn if more than 2% of orders break it.
{{ config(severity='warn', warn_if='>1900') }}
select order_id from {{ ref('fct_orders') }}
where order_status = 'delivered'
  and abs(payment_value - (items_value + freight_value)) > 1
