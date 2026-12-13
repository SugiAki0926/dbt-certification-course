{{ config(tags=['stablecoin'])}}

with t as (
    select * from {{ ref('stg_token_transfers') }}
),
s as (
    select * from {{ ref('stablecoins') }}
)

SELECT
    t.date,
    t.token_address,
    s.type,
    s.symbol,
    {{ conversion('t.value', 's.decimals') }} as total_usd_value
from t
left join s
on t.token_address = s.contract_address
where s.contract_address is not null
group by
    t.date,
    t.token_address,
    s.type,
    s.symbol
