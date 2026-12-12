-- Known source issue: some carrier hand-offs are stamped before purchase or after delivery.
-- Kept as a warning so the count is visible in every run.
{{ config(severity='warn') }}
select order_id from {{ ref('fct_orders') }}
where dq_handoff_before_purchase or dq_delivered_before_handoff
