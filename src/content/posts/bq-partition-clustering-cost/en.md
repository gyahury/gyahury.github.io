---
title: "Same month, 10x the cost: BigQuery partitioning and clustering"
description: "I changed the conditions and columns on a partitioned and clustered table and compared the estimated bytes scanned and the price."
date: 2026-12-23
tags: [bigquery, athena, gcp, dataengineering]
type: blog
draft: false
syndicate:
  devto: true
---

Hi, I'm gyahury, a data engineer who builds and runs data pipelines on BigQuery.

These two conditions both select the same month, November 2026.

```sql
WHERE DATE(logged_at) BETWEEN '2026-11-01' AND '2026-11-30'
WHERE FORMAT_TIMESTAMP('%Y-%m', logged_at) = '2026-11'
```

On a log table of about 730 GB, the first came out at about 70 GB, while the second read the whole table. The second condition converts the date to a string before comparing it, so the date partitions weren't used. At Tokyo region prices, that is about $0.50 versus about $5 per run.

BigQuery on-demand pricing is based on how much data a query reads. As of December 2026, the price per TiB is as follows, and the first 1 TiB each month is free.

| Region | Price per TiB |
|---|---|
| Tokyo (asia-northeast1) | $7.50 |
| Iowa (us-central1) | $6.25 |

Partitioning and clustering are settings that reduce the amount read. Using this log table, which has both, I changed the conditions and columns and compared the estimated bytes scanned.

## 1. The table I used

It's a log table of about 730 GB with a little over 20 columns. It is partitioned by day on a timestamp column and clustered by device ID. Table and column names have been replaced with examples.

```sql
CREATE TABLE mart.device_logs ( ... )
PARTITION BY DATE(logged_at)
CLUSTER BY device_id;
```

## 2. How the scan changed with each condition

I kept `SELECT *` and changed only the condition.

| Condition | Setting used | Scanned | Compared with no condition |
|---|---|---|---|
| None (whole table) | - | About 730 GB | 100% |
| One month | Partitioning | About 70 GB | About 10% |
| Device ID | Clustering | About 70 GB | About 10% |
| One month + device ID | Partitioning + clustering | About 6 GB | Under 1% |

Either condition alone brought the scan down to around 10%. Together, they brought it below 1%.

## 3. Selecting specific columns

I kept the one-month condition and changed the columns in `SELECT`.

| Columns selected | Scanned |
|---|---|
| `SELECT *` | About 70 GB |
| Every column listed by name | About 70 GB |
| `SELECT *` + `LIMIT 10` | About 70 GB |
| Only the 3 columns needed | About 8 GB |

Listing every column by name gave the same result as `*`. Adding `LIMIT` didn't reduce the scan either. It went down when the query read fewer columns.

Adding the device ID condition to the 3-column query brought it under 1 GB.

## 4. The way a condition is written also mattered

I compared the two conditions from the beginning with one that leaves the column as is.

| Condition on the partitioning column | Scanned |
|---|---|
| `logged_at >= '2026-11-01' AND logged_at < '2026-12-01'` | About 70 GB |
| `DATE(logged_at) BETWEEN '2026-11-01' AND '2026-11-30'` | About 70 GB |
| `FORMAT_TIMESTAMP('%Y-%m', logged_at) = '2026-11'` | About 730 GB |

The `DATE()` condition matched the one that used the column directly. The string condition read the same amount as having no condition in section 2.

The clustering column behaved in a similar way. Here I added a device ID to the one-month condition.

| Condition on the clustering column | Scanned |
|---|---|
| `device_id = '1234567890'` | About 6 GB |
| `CAST(device_id AS INT64) = 1234567890` | About 70 GB |

With the column cast to another type, the scan was the same as without the device ID condition.

## 5. Compared with Athena

Before BigQuery, I mainly used Athena. It also charges by the amount scanned, and partitions narrow down what is read in the same way. The difference is where the data lives.

In BigQuery, an engine called Dremel runs the query, and data in native tables is kept in Colossus, Google's storage system. BigQuery manages where the data is stored, so you only need to define the table.

Athena engine version 3 is based on Trino, an open-source SQL engine. Trino doesn't store data itself. It reads and processes data that lives elsewhere. So the data sits in your S3 bucket as files, and a table points to their location and structure. Partitions are also determined by the path where the files are placed.

| | Athena (tables on S3 files) | BigQuery (native tables) |
|---|---|---|
| Query engine | Based on Trino (engine version 3) | Dremel |
| Where the data is | Your S3 bucket | BigQuery storage (Colossus) |
| Partitions | Split by S3 folder path | Set in the table definition |
| Narrowing further within a partition | Bucketing | Clustering |
| When loading data | The load job follows the path rules | Data is split as it goes into the table |

With Iceberg tables, Athena can also take partitions from the table definition. The files are still stored in S3, but the table's metadata records which file belongs to which partition, so the load job doesn't need to match a path layout.

## 6. Summary

These results are for the log table of about 730 GB used here. The table shows the bytes scanned as I added each condition and column change, with the price of running the query once. The free tier is not included.

| Query | Scanned | Tokyo | Iowa |
|---|---|---|---|
| All columns, no condition (whole table) | About 730 GB | About $5 | About $4.20 |
| + one-month condition | About 70 GB | About $0.50 | About $0.40 |
| + device ID condition | About 6 GB | About $0.04 | About $0.03 |
| + only the 3 columns needed | Under 1 GB | Under $0.01 | Under $0.01 |

## Wrapping up

On the same table, the scan ranged from about 730 GB to under 1 GB depending on the conditions and columns. Even with partitioning and clustering in place, there were cases where they weren't used because the column was converted before the comparison.

## References

- [BigQuery pricing](https://cloud.google.com/bigquery/pricing)
- [Introduction to partitioned tables | BigQuery](https://docs.cloud.google.com/bigquery/docs/partitioned-tables)
- [Introduction to clustered tables | BigQuery](https://docs.cloud.google.com/bigquery/docs/clustered-tables)
- [Separation of storage and compute in BigQuery | Google Cloud Blog](https://cloud.google.com/blog/products/bigquery/separation-of-storage-and-compute-in-bigquery)
- [Athena engine version 3 | Amazon Athena](https://docs.aws.amazon.com/athena/latest/ug/engine-versions-reference-0003.html)
- [Use partitioning and bucketing | Amazon Athena](https://docs.aws.amazon.com/athena/latest/ug/ctas-partitioning-and-bucketing.html)
- [Create Iceberg tables | Amazon Athena](https://docs.aws.amazon.com/athena/latest/ug/querying-iceberg-creating-tables.html)

Thanks for reading.
