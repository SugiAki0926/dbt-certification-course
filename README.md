# ローカル dbt 学習環境

Udemyの[The Complete dbt Certification Course](https://www.udemy.com/course/dbt-analytics-engineering-certification-prep-hands-on/)の学習を進めるための環境を構築し、学習を進めるためのリポジトリです。

動画教材をそのものを保存しているわけではありません。上記のUdemyのコースでは、データウェアハウスとしてSnowflake、データ取得元としてS3のEthereumトランザクションデータを使用しています。

ただ、動画教材の内容が非常に充実している一方で、Snowflakeの30日間の無料枠では収まりきらなかったため、代わりにDocker の PostgreSQL をデータウェアハウスとして、 S3から取得しているEthereumのトランザクションデータを、模擬Ethereumデータジェネレーターを利用することで、学習環境を再現しています。
模擬Ethereumデータジェネレーターなので、実際のデータではなく擬似的に生成されたものです。

また、環境を変更したことにより下記の講座は再現できていません。

- python関数やSnowflakeロールの部分は非対応です。
- 環境の分離について、教材（Snowflake）では `dev` と `prod` を別データベース（`DBT` / `PROD`）に分けていますが、PostgreSQL は別データベース間の参照ができないため、`dbname: eth` を共通にして `schema: dev` と `schema: prod` で分けています。
- CICDのセクションでは、Github ActionsでCI環境がdev,prodが存在するSnowflake環境で実行していますが、本リポジトリではDcoker内のPostgreSQLで動くため、ci用のPostgreSQLでciを動かすだけしかできず、SlimCIについても参考程度です。


## 起動

Postgres を起動してから、dbt 用 Dev Container を開きます。

```bash
cp .env.example .env
docker compose up -d
```

DevContainerで dbt を実行します。

```bash
cd eth
uv run dbt debug
```

## 模擬Ethereumデータジェネレーターの使い方

初回は、実行した日の 0:00 から、その実行時刻の分までを入れます。`transactions` は 1 分あたり 4 件です。2 回目以降は、その実行時刻の分だけを追加します。同じ分がすでにあれば何もしません。

```bash
docker compose --profile job run --rm generator
```

1 分単位で動かしたいときは、cron に下記の通り、追加します。

```cron
* * * * * /<abs_path>/dbt-certification-course/run_generator.sh
```

出力は `logs/generate.log` に追記されます。PC が止まっていた分は埋まりません。起動した分だけが入ります。Docker が動いている必要があります。

複数日ほしいときは、初回の前に分数を指定します。

```bash
docker compose --profile job run --rm generator --minutes 4320
```

特定の分だけ作り直すときは `--at` と `--force` を使います。

```bash
docker compose --profile job run --rm generator --at 2026-11-27T17:30:00 --force
```

## 模擬Ethereumデータの説明

実際のデータを模してはいますが、実際のデータとは生成ルールが異なります。あくまでもUdemyの動画教材を進めるための模擬データです。

ローデータはデータベース `eth` の schema `lake` にあります。教材の `schema: eth_schema` は `schema: lake` に変えています。1 分が 1 ブロックで、そのブロックの行は `block_number`、`block_hash`、`block_timestamp`、`date` を共有します。`transactions` が親で、子テーブルは親のキーをコピーします。

`transactions` は 1 ブロック 4 件です。分類は `transaction_index` を 4 で割った余りで先に決め、その分類に合わせて `input` や `value` を作ります。

| 余り | 分類 | 生成されるデータ |
| --- | --- | --- |
| 0 | plain ETH | `input = '0x'`、`value > 0`、`gas = 21000`。子行なし |
| 1 | token transfer | `input` は `0xa9059cbb` で始まる。`token_transfers` に子行を生成 |
| 2 | contract creation | `to_address = 'None'`。`contracts` に子行を生成 |
| 3 | other | 子行なし |

`transactions.value` は送った ETH の wei です。plain ETH は常に 0 より大きいです。token transfer は `block_number` が 13 の倍数、contract creation は 3 の倍数、other は 6 の倍数のときだけ 0 より大きく、それ以外は 0 です。この割合は、実データの 2026-11-14 で各分類の `value > 0` が約 7.7%、35%、15% だったことに合わせています。0 より大きいときの大きさは、どの分類も `(1 + block_number % 8) * 1e15` です。other の `input` の先頭 4 バイトは `md5(block_number)` 由来で、`a9059cbb` と重ならないことは検査していません。子行を作るかどうかは、この `input` ではなく上の余りで決まります。

### transactions

1 件が Ethereum の取引 1 件です。`hash` は全体で一意です。

| カラム | 型 | 内容 |
| --- | --- | --- |
| gas | bigint | ガス上限。plain ETH は 21000 |
| hash | text | 取引ハッシュ。`0x` と 16 進 64 桁 |
| input | text | 呼び出しデータ。plain ETH は `0x` |
| nonce | bigint | 同じ送信者の既存最大値に続く連番。1 回の生成の中では時刻・取引順に付与する。過去分の追加や再生成では、全体の時刻順と一致しない場合がある |
| value | double precision | 送った ETH の wei。plain ETH は常に 0 より大きい。token transfer はブロック番号が 13 の倍数、contract creation は 3 の倍数、other は 6 の倍数のときだけ 0 より大きい |
| block_number | bigint | ブロック番号。空の状態では 26410000 から、既存データがあるときはその最大値の続き。過去分を後から追加すると、時刻が古いのに番号が大きくなる |
| block_hash | text | ブロックハッシュ。`0x` と 16 進 64 桁 |
| transaction_index | bigint | ブロック内の順番。0 から |
| from_address | text | 送信者。`0x` と 16 進 40 桁 |
| to_address | text | 送信先。作成のときだけ文字列 `None`。token transfer のときはトークンコントラクト |
| gas_price | bigint | ガス価格（wei） |
| receipt_cumulative_gas_used | bigint | そのブロックで、この取引までのガス使用量の累計 |
| receipt_gas_used | bigint | この取引が使ったガス。`gas` 以下 |
| receipt_contract_address | text | 作成されたコントラクトのアドレス。作成以外は空文字 |
| receipt_status | bigint | 成功は 1、失敗は 0 |
| receipt_effective_gas_price | bigint | 実際に適用されたガス価格 |
| transaction_type | bigint | ほとんど 2。ときどき 0 |
| max_fee_per_gas | bigint | type 2 の上限ガス価格。type 0 は 0 |
| max_priority_fee_per_gas | bigint | type 2 の優先手数料。type 0 は 0 |
| block_timestamp | timestamp | ブロック時刻。その分の 0 秒 |
| date | date | `block_timestamp` の暦日 |
| last_modified | timestamp | この行を挿入した時刻 |

### token_transfers

token transfer の取引から出たトークン移動です。`transaction_hash` は親の `transactions.hash` と一致し、ブロック列も親と同じです。トークンの種類は `block_number` を 4 で割った余りで決まり、同じブロックの移動はすべて同じトークンです。

各 token transfer に子行が 1 件あります。`block_number` が 5 の倍数のときは、その取引にもう 1 件足します。`log_index` はその取引の中の番号で、1 件目が 0、追加が 1 です。ブロック全体で通し番号にはしません。同じブロックに token transfer が複数あっても、それぞれ 0 から始まります。一意に見る組み合わせは `transaction_hash` と `log_index` ですが、その UNIQUE 制約はデータベースにはありません。

1 件目の受取人と数量は、親の `input` に埋め込んだ値です。2 件目の受取人は別のアドレスで、数量は 1 件目の半分です。送り主は、`block_number` が 3 の倍数のときだけ親の `from_address` をゼロ埋めした値です。それ以外は別のアドレスなので、親の送信者と子の送信者は常には一致しません。

| カラム | 型 | 内容 |
| --- | --- | --- |
| token_address | text | トークンのコントラクト。`0x` と 16 進 40 桁。親の `to_address` と同じ |
| from_address | text | 送り主。`0x` と 16 進 64 桁。20 バイトアドレスを左ゼロ埋めしたもの。親の送信者とは限らない |
| to_address | text | 受取人。形式は `from_address` と同じ |
| value | double precision | トークンの最小単位。USDT / USDC / TRON は `value / 1e6` がトークン数量。教材で 1 トークン = 1 USD とみなすときは、その数量を USD 換算値として使う。LINK はこの 6 桁換算ではない |
| transaction_hash | text | 親の `transactions.hash` |
| log_index | bigint | その取引の中のトークン移動番号。通常は 0、追加の移動は 1。Ethereum のブロック内ログ番号とは異なる |
| block_number | bigint | 親と同じ |
| block_hash | text | 親と同じ |
| block_timestamp | timestamp | 親と同じ |
| date | date | 親と同じ |
| last_modified | timestamp | 親と同じ |

`token_address` には USDT（`0xdac17f958d2ee523a2206206994597c13d831ec7`）、USDC（`0xa0b86991c6218b36c1d19d4a2e9eb0ce3606eb48`）、TRON（`0x50327c6c5a14dcade707abad2e27eb517df87ab5`）、LINK（`0x514910771af9ca656af840dff83e8264ecf986ca`）が入ります。

### contracts

contract creation の取引で作られたコントラクトです。`address` は親の `receipt_contract_address` と一致し、ブロック列も親と同じです。`bytecode` は親の `input` とは別の値です。

| カラム | 型 | 内容 |
| --- | --- | --- |
| address | text | コントラクトアドレス。`0x` と 16 進 40 桁 |
| bytecode | text | デプロイ後のバイトコード。`0x` で始まる |
| block_number | bigint | 親と同じ |
| block_hash | text | 親と同じ |
| block_timestamp | timestamp | 親と同じ |
| date | date | 親と同じ |
| last_modified | timestamp | 親と同じ |

教材の audit helper で使う `lake.contracts_clone` はジェネレーターでは作りません。Snowflake の `CLONE` の代わりに、`CREATE TABLE lake.contracts_clone AS SELECT * FROM lake.contracts;` で自分で作ってください。
