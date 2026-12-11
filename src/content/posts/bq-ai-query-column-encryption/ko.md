---
title: "AI로 BigQuery를 조회해도 괜찮을까: 컬럼 암호화와 키 권한"
description: "AI 도구가 BigQuery를 조회할 때 무엇이 보이는지를 계정의 권한별로 나눠 보고, 컬럼 암호화와 키 권한으로 중요 정보를 가리는 방식을 정리했습니다."
date: 2026-12-12
tags: [bigquery, gcp, security, ai]
type: blog
draft: false
---

안녕하세요. BigQuery 기반의 데이터 파이프라인을 개발하고 운영하는 데이터 엔지니어 gyahury입니다.

AI 도구로 데이터를 조회할 때 무엇까지 보여도 되는지는, 요즘 자주 이야기되는 주제입니다. AI 도구에 BigQuery 조회를 맡기면 편리하지만, 한 가지가 걸립니다. 테이블에 있는 중요 정보도 AI에게 그대로 보이는 것 아닐까 하는 점입니다.

AI가 BigQuery에 MCP로 접근하든 Google Cloud SDK의 bq 명령으로 접근하든, 보는 것은 BigQuery에 저장된 데이터이고, 그중에서도 쿼리로 조회된 값입니다. (BigQuery를 기준으로 썼지만, 다른 데이터 시스템에서도 구조는 비슷하다고 생각합니다.) 그래서 「AI가 무엇을 보는가」는 「AI가 쓰는 계정으로 조회하면 무엇이 나오는가」와 같은 질문이 됩니다. 경우를 나눠서 보겠습니다.

## 1. 평문 컬럼은 조회 권한만 있으면 그대로 나온다

```sql
SELECT customer_id, email FROM mart.customers LIMIT 2;
```

| customer_id | email |
|---|---|
| 1001 | alice@example.com |
| 1002 | bob@example.com |

조회 권한이 있는 계정이라면 사람이든 AI 도구든 같은 결과를 받습니다. AI 도구 쪽에서 「이 컬럼은 보지 마」라고 설정하더라도, 값 자체는 이미 조회 결과에 담겨 있습니다.

## 2. 컬럼을 암호화하면 같은 조회에서 암호문만 나온다

BigQuery의 AEAD 암호화 함수로 컬럼을 암호화해서 저장해 두면, 같은 계정으로 같은 테이블을 조회해도 결과가 달라집니다.

```sql
SELECT customer_id, email_enc FROM mart.customers LIMIT 2;
```

| customer_id | email_enc |
|---|---|
| 1001 | AXq3kPz9…(암호문) |
| 1002 | AXq3kQm2…(암호문) |

나머지 컬럼은 그대로 조회되기 때문에, 중요 정보만 가린 채로 분석이나 AI 조회에 쓸 수 있습니다.

## 3. 키셋을 읽을 수 있어도 KMS 권한이 없으면 복호화되지 않는다

평문을 보려면 쿼리에서 키를 지정해 복호화 함수를 호출해야 합니다.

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

여기서 키셋을 평문 그대로 보관하면, 키셋을 읽을 수 있는 계정은 곧 복호화도 할 수 있습니다. 그래서 키셋은 Cloud KMS 키로 한 번 더 암호화한(래핑한) 상태로 둡니다. 데이터를 암호화하는 키(DEK)를 다른 키(KEK)로 감싸는 봉투 암호화 방식입니다.

쿼리를 실행하면 BigQuery가 Cloud KMS를 호출해 래핑된 DEK를 풀고, 그 키로 데이터를 복호화합니다. 풀린 DEK는 쿼리가 실행되는 동안만 메모리에 있다가 폐기됩니다.

이 호출은 쿼리를 실행한 계정의 권한으로 이루어집니다. 래핑된 키셋을 가지고 있어도 KMS 키에 대한 권한이 없는 계정에서는 위 쿼리가 실행되지 않습니다.

## 4. 세 가지 권한이 모두 있는 계정에서만 평문이 나온다

같은 복호화 쿼리를 KMS 키 권한까지 있는 계정으로 실행하면 평문이 나옵니다.

| customer_id | email |
|---|---|
| 1001 | alice@example.com |
| 1002 | bob@example.com |

## 참고: 정책 태그로 가리는 방법

컬럼을 가리는 방법은 암호화 말고도 있습니다. BigQuery에서는 컬럼에 정책 태그를 붙여, 조회하는 시점에 계정의 권한을 확인하도록 할 수 있습니다. 여기에 데이터 마스킹을 함께 쓰면 실제 값 대신 NULL이나 기본값, 해시값이 나오게 할 수도 있습니다. 이 경우에도 쿼리를 실행한 계정의 역할에 따라 결과가 달라지기 때문에, AI가 쓰는 계정의 권한을 어떻게 두느냐가 기준이 된다는 점은 같습니다.

두 방법의 차이는 값이 저장된 형태입니다. 정책 태그는 값은 그대로 두고 조회할 때 가리는 방식이고, 암호화는 값 자체를 암호문으로 저장하는 방식입니다. 이 글에서는 암호화 쪽을 기준으로 정리했습니다.

## 정리: 계정의 권한에 따라 보이는 것

| 계정이 가진 권한 | 조회 결과 |
|---|---|
| 테이블 조회 | 암호문 |
| 테이블 조회 + 래핑된 키셋 | 복호화 쿼리가 실행되지 않음 |
| 테이블 조회 + 래핑된 키셋 + KMS 키 | 평문 |

Google Cloud 문서에서도 이 방식의 용도로, 테이블 권한과 암호화 키 권한이 모두 있어야 평문을 읽을 수 있는 「이중 액세스 제어」를 들고 있습니다.

그래서 데이터를 분석하거나 AI 도구로 조회하는 계정에는 테이블 조회 권한만 두고, 키셋과 KMS 권한은 복호화가 필요한 작업의 서비스 계정에만 부여하는 것이 좋다고 생각합니다. 서비스 계정을 작업별로 나눠 두었다면([이전 글](/ko/posts/gcp-service-account-per-job/)) 복호화 권한을 어느 계정에 둘지도 그 연장선에서 정할 수 있습니다.

## 마치며

AI로 BigQuery를 조회하게 할 때는, AI가 쓰는 계정을 무엇으로 두고 그 계정의 권한을 어떻게 설정하는지가 중요하다고 느끼고 있습니다. 위에서 본 암호화 방식을 쓰면, AI에게 조회를 맡기더라도 중요 정보는 드러나지 않게 할 수 있습니다.

## 참고 자료

- [Column-level encryption with Cloud KMS](https://docs.cloud.google.com/bigquery/docs/column-key-encrypt)
- [AEAD encryption concepts](https://docs.cloud.google.com/bigquery/docs/aead-encryption-concepts)
- [Introduction to column-level access control](https://docs.cloud.google.com/bigquery/docs/column-level-security-intro)
- [Introduction to data masking](https://docs.cloud.google.com/bigquery/docs/column-data-masking-intro)

긴 글 읽어 주셔서 감사합니다.
