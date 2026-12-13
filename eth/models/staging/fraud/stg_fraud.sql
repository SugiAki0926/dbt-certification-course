-- {{config(group='fraud_risk', access='private')}}
{{config(group='fraud_risk', access='public')}}

with t as (
    select * from {{ ref('stg_transactions_enriched') }}
),
c as (
    select * from {{ ref('stg_contracts') }}
)

select
t.from_address,
c.bytecode,
count(c.bytecode) bytecode_count

from t

left join c
on t.receipt_contract_address = c.address

where t.transaction_category='contract_creation'
and c.bytecode is not null

group by 1,2
