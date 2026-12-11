---
title: "Is it okay to let AI query BigQuery? Column encryption and key permissions"
description: "What an AI tool can see when it queries BigQuery, case by case by account permissions, and how column encryption and key permissions keep sensitive values hidden."
date: 2026-12-12
tags: [bigquery, gcp, security, ai]
type: blog
draft: false
syndicate:
  devto: true
---

Hi, I'm gyahury, a data engineer who builds and runs data pipelines on BigQuery.

How much an AI tool should be allowed to see when it queries data is a topic that comes up often these days. Letting an AI tool query BigQuery is convenient, but one thing gives me pause: wouldn't the sensitive values in a table be visible to the AI as they are?

Whether the AI reaches BigQuery through MCP or through the bq command in the Google Cloud SDK, what it sees is the data stored in BigQuery, and more precisely the values returned by a query. (I wrote this with BigQuery in mind, but I think the structure is similar in other data systems.) So "what does the AI see?" becomes the same question as "what comes back when you query with the account the AI uses?" Let's go through the cases.

## 1. A plaintext column comes back as is with only read access

```sql
SELECT customer_id, email FROM mart.customers LIMIT 2;
```

| customer_id | email |
|---|---|
| 1001 | alice@example.com |
| 1002 | bob@example.com |

Any account with read access gets the same result, whether a person or an AI tool is behind it. Even if the AI tool is told "don't look at this column", the value is already in the query result.

## 2. Encrypt the column, and the same query returns only ciphertext

If a column is stored encrypted with BigQuery's AEAD encryption functions, querying the same table with the same account gives a different result.

```sql
SELECT customer_id, email_enc FROM mart.customers LIMIT 2;
```

| customer_id | email_enc |
|---|---|
| 1001 | AXq3kPz9… (ciphertext) |
| 1002 | AXq3kQm2… (ciphertext) |

The other columns are still readable, so the table stays usable for analysis and AI queries with only the sensitive values hidden.

## 3. Reading the keyset is not enough without the KMS permission

To see the plaintext, the query has to call a decryption function with the key.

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

If the keyset is kept in plaintext, any account that can read the keyset can also decrypt. So the keyset is kept encrypted once more (wrapped) with a Cloud KMS key. This is envelope encryption: the key that encrypts the data (DEK) is wrapped by another key (KEK).

When the query runs, BigQuery calls Cloud KMS to unwrap the DEK and uses it to decrypt the data. The unwrapped DEK stays in memory only while the query runs and is then destroyed.

That call is made with the permissions of the account running the query. An account that holds the wrapped keyset but has no permission on the KMS key cannot run the query above.

## 4. Plaintext comes back only for an account with all three permissions

Running the same decryption query with an account that also has permission on the KMS key returns the plaintext.

| customer_id | email |
|---|---|
| 1001 | alice@example.com |
| 1002 | bob@example.com |

## Side note: hiding columns with policy tags

Encryption is not the only way to hide a column. In BigQuery you can attach a policy tag to a column so that the account's access is checked at query time. Combined with data masking, the query can return NULL, a default value or a hash in place of the real value. Here too, the result depends on the role of the account running the query, so the permissions of the account the AI uses are still what decides the outcome.

The difference between the two is the form in which the value is stored. Policy tags leave the value as it is and hide it at query time. Encryption stores the value itself as ciphertext. This post is organized around encryption.

## Summary: what each set of permissions sees

| Permissions the account has | Query result |
|---|---|
| Table read | Ciphertext |
| Table read + wrapped keyset | Decryption query does not run |
| Table read + wrapped keyset + KMS key | Plaintext |

The Google Cloud documentation also lists this as a use case: "dual access control", where reading plaintext requires permission on both the table and the encryption key.

For that reason, I think it works well to give accounts used for analysis or AI queries only table read access, and to grant the keyset and KMS permissions only to the service accounts of jobs that need to decrypt. If service accounts are already split by job ([previous post](/en/posts/gcp-service-account-per-job/)), deciding which account gets the decryption permission follows from the same structure.

## Wrapping up

When letting AI query BigQuery, I feel that what matters is which account the AI uses and how that account's permissions are set. With the encryption approach above, the AI can be given query access while the sensitive values stay hidden.

## References

- [Column-level encryption with Cloud KMS](https://docs.cloud.google.com/bigquery/docs/column-key-encrypt)
- [AEAD encryption concepts](https://docs.cloud.google.com/bigquery/docs/aead-encryption-concepts)
- [Introduction to column-level access control](https://docs.cloud.google.com/bigquery/docs/column-level-security-intro)
- [Introduction to data masking](https://docs.cloud.google.com/bigquery/docs/column-data-masking-intro)

Thanks for reading.
