---
title: "BigQuery view column descriptions disappear every time you edit the view"
description: "I tested which kinds of view edits reset column descriptions in BigQuery, and how I keep them from disappearing."
date: 2026-12-07
tags: [bigquery, gcp, sql]
type: blog
draft: false
syndicate:
  devto: true
---

Hi, I'm gyahury, a data engineer who builds and runs data pipelines on BigQuery.

When we rolled out BigQuery at work, I often shared processed views instead of exposing the raw tables directly. I add a description to each column in those views so people can understand what a column means without having to ask. Then one day, all of those descriptions were gone. In this post I'll go through the cases I tested to see when descriptions disappear, and the approach I use to keep them.

## 1. The problem: I only changed one condition

Someone asked me to add a condition to one of the views we use internally. The change took a minute and the results looked fine. A few days later I opened the view again, and every column description was empty.

## 2. The cause: editing a view means recreating it

Editing a view's SQL ultimately means redefining the view with `CREATE OR REPLACE VIEW`. If the new definition doesn't include descriptions, the ones you added before don't survive.

The tricky part is that this is easy to miss. A view feels like something you "just tweak," so it's easy to forget that a one-line change actually rebuilds the whole view. And views tend to get change requests more often than tables, which means more chances for the descriptions to disappear.

## 3. Testing when descriptions disappear

Before deciding how to handle it, I wanted to know exactly how BigQuery behaves. I created one table with column descriptions and a few views that read from it, then checked the `description` column in `INFORMATION_SCHEMA.COLUMN_FIELD_PATHS`.

| Case | Result |
|---|---|
| The base table has descriptions; the view is defined without them | Lost |
| A view with descriptions is changed with `CREATE OR REPLACE VIEW` | Lost |
| Only the query of a view with descriptions is changed via the API (`bq update --view`) | Lost |
| The view is redefined with `OPTIONS(description)` in its column list | Kept |

First, a view does not inherit descriptions from its base table. Even if your tables are well documented, you need to write descriptions for the view separately.

The third case gave the same result. It wasn't recreating the view, just updating the query of an existing one, but once the query changed, the view's schema was recomputed and the descriptions were reset along with it. In the end, no matter how I edited the view, changing the query wiped the descriptions. The only way to change the query and keep the descriptions was to write them inside the definition.

## 4. My approach: write the descriptions in the definition

You can restore lost descriptions. After editing a view, you can add them back with `ALTER VIEW ... ALTER COLUMN ... SET OPTIONS`. But that means remembering to do it every single time, and if you forget once, you're back where you started. I didn't feel comfortable relying on that.

So I write the descriptions inside the SQL that defines the view. `CREATE OR REPLACE VIEW` accepts a column list, and each column can take `OPTIONS(description)`. In a view's column list, you don't specify types, only names and options.

```sql
CREATE OR REPLACE VIEW `dataset.v_sample` (
  id   OPTIONS (description = 'Unique ID'),
  name OPTIONS (description = 'Name')
)
AS
SELECT id, name FROM `dataset.sample`;
```

This way, no matter how many times the view changes, the descriptions are redefined with it. There's nothing extra to remember when editing, and this SQL becomes the single source of truth for the descriptions. I use the same approach for tables that are rebuilt daily, so for both tables and views there's only one rule to remember: the descriptions live in the definition SQL.

## 5. What's left

For views with many columns, the definition SQL gets long, and changing a single description still means redefining the view. If you also keep a separate column specification document, you have to keep the document and the SQL in sync. Next, I'd like to generate the SQL from the specification so only one of them needs to be maintained.

## Wrapping up

Queries still run without column descriptions, so when they disappear, nobody notices for a while. Views in particular lose them quietly because they get small edits so often. As more people use the data, whether the descriptions are still there affects whether they can trust it. If you have views that change often, consider writing the descriptions into the definition itself.

## References

- [CREATE VIEW statement (Data definition language in GoogleSQL)](https://cloud.google.com/bigquery/docs/reference/standard-sql/data-definition-language#create_view_statement)
- [Create logical views](https://cloud.google.com/bigquery/docs/views)
- [INFORMATION_SCHEMA.COLUMN_FIELD_PATHS view](https://cloud.google.com/bigquery/docs/information-schema-column-field-paths)

Thanks for reading.
