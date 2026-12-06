--{{ config(tags=['token'], alias=var("token_table_name_var")~'_token_activity_per_day')}}
{{ config(tags=['token'])}}

SELECT
    date,
    token_address,
    {{ conversion('value', var('token_decimals_var')) }} as total_usd_value
from
    {{ ref('stg_token_transfers') }}
where token_address = '{{ var("token_address_var") }}'
group by
    date,
    token_address
