"""lake スキーマへ、親子関係を保った Ethereum 風の行を挿入する。"""

from __future__ import annotations

import hashlib
from dataclasses import dataclass
from datetime import datetime, timedelta

import psycopg
from psycopg import Connection

FRAUD_ADDRESSES = (
    "0x646c4fbdf82b5766c5eaf1fab9a8927fb5992d38",
    "0x014523f2a626f0e3dbc241b8e9a4c14c507a6360",
)
TOKEN_ADDRESSES = (
    "0xdac17f958d2ee523a2206206994597c13d831ec7",  # USDT
    "0xa0b86991c6218b36c1d19d4a2e9eb0ce3606eb48",  # USDC
    "0x50327c6c5a14dcade707abad2e27eb517df87ab5",  # TRON
    "0x514910771af9ca656af840dff83e8264ecf986ca",  # LINK
)
FIRST_BLOCK_NUMBER = 26_410_000
LOCK_KEY = 864_213

DDL_STATEMENTS = (
    "CREATE SCHEMA IF NOT EXISTS lake",
    """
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
    )
    """,
    """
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
    )
    """,
    """
    CREATE TABLE IF NOT EXISTS lake.contracts (
        address text,
        bytecode text,
        block_number bigint,
        block_hash text,
        block_timestamp timestamp,
        date date,
        last_modified timestamp
    )
    """,
    """
    CREATE TABLE IF NOT EXISTS lake.contracts_clone (
        LIKE lake.contracts INCLUDING ALL
    )
    """,
    """
    CREATE UNIQUE INDEX IF NOT EXISTS transactions_hash_idx
        ON lake.transactions (hash)
    """,
    """
    CREATE INDEX IF NOT EXISTS transactions_block_timestamp_idx
        ON lake.transactions (block_timestamp)
    """,
)

INSERT_MINUTES = """
CREATE TEMP TABLE new_minutes ON COMMIT DROP AS
SELECT gs AS block_timestamp
FROM generate_series(%(start)s::timestamp, %(end)s::timestamp, interval '1 minute') AS gs
WHERE NOT EXISTS (
    SELECT 1
    FROM lake.transactions AS existing
    WHERE existing.block_timestamp >= gs
      AND existing.block_timestamp < gs + interval '1 minute'
)
"""

