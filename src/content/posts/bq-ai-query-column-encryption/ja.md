---
title: "AIにBigQueryを参照させても大丈夫か：カラム暗号化と鍵の権限"
description: "AIツールがBigQueryを参照するときに何が見えるのかをアカウントの権限ごとに分けて確認し、カラム暗号化と鍵の権限で重要な情報を隠す方法をまとめました。"
date: 2026-12-12
tags: [bigquery, gcp, security, ai]
type: blog
draft: false
syndicate:
  zenn: true
  zenn_emoji: "🔑"
---

こんにちは。BigQueryを中心にデータパイプラインの開発・運用をしているデータエンジニアのgyahuryです。

AIツールでデータを参照するとき、どこまで見せてよいのかは、最近よく話題になるテーマです。AIツールにBigQueryの参照を任せると便利ですが、一つ気になる点があります。テーブルにある重要な情報も、AIにそのまま見えてしまうのではないか、という点です。

AIがBigQueryにMCPでアクセスしても、Google Cloud SDKのbqコマンドでアクセスしても、見ているのはBigQueryに保存されたデータであり、その中でもクエリで取得された値です。（BigQueryを基準に書いていますが、他のデータシステムでも構造は似ていると思います。）そのため「AIが何を見るのか」は「AIが使うアカウントで参照すると何が返るのか」と同じ問いになります。場合を分けて見ていきます。

## 1. 平文のカラムは、参照権限があればそのまま返る

```sql
SELECT customer_id, email FROM mart.customers LIMIT 2;
```

| customer_id | email |
|---|---|
| 1001 | alice@example.com |
| 1002 | bob@example.com |

参照権限のあるアカウントであれば、人でもAIツールでも同じ結果を受け取ります。AIツール側で「このカラムは見ないで」と設定しても、値そのものはすでにクエリ結果に含まれています。

## 2. カラムを暗号化すると、同じ参照でも暗号文だけが返る

BigQueryのAEAD暗号化関数でカラムを暗号化して保存しておくと、同じアカウントで同じテーブルを参照しても結果が変わります。

```sql
SELECT customer_id, email_enc FROM mart.customers LIMIT 2;
```

| customer_id | email_enc |
|---|---|
| 1001 | AXq3kPz9…（暗号文） |
| 1002 | AXq3kQm2…（暗号文） |

他のカラムはそのまま参照できるので、重要な情報だけを隠したまま、分析やAIでの参照に使えます。

## 3. キーセットを読めても、KMSの権限がなければ復号できない

平文を見るには、クエリで鍵を指定して復号関数を呼び出す必要があります。

```sql
SELECT
  customer_id,
  AEAD.DECRYPT_STRING(
    KEYS.KEYSET_CHAIN(@kms_key, @wrapped_keyset),
    email_enc,
    CAST(customer_id AS STRING)
  ) AS email
FROM mart.customers;
```

ここでキーセットを平文のまま保管すると、キーセットを読めるアカウントはそのまま復号もできてしまいます。そのため、キーセットはCloud KMSの鍵でもう一度暗号化した（ラップした）状態で置きます。データを暗号化する鍵（DEK）を別の鍵（KEK）で包む、エンベロープ暗号化の方式です。

クエリを実行すると、BigQueryがCloud KMSを呼び出してラップされたDEKを解き、その鍵でデータを復号します。解かれたDEKはクエリの実行中だけメモリ上にあり、その後破棄されます。

この呼び出しは、クエリを実行したアカウントの権限で行われます。ラップされたキーセットを持っていても、KMSの鍵に対する権限がないアカウントでは、上のクエリは実行されません。

## 4. 三つの権限がそろったアカウントでだけ平文が返る

同じ復号クエリを、KMSの鍵の権限まで持つアカウントで実行すると平文が返ります。

| customer_id | email |
|---|---|
| 1001 | alice@example.com |
| 1002 | bob@example.com |

## 参考：ポリシータグで隠す方法

カラムを隠す方法は暗号化以外にもあります。BigQueryではカラムにポリシータグを付けて、クエリの時点でアカウントの権限を確認させることができます。さらにデータマスキングを併用すると、実際の値の代わりにNULLやデフォルト値、ハッシュ値を返すこともできます。この場合もクエリを実行したアカウントのロールによって結果が変わるため、AIが使うアカウントの権限をどう置くかが基準になる点は同じです。

二つの方法の違いは、値が保存されている形です。ポリシータグは値をそのまま置いて参照時に隠す方式で、暗号化は値そのものを暗号文として保存する方式です。この記事では暗号化のほうを基準に整理しました。

## まとめ：アカウントの権限によって見えるもの

| アカウントが持つ権限 | 参照結果 |
|---|---|
| テーブルの参照 | 暗号文 |
| テーブルの参照 + ラップされたキーセット | 復号クエリが実行されない |
| テーブルの参照 + ラップされたキーセット + KMSの鍵 | 平文 |

Google Cloudのドキュメントでも、この方式の用途として、テーブルの権限と暗号鍵の権限の両方がなければ平文を読めない「二重のアクセス制御」が挙げられています。

そのため、データを分析したりAIツールで参照したりするアカウントにはテーブルの参照権限だけを置き、キーセットとKMSの権限は復号が必要なジョブのサービスアカウントにだけ付与するのがよいと考えています。サービスアカウントをジョブごとに分けていれば（[前の記事](/ja/posts/gcp-service-account-per-job/)）、復号の権限をどのアカウントに置くかも、その延長で決められます。

## おわりに

AIにBigQueryを参照させるときは、AIが使うアカウントを何にして、そのアカウントの権限をどう設定するかが大切だと感じています。上で見た暗号化の方式を使えば、AIに参照を任せても、重要な情報は表に出ないようにできます。

## 参考資料

- [Column-level encryption with Cloud KMS](https://docs.cloud.google.com/bigquery/docs/column-key-encrypt)
- [AEAD encryption concepts](https://docs.cloud.google.com/bigquery/docs/aead-encryption-concepts)
- [Introduction to column-level access control](https://docs.cloud.google.com/bigquery/docs/column-level-security-intro)
- [Introduction to data masking](https://docs.cloud.google.com/bigquery/docs/column-data-masking-intro)

最後まで読んでいただき、ありがとうございました。
