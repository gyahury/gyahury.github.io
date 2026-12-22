---
title: "同じ1か月を参照したのに費用が10倍：BigQueryのパーティションとクラスタリング"
description: "パーティションとクラスタリングを設定したテーブルで、条件とカラムを変えながら予想スキャン量と料金を比較しました。"
date: 2026-12-23
tags: [bigquery, athena, gcp, dataengineering]
type: blog
draft: false
syndicate:
  zenn: true
  zenn_emoji: "💰"
---

こんにちは。BigQueryを中心にデータパイプラインの開発・運用をしているデータエンジニアのgyahuryです。

次の2つの条件は、どちらも2026年11月の1か月を参照します。

```sql
WHERE DATE(logged_at) BETWEEN '2026-11-01' AND '2026-11-30'
WHERE FORMAT_TIMESTAMP('%Y-%m', logged_at) = '2026-11'
```

約730GBのログテーブルで、1つ目は約70GB、2つ目はテーブル全体を読み取るという結果になりました。2つ目の条件は日付を文字列に変換して比較しているため、日付で分けたパーティションが適用されませんでした。東京リージョンの料金では、1回あたり約0.5ドルと約5ドルです。

BigQueryのオンデマンド料金は、このようにクエリが読み取った量で決まります。2026年12月時点の1TiBあたりの料金は次のとおりで、毎月1TiBまでは無料です。

| リージョン | 1TiBあたりの料金 |
|---|---|
| 東京 (asia-northeast1) | 7.50ドル |
| アイオワ (us-central1) | 6.25ドル |

パーティションとクラスタリングは、この読み取り量を減らすための設定です。両方を設定したこのログテーブルで、条件とカラムを変えながら予想スキャン量を比較しました。

## 1. 比較に使ったテーブル

約730GB、カラムが20個余りのログテーブルです。時刻カラムを日単位でパーティション分割し、デバイスIDでクラスタリングしています。テーブル名とカラム名は例として置き換えています。

```sql
CREATE TABLE mart.device_logs ( ... )
PARTITION BY DATE(logged_at)
CLUSTER BY device_id;
```

## 2. 条件によって変わったスキャン量

`SELECT *`のまま、条件だけを変えました。

| 条件 | 適用された設定 | スキャン量 | 条件なしとの比 |
|---|---|---|---|
| なし（テーブル全体） | - | 約730GB | 100% |
| 1か月 | パーティション | 約70GB | 約10% |
| デバイスID | クラスタリング | 約70GB | 約10% |
| 1か月 + デバイスID | パーティション + クラスタリング | 約6GB | 1%未満 |

どちらか一方だけでは10%程度で、両方を指定すると1%を下回りました。

## 3. カラムを指定した場合

1か月の条件はそのままで、`SELECT`するカラムを変えました。

| 参照したカラム | スキャン量 |
|---|---|
| `SELECT *` | 約70GB |
| すべてのカラムを1つずつ記述 | 約70GB |
| `SELECT *` + `LIMIT 10` | 約70GB |
| 必要な3つだけ記述 | 約8GB |

名前を1つずつ書いても、すべて書けば`*`と同じでした。`LIMIT`を付けても減らず、読み取るカラムの数を減らしたときにスキャン量が減りました。

3つのカラムにデバイスIDの条件も加えると、1GBを下回りました。

## 4. 同じ条件でも書き方によって変わった

冒頭の2つの条件に、カラムを変換しない条件を加えて比較しました。

| パーティションカラムの条件 | スキャン量 |
|---|---|
| `logged_at >= '2026-11-01' AND logged_at < '2026-12-01'` | 約70GB |
| `DATE(logged_at) BETWEEN '2026-11-01' AND '2026-11-30'` | 約70GB |
| `FORMAT_TIMESTAMP('%Y-%m', logged_at) = '2026-11'` | 約730GB |

`DATE()`に変換した条件は、カラムをそのまま使った条件と同じでした。文字列に変換した条件は、2章の条件なしの場合と同じ量でした。

クラスタリングカラムも同様でした。1か月の条件にデバイスIDを加えた場合です。

