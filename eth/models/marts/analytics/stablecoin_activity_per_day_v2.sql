{{ config(tags=['stablecoin'])}}

SELECT
    t.date,
    s.type,
    {{ conversion('t.value', 's.decimals') }} as total_usd_value
from
    {{ ref('stg_token_transfers') }} as t
left join {{ ref('stablecoins') }} as s
on t.token_address = s.contract_address
where s.contract_address is not null
group by
    t.date,
    s.type
