{{config(group='fraud_risk')}}
select
*
from {{ref('stg_transactions_enriched')}}
where from_address in (
'0x363d3d37363d3d363d73a660c728eb96fb6d196d2138889a22b4313f77d45af43d82803e903d91602b57fd5bf3'
'0x363d3d37363d3d363d731bd25495d4002cbd165d91f0a2d4de120007ed445af43d82803e903d91602b57fd5bf3'
)
