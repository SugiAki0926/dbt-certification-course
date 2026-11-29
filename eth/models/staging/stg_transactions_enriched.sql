{{
    config(
    materialized='incremental',
    incremental_strategy='append',
    on_schema_change='sync_all_columns'
    )
}}


with transactions as (
    select * from {{ ref('stg_transactions') }}
),
token_transfers_agg as (
    SELECT
        transaction_hash,
        count(*) as token_transfers_count
    from {{ ref('stg_token_transfers') }}
    group by transaction_hash

)

SELECT
    t.hash,
    t.block_number,
    t.date,
    t.from_address,
    t.to_address,
    t.value,
    t.receipt_contract_address,
    t.input,
    tt.token_transfers_count,
    1 as new_filed,
    case
        when t.receipt_contract_address != '' then 'contract_creation'
        when tt.transaction_hash is not null then 'token_transfer'
        when t.input = '0x' and t.value > 0 then 'plain_eth_transfer'
        else 'normal'
    end as transaction_category
from transactions as t

left join token_transfers_agg as tt
on t.hash = tt.transaction_hash

{% if is_incremental() %}
WHERE date >= (SELECT MAX(date) FROM {{ this }})
{% endif %}
