{% test assert_value_amount_is_positive(model, column_name, field_name) %}
select
    {{ field_name }},
    sum({{ column_name }}) as total_amount
from {{ model }}
group by {{ field_name }}
having sum({{ column_name }}) < 0

{% endtest %}
