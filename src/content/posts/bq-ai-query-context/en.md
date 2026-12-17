---
title: "What AI looks at when it queries BigQuery"
description: "Cases where letting AI aggregate BigQuery data gave wrong numbers, and what I set in place: column descriptions, dataset manuals, and limits on how much a query can read."
date: 2026-12-17
tags: [bigquery, gcp, ai, dataengineering]
type: blog
draft: false
syndicate:
  devto: true
---

Hi, I'm gyahury, a data engineer who builds and runs data pipelines on BigQuery.

At work, I run an environment where people can query and aggregate BigQuery data through AI. You ask a question in plain language, and the AI finds the tables, writes the query, and summarizes the result.

A few times after we started, the queries ran fine but the numbers didn't add up. When I checked, the AI had read the meaning of a column differently.

## 1. When the numbers came out wrong

There were two cases.

**Time zone**

The order time column is stored in UTC. When asked for "yesterday's order count," the AI cut the date without specifying a time zone, so the result covered a UTC day. In Japan time, that runs from 9 a.m. to 9 a.m. the next day.

**Calculation**

The order amount column includes tax. Sales are reported without tax, but the AI summed the order amount as is and returned it as sales. The query and the result both looked natural, so it was hard to notice from the numbers alone.

Neither case raised a query error.

## 2. What the AI looks at

When the AI writes a query, it can see table names, column names, data types, and descriptions.

Names and types only tell you that a column holds a date and time, or a number. Which time zone it's in, whether tax is included, and how a metric is defined don't show up in names or types. People pick these up on the job, but the AI can't know them unless they're written down.

## 3. Helping the AI read the meaning correctly

### Writing how to handle a column in its description

In each column description, I wrote not only what the column is but also how to treat it when aggregating.

```sql
CREATE OR REPLACE TABLE mart.orders (
  ordered_at TIMESTAMP OPTIONS (
    description = 'Order time (UTC). For daily aggregation, use the Japan date: DATE(ordered_at, "Asia/Tokyo")'
  ),
  amount INT64 OPTIONS (
    description = 'Order amount (tax included). For sales, use the amount without tax, using the rate in tax_rate'
  ),
  tax_rate NUMERIC OPTIONS (
    description = 'Tax rate at the time of the order'
  )
);
```

### A manual for every dataset

Things that don't fit in a single column went into a manual for each dataset. I wrote one for every dataset I built, covering:

- The list of tables and what each one is for
- How the tables relate and which keys to join on
- Aggregation rules such as time zones, amounts, and metric definitions
- Example queries for common aggregations
- Tables and columns not to use

When I hand querying to the AI, I have it read this manual as well.

Since putting the descriptions and manuals in place, the same kind of wrong aggregation hasn't come up again.

## 4. Limiting how much is read

Queries the AI writes run without a person checking them first. Even when the result is correct, a query can read a wider range than needed, so I put limits in place at four levels.

### Maximum bytes per query

I set an upper limit on the bytes a query can process. A query that would go over the limit doesn't run and ends with an error.

```bash
bq query --use_legacy_sql=false --maximum_bytes_billed=<max bytes> 'SELECT ...'
```

### Daily usage per user

In the project's quotas, I set how much each user can process per day. This covers the case where each query stays under the limit but runs many times.

### Requiring a partition filter

For large tables partitioned by date, I set them to reject queries that don't filter on the partition.

```sql
ALTER TABLE mart.orders
SET OPTIONS (require_partition_filter = TRUE);
```

### Rules in the manual

Separately from the settings, I wrote rules for writing queries in the manual.

- Always include a date range
- List the columns you need instead of `SELECT *`
- Use aggregate tables before the source tables when they exist

## 5. Summary

| Target | What names and types didn't tell | Where I wrote it down |
|---|---|---|
| Daily aggregation | The stored time zone | Column description |
| Sales amount | Whether tax is included | Column description |
| Metric definitions, table joins | Business rules | Dataset manual |
| Wide-range queries | The need to narrow dates and columns | Per-query byte limit, per-user quota, required partition filter, manual |

## Wrapping up

As AI started writing queries, writing down in documents and settings what people used to judge on their own has become part of a data engineer's job, at least in my case. Column descriptions and manuals help not only the AI but also anyone looking at the data for the first time, so I think it's worth writing them together with the table whenever you create a new dataset.

## References

- [Specify a schema](https://cloud.google.com/bigquery/docs/schemas)
- [Date functions](https://cloud.google.com/bigquery/docs/reference/standard-sql/date_functions)
- [Estimate and control costs](https://cloud.google.com/bigquery/docs/best-practices-costs)
- [Create custom query quotas](https://cloud.google.com/bigquery/docs/custom-quotas)
- [Manage partitioned tables](https://cloud.google.com/bigquery/docs/managing-partitioned-tables)

Thanks for reading.