INSERT_TRANSACTIONS = """
CREATE TEMP TABLE new_tx ON COMMIT DROP AS
WITH base AS (
    SELECT COALESCE(MAX(block_number), %(first_block)s - 1) AS max_block
    FROM lake.transactions
),
minutes AS (
    SELECT
        block_timestamp,
        (SELECT max_block FROM base)
            + row_number() OVER (ORDER BY block_timestamp) AS block_number
    FROM new_minutes
),
expanded AS (
    SELECT
        minutes.block_timestamp,
        minutes.block_number,
        series.transaction_index,
        mod(series.transaction_index, 4) AS category_id
    FROM minutes
    CROSS JOIN generate_series(0, %(per_minute)s - 1) AS series(transaction_index)
),
shaped AS (
    SELECT
        expanded.*,
        '0x' || md5(expanded.block_number::text || ':bh1')
            || md5(expanded.block_number::text || ':bh2') AS block_hash,
        '0x' || md5(expanded.block_number::text || ':' || expanded.transaction_index::text || ':h1')
            || md5(expanded.block_number::text || ':' || expanded.transaction_index::text || ':h2') AS hash,
        (%(tokens)s::text[])[
            mod(expanded.block_number, cardinality(%(tokens)s::text[])) + 1
        ] AS token_address,
        '0x' || left(
            md5(expanded.block_number::text || ':' || expanded.transaction_index::text || ':rcp1')
            || md5(expanded.block_number::text || ':' || expanded.transaction_index::text || ':rcp2'),
            40
        ) AS recipient,
        '0x' || left(
            md5(expanded.block_number::text || ':' || expanded.transaction_index::text || ':ctr1')
            || md5(expanded.block_number::text || ':' || expanded.transaction_index::text || ':ctr2'),
            40
        ) AS contract_address,
        CASE WHEN mod(expanded.block_number, 7) = 0 THEN 0 ELSE 2 END AS transaction_type,
        (100000000 + mod(expanded.block_number, 10000) * 1000000)::bigint AS gas_price,
        statement_timestamp() AS last_modified
    FROM expanded
),
addressed AS (
    SELECT
        shaped.*,
        CASE
            WHEN shaped.category_id = 2 AND mod(shaped.block_number, 20) = 0
                THEN (%(senders)s::text[])[1]
            WHEN shaped.category_id = 2 AND mod(shaped.block_number, 20) = 10
                THEN (%(senders)s::text[])[2]
            ELSE (%(senders)s::text[])[
                mod(shaped.block_number + shaped.transaction_index, cardinality(%(senders)s::text[])) + 1
            ]
        END AS from_address,
        CASE shaped.category_id
            WHEN 2 THEN 'None'
            WHEN 1 THEN shaped.token_address
            ELSE (%(senders)s::text[])[
                mod(shaped.block_number + shaped.transaction_index + 1, cardinality(%(senders)s::text[])) + 1
            ]
        END AS to_address,
        CASE
            WHEN shaped.token_address IN (
                '0xdac17f958d2ee523a2206206994597c13d831ec7',
                '0xa0b86991c6218b36c1d19d4a2e9eb0ce3606eb48',
                '0x50327c6c5a14dcade707abad2e27eb517df87ab5'
            ) THEN (1 + mod(shaped.block_number, 10000)) * 1000000
            ELSE (1 + mod(shaped.block_number, 100)) * 1000000000000000
        END AS token_value
    FROM shaped
),
priced AS (
    SELECT
        addressed.*,
        COALESCE(previous.max_nonce, -1)
            + row_number() OVER (
                PARTITION BY addressed.from_address
                ORDER BY addressed.block_timestamp, addressed.transaction_index
            ) AS nonce,
        CASE addressed.category_id
            WHEN 0 THEN 21000
            WHEN 1 THEN 60000 + mod(addressed.block_number, 20000)
            WHEN 2 THEN 150000 + mod(addressed.block_number, 50000)
            ELSE 80000 + mod(addressed.block_number, 30000)
        END AS gas,
        CASE
            WHEN addressed.category_id = 0
                OR (addressed.category_id = 1 AND mod(addressed.block_number, 13) = 0)
                OR (addressed.category_id = 2 AND mod(addressed.block_number, 3) = 0)
                OR (addressed.category_id = 3 AND mod(addressed.block_number, 6) = 0)
                THEN ((1 + mod(addressed.block_number, 8)) * 1000000000000000)::double precision
            ELSE 0::double precision
        END AS value,
        CASE
            WHEN addressed.category_id = 3 AND mod(addressed.block_number, 40) = 0 THEN 0
            ELSE 1
        END AS receipt_status,
        CASE addressed.category_id
            WHEN 0 THEN '0x'
            WHEN 1 THEN
                '0xa9059cbb'
                || lpad(substr(addressed.recipient, 3), 64, '0')
                || lpad(to_hex(addressed.token_value), 64, '0')
            WHEN 2 THEN
                '0x6080604052'
                || md5(addressed.block_number::text || ':' || addressed.transaction_index::text || ':init')
            ELSE
                '0x'
                || left(md5(addressed.block_number::text || ':sel'), 8)
                || md5(addressed.block_number::text || ':data')
        END AS input,
        CASE
            WHEN addressed.category_id = 2 THEN addressed.contract_address
            ELSE ''
        END AS receipt_contract_address,
        CASE
            WHEN addressed.transaction_type = 2 THEN addressed.gas_price + 1000000000
            ELSE 0
        END AS max_fee_per_gas,
        CASE
            WHEN addressed.transaction_type = 2 THEN 1000000000
            ELSE 0
        END AS max_priority_fee_per_gas
    FROM addressed
    LEFT JOIN (
        SELECT from_address, max(nonce) AS max_nonce
        FROM lake.transactions
        GROUP BY from_address
    ) AS previous ON previous.from_address = addressed.from_address
)
SELECT
    priced.*,
    CASE
        WHEN priced.category_id = 0 THEN priced.gas
        WHEN priced.category_id = 1 THEN priced.gas - 2000
        WHEN priced.category_id = 2 THEN priced.gas - 5000
        WHEN priced.receipt_status = 0 THEN priced.gas
        ELSE priced.gas - 1000
    END AS receipt_gas_used
FROM priced
"""

