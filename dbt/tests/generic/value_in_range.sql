{% test value_in_range(model, column_name, min_value, max_value) %}
-- Generic range test written in-house so the project has no package dependency.
select * from {{ model }}
where {{ column_name }} < {{ min_value }} or {{ column_name }} > {{ max_value }}
{% endtest %}