| クラスタリングカラムの条件 | スキャン量 |
|---|---|
| `device_id = '1234567890'` | 約6GB |
| `CAST(device_id AS INT64) = 1234567890` | 約70GB |

カラムの型を変換して比較すると、デバイスIDの条件がない場合と同じになりました。

## 5. Athenaと比べると

BigQueryを使う前は、主にAthenaを使っていました。Athenaもスキャン量で料金が決まり、パーティションで読み取る範囲を減らす点は同じです。違うのは、データの置き場所です。

BigQueryでは、Dremelというエンジンがクエリを処理し、内部テーブルのデータはGoogleのストレージシステムであるColossusに保管されます。保存場所はBigQueryが管理するため、利用者はテーブルを定義するだけで済みます。

Athenaエンジンバージョン3は、オープンソースのSQLエンジンであるTrinoをベースにしています。Trinoは自身ではデータを保管せず、別の場所にあるデータを読み取って処理します。そのため、データはユーザーのS3にファイルとして置かれ、テーブルはそのファイルの場所と構造を指します。パーティションも、ファイルをどのパスに置くかで決まります。

| | Athena（S3ファイルベースのテーブル） | BigQuery（内部テーブル） |
|---|---|---|
| クエリエンジン | Trinoベース（エンジンバージョン3） | Dremel |
| データの場所 | ユーザーのS3バケット | BigQueryのストレージ（Colossus） |
| パーティション | S3のフォルダパスで分ける | テーブル定義で指定 |
| パーティション内でさらに減らす方法 | バケット化 | クラスタリング |
| データを入れるとき | 取り込みジョブがパスのルールに合わせる | テーブルに入れると分割して保存される |

AthenaでもIcebergテーブルを使えば、パーティションをテーブル定義で指定できます。ファイルは同じくS3に保存されますが、どのファイルがどのパーティションに属するかはテーブルのメタデータに記録されるため、取り込み時にパスを合わせる必要がありません。

## 6. まとめ

今回使った約730GBのログテーブルでの結果です。条件とカラムを1つずつ加えたときのスキャン量と、クエリを1回実行したときの料金をまとめました。無料枠は含めていません。

| クエリ | スキャン量 | 東京 | アイオワ |
|---|---|---|---|
| 条件なしで全カラム（テーブル全体） | 約730GB | 約5ドル | 約4.2ドル |
| + 1か月の条件 | 約70GB | 約0.5ドル | 約0.4ドル |
| + デバイスIDの条件 | 約6GB | 約0.04ドル | 約0.03ドル |
| + 必要な3カラムのみ | 1GB未満 | 0.01ドル未満 | 0.01ドル未満 |

## おわりに

同じテーブルでも、条件とカラムによってスキャン量は約730GBから1GB未満まで変わりました。パーティションとクラスタリングを設定していても、カラムを変換して比較すると適用されない場合がありました。

## 参考資料

- [BigQueryの料金](https://cloud.google.com/bigquery/pricing?hl=ja)
- [パーティション分割テーブルの概要 | BigQuery](https://docs.cloud.google.com/bigquery/docs/partitioned-tables?hl=ja)
- [クラスタ化テーブルの概要 | BigQuery](https://docs.cloud.google.com/bigquery/docs/clustered-tables?hl=ja)
- [Separation of storage and compute in BigQuery | Google Cloud Blog](https://cloud.google.com/blog/products/bigquery/separation-of-storage-and-compute-in-bigquery)
- [Athenaエンジンバージョン3 | Amazon Athena](https://docs.aws.amazon.com/ja_jp/athena/latest/ug/engine-versions-reference-0003.html)
- [パーティショニングとバケット化を使用する | Amazon Athena](https://docs.aws.amazon.com/ja_jp/athena/latest/ug/ctas-partitioning-and-bucketing.html)
- [Create Iceberg tables | Amazon Athena](https://docs.aws.amazon.com/athena/latest/ug/querying-iceberg-creating-tables.html)

最後まで読んでいただき、ありがとうございました。
