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
    case
        when t.receipt_contract_address != '' then 'contract_creation'
        when tt.transaction_hash is not null then 'token_transfer'
        when t.input = '0x' and t.value > 0 then 'plain_eth_transfer'
        else 'normal'
    end as transaction_category
from {{ source('eth', 'transactions') }} as t

left join (
    SELECT
        transaction_hash,
        count(*) as token_transfers_count
    from {{ source('eth', 'token_transfers') }}
    group by transaction_hash
) as tt
on t.hash = tt.transaction_hash
