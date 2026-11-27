"""eth-generate のコマンドライン入口。"""

from __future__ import annotations

import argparse
import os
import sys
from datetime import datetime

import psycopg

from eth_generator.generate import connect_and_generate

DEFAULT_DSN = "postgresql://dbt@localhost:5433/eth"


def main() -> None:
    parser = argparse.ArgumentParser(
        description="PostgreSQL の lake スキーマへ、Ethereum 風のデータを1分単位で挿入する。"
    )
    parser.add_argument(
        "--minutes",
        type=int,
        help="終了分から遡る分数。省略時は、空の lake なら実行日の 0:00 から現在分まで、それ以外は 1。",
    )
    parser.add_argument(
        "--at",
        help="対象の終了分。例: 2026-11-27T17:30:00。省略時は現在時刻の分。",
    )
    parser.add_argument(
        "--transactions-per-minute",
        type=int,
        default=4,
        help="1分（1ブロック）あたりの transactions 件数。既定は 4。",
    )
    parser.add_argument(
        "--force",
        action="store_true",
        help="対象の分を削除してから作り直す。",
    )
    parser.add_argument(
        "--dsn",
        default=os.environ.get("LAKE_DATABASE_URL", DEFAULT_DSN),
        help=f"接続文字列。既定は {DEFAULT_DSN}。",
    )
    args = parser.parse_args()
    at = datetime.fromisoformat(args.at) if args.at else None
    try:
        result = connect_and_generate(
            dsn=args.dsn,
            at=at,
            minutes=args.minutes,
            per_minute=args.transactions_per_minute,
            force=args.force,
        )
    except (psycopg.OperationalError, ValueError) as exc:
        print(str(exc), file=sys.stderr)
        sys.exit(1)
    print(result.message)


if __name__ == "__main__":
    main()