COPY_TRANSACTIONS = """
INSERT INTO lake.transactions (
    gas, hash, input, nonce, value, block_number, block_hash, transaction_index,
    from_address, to_address, gas_price, receipt_cumulative_gas_used, receipt_gas_used,
    receipt_contract_address, receipt_status, receipt_effective_gas_price,
    transaction_type, max_fee_per_gas, max_priority_fee_per_gas,
    block_timestamp, date, last_modified
)
SELECT
    gas,
    hash,
    input,
    nonce,
    value,
    block_number,
    block_hash,
    transaction_index,
    from_address,
    to_address,
    gas_price,
    sum(receipt_gas_used) OVER (
        PARTITION BY block_number
        ORDER BY transaction_index
    ),
    receipt_gas_used,
    receipt_contract_address,
    receipt_status,
    gas_price,
    transaction_type,
    max_fee_per_gas,
    max_priority_fee_per_gas,
    block_timestamp,
    block_timestamp::date,
    last_modified
FROM new_tx
"""

COPY_TOKEN_TRANSFERS = """
INSERT INTO lake.token_transfers (
    token_address, from_address, to_address, value, transaction_hash, log_index,
    block_number, block_hash, block_timestamp, date, last_modified
)
SELECT
    token_address,
    CASE
        WHEN mod(block_number, 3) = 0 THEN '0x' || lpad(substr(from_address, 3), 64, '0')
        ELSE '0x' || lpad(left(md5(hash || ':altfrom') || md5(hash || ':altfrom2'), 40), 64, '0')
    END,
    '0x' || lpad(substr(recipient, 3), 64, '0'),
    token_value::double precision,
    hash,
    0,
    block_number,
    block_hash,
    block_timestamp,
    block_timestamp::date,
    last_modified
FROM new_tx
WHERE category_id = 1
UNION ALL
SELECT
    token_address,
    CASE
        WHEN mod(block_number, 3) = 0 THEN '0x' || lpad(substr(from_address, 3), 64, '0')
        ELSE '0x' || lpad(left(md5(hash || ':altfrom') || md5(hash || ':altfrom2'), 40), 64, '0')
    END,
    '0x' || lpad(left(md5(hash || ':rcp2a') || md5(hash || ':rcp2b'), 40), 64, '0'),
    (token_value / 2)::double precision,
    hash,
    1,
    block_number,
    block_hash,
    block_timestamp,
    block_timestamp::date,
    last_modified
FROM new_tx
WHERE category_id = 1
  AND mod(block_number, 5) = 0
"""

COPY_CONTRACTS = """
INSERT INTO lake.contracts (
    address, bytecode, block_number, block_hash, block_timestamp, date, last_modified
)
SELECT
    contract_address,
    '0x363d3d37363d3d363d73' || substr(contract_address, 3) || '5af43d82803e903d91602b57fd5bf3',
    block_number,
    block_hash,
    block_timestamp,
    block_timestamp::date,
    last_modified
FROM new_tx
WHERE category_id = 2
"""

REFRESH_CLONE = """
TRUNCATE lake.contracts_clone;
INSERT INTO lake.contracts_clone
SELECT * FROM lake.contracts
"""

DELETE_STATEMENTS = (
    """
    DELETE FROM lake.token_transfers
    WHERE block_timestamp >= %(start)s
      AND block_timestamp < %(end)s::timestamp + interval '1 minute'
    """,
    """
    DELETE FROM lake.contracts
    WHERE block_timestamp >= %(start)s
      AND block_timestamp < %(end)s::timestamp + interval '1 minute'
    """,
    """
    DELETE FROM lake.transactions
    WHERE block_timestamp >= %(start)s
      AND block_timestamp < %(end)s::timestamp + interval '1 minute'
    """,
)


