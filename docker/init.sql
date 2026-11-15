CREATE SCHEMA IF NOT EXISTS lake;
CREATE SCHEMA IF NOT EXISTS dev;

CREATE TABLE IF NOT EXISTS lake.transactions (
    gas bigint,
    hash text,
    input text,
    nonce bigint,
    value double precision,
    block_number bigint,
    block_hash text,
    transaction_index bigint,
    from_address text,
    to_address text,
    gas_price bigint,
    receipt_cumulative_gas_used bigint,
    receipt_gas_used bigint,
    receipt_contract_address text,
    receipt_status bigint,
    receipt_effective_gas_price bigint,
    transaction_type bigint,
    max_fee_per_gas bigint,
    max_priority_fee_per_gas bigint,
    block_timestamp timestamp,
    date date,
    last_modified timestamp
);

CREATE TABLE IF NOT EXISTS lake.token_transfers (
    token_address text,
    from_address text,
    to_address text,
    value double precision,
    transaction_hash text,
    log_index bigint,
    block_number bigint,
    block_hash text,
    block_timestamp timestamp,
    date date,
    last_modified timestamp
);

CREATE TABLE IF NOT EXISTS lake.contracts (
    address text,
    bytecode text,
    block_number bigint,
    block_hash text,
    block_timestamp timestamp,
    date date,
    last_modified timestamp
);

CREATE TABLE IF NOT EXISTS lake.contracts_clone (
    LIKE lake.contracts INCLUDING ALL
);

CREATE UNIQUE INDEX IF NOT EXISTS transactions_hash_idx
    ON lake.transactions (hash);

CREATE INDEX IF NOT EXISTS transactions_block_timestamp_idx
    ON lake.transactions (block_timestamp);
