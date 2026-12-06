select
    transaction_hash,
    date,
    token_address,
    value
from
    {{ source('eth', 'token_transfers') }}
-- {% if target.name == 'dev' %}
-- where date > current_date - interval '3 days'
-- {% endif %}