@dataclass(frozen=True)
class GenerateResult:
    start: datetime
    end: datetime
    minutes: int
    transactions: int
    token_transfers: int
    contracts: int

    @property
    def message(self) -> str:
        if self.minutes == 0:
            return (
                f"{self.start:%Y-%m-%d %H:%M} から {self.end:%Y-%m-%d %H:%M} は"
                "すでに入っているので、何も挿入しませんでした。"
            )
        return (
            f"{self.start:%Y-%m-%d %H:%M} から {self.end:%Y-%m-%d %H:%M} のうち"
            f" {self.minutes} 分を挿入しました。"
            f" transactions {self.transactions} 件、"
            f" token_transfers {self.token_transfers} 件、"
            f" contracts {self.contracts} 件。"
        )


def sender_pool() -> list[str]:
    """教材の不正アドレス2件と、繰り返し使う送信者を返す。"""
    pool = list(FRAUD_ADDRESSES)
    for index in range(30):
        digest = hashlib.md5(f"sender-{index}".encode()).hexdigest()
        digest += hashlib.md5(f"sender-{index}:b".encode()).hexdigest()
        pool.append("0x" + digest[:40])
    return pool


def ensure_objects(connection: Connection) -> None:
    for statement in DDL_STATEMENTS:
        connection.execute(statement)


def lake_is_empty(connection: Connection) -> bool:
    row = connection.execute("SELECT NOT EXISTS (SELECT 1 FROM lake.transactions)").fetchone()
    return bool(row[0])


def resolve_window(
    connection: Connection,
    at: datetime | None,
    minutes: int | None,
) -> tuple[datetime, datetime]:
    """挿入対象の開始分と終了分（両端を含む）を決める。"""
    end = (at or datetime.now()).replace(second=0, microsecond=0)
    if minutes is None and at is None and lake_is_empty(connection):
        return end.replace(hour=0, minute=0, second=0, microsecond=0), end
    if minutes is None:
        minutes = 1
    if minutes < 1:
        raise ValueError("minutes は 1 以上にしてください。")
    start = end - timedelta(minutes=minutes - 1)
    return start, end


def generate(
    connection: Connection,
    start: datetime,
    end: datetime,
    per_minute: int,
    force: bool,
) -> GenerateResult:
    if per_minute < 1:
        raise ValueError("1分あたりの取引数は 1 以上にしてください。")

    params = {
        "start": start,
        "end": end,
        "per_minute": per_minute,
        "first_block": FIRST_BLOCK_NUMBER,
        "senders": sender_pool(),
        "tokens": list(TOKEN_ADDRESSES),
    }
    connection.execute("SELECT pg_advisory_xact_lock(%s)", (LOCK_KEY,))
    if force:
        for statement in DELETE_STATEMENTS:
            connection.execute(statement, params)
    connection.execute(INSERT_MINUTES, params)
    connection.execute(INSERT_TRANSACTIONS, params)
    connection.execute(COPY_TRANSACTIONS)
    transfers = connection.execute(COPY_TOKEN_TRANSFERS).rowcount
    contracts = connection.execute(COPY_CONTRACTS).rowcount
    connection.execute(REFRESH_CLONE)
    counts = connection.execute(
        """
        SELECT
            (SELECT count(*) FROM new_minutes),
            (SELECT count(*) FROM new_tx)
        """
    ).fetchone()
    return GenerateResult(
        start=start,
        end=end,
        minutes=int(counts[0]),
        transactions=int(counts[1]),
        token_transfers=int(transfers),
        contracts=int(contracts),
    )


def connect_and_generate(
    dsn: str,
    at: datetime | None,
    minutes: int | None,
    per_minute: int,
    force: bool,
) -> GenerateResult:
    with psycopg.connect(dsn) as connection:
        ensure_objects(connection)
        connection.commit()
        with connection.transaction():
            start, end = resolve_window(connection, at, minutes)
            return generate(connection, start, end, per_minute, force)
