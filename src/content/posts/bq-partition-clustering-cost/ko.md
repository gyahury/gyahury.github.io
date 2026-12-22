---
title: "같은 한 달을 조회했는데 비용이 10배: BigQuery 파티션과 클러스터링"
description: "파티션과 클러스터링이 적용된 테이블에서 조건과 컬럼을 바꿔 가며 예상 스캔량과 요금을 비교했습니다."
date: 2026-12-23
tags: [bigquery, athena, gcp, dataengineering]
type: blog
draft: false
---

안녕하세요. BigQuery 기반의 데이터 파이프라인을 개발하고 운영하는 데이터 엔지니어 gyahury입니다.

아래 두 조건은 똑같이 2026년 11월 한 달을 조회합니다.

```sql
WHERE DATE(logged_at) BETWEEN '2026-11-01' AND '2026-11-30'
WHERE FORMAT_TIMESTAMP('%Y-%m', logged_at) = '2026-11'
```

약 730GB인 로그 테이블에서 첫 번째는 약 70GB, 두 번째는 테이블 전체를 읽는 것으로 나왔습니다. 두 번째 조건은 날짜를 문자열로 바꿔서 비교하기 때문에, 날짜로 나눠 둔 파티션이 적용되지 않았습니다. 도쿄 리전 요금으로는 한 번에 약 0.5달러와 약 5달러입니다.

BigQuery 온디맨드 요금은 이렇게 쿼리가 읽은 양으로 정해집니다. 2026년 12월 기준 1TiB당 가격은 아래와 같고, 매월 1TiB까지는 무료입니다.

| 리전 | 1TiB당 가격 |
|---|---|
| 도쿄 (asia-northeast1) | 7.50달러 |
| 아이오와 (us-central1) | 6.25달러 |

파티션과 클러스터링은 이 읽는 양을 줄이는 설정입니다. 두 설정이 적용된 이 로그 테이블을 두고, 조건과 컬럼을 바꿔 가며 예상 스캔량을 비교했습니다.

## 1. 비교에 사용한 테이블

약 730GB, 컬럼이 20여 개인 로그 테이블입니다. 시각 컬럼을 일 단위로 파티션하고, 기기 ID로 클러스터링했습니다. 테이블과 컬럼 이름은 예시로 바꿨습니다.

```sql
CREATE TABLE mart.device_logs ( ... )
PARTITION BY DATE(logged_at)
CLUSTER BY device_id;
```

## 2. 조건에 따라 달라진 스캔량

`SELECT *`에 조건만 바꿨습니다.

| 조건 | 적용된 설정 | 스캔량 | 조건 없음 대비 |
|---|---|---|---|
| 없음 (테이블 전체) | - | 약 730GB | 100% |
| 한 달 | 파티션 | 약 70GB | 약 10% |
| 기기 ID | 클러스터링 | 약 70GB | 약 10% |
| 한 달 + 기기 ID | 파티션 + 클러스터링 | 약 6GB | 1% 미만 |

각각 하나만 걸었을 때는 10% 정도였고, 둘을 함께 걸자 1% 아래로 줄었습니다.

## 3. 컬럼을 지정했을 때

한 달 조건은 그대로 두고 `SELECT`하는 컬럼을 바꿨습니다.

| 조회한 컬럼 | 스캔량 |
|---|---|
| `SELECT *` | 약 70GB |
| 모든 컬럼을 하나씩 적음 | 약 70GB |
| `SELECT *` + `LIMIT 10` | 약 70GB |
| 필요한 3개만 적음 | 약 8GB |

이름을 하나씩 적어도 전부 적으면 `*`와 같았습니다. `LIMIT`을 붙여도 줄지 않았고, 읽는 컬럼의 수를 줄였을 때 스캔량이 줄었습니다.

3개 컬럼에 기기 ID 조건까지 더하면 1GB 아래로 줄었습니다.

## 4. 같은 조건도 쓰는 방법에 따라 달랐다

처음에 본 두 조건에, 컬럼을 변환하지 않은 조건을 더해 비교했습니다.

| 파티션 컬럼 조건 | 스캔량 |
|---|---|
| `logged_at >= '2026-11-01' AND logged_at < '2026-12-01'` | 약 70GB |
| `DATE(logged_at) BETWEEN '2026-11-01' AND '2026-11-30'` | 약 70GB |
| `FORMAT_TIMESTAMP('%Y-%m', logged_at) = '2026-11'` | 약 730GB |

`DATE()`로 바꾼 조건은 컬럼을 그대로 쓴 조건과 같았습니다. 문자열로 바꾼 조건은 2절에서 조건이 없을 때와 같은 양이었습니다.

클러스터링 컬럼도 비슷했습니다. 한 달 조건에 기기 ID를 더한 경우입니다.

| 클러스터링 컬럼 조건 | 스캔량 |
|---|---|
| `device_id = '1234567890'` | 약 6GB |
| `CAST(device_id AS INT64) = 1234567890` | 약 70GB |

컬럼의 타입을 바꿔 비교하자 기기 ID 조건이 없을 때와 같아졌습니다.

## 5. Athena와 비교하면

BigQuery를 쓰기 전에는 Athena를 주로 사용했습니다. Athena도 스캔한 양으로 요금이 정해지고, 파티션으로 읽는 범위를 줄이는 점은 같습니다. 다른 것은 데이터가 있는 곳입니다.

BigQuery에서는 Dremel이라는 엔진이 쿼리를 처리하고, 내부 테이블의 데이터는 Google의 저장 시스템인 Colossus에 보관됩니다. 저장 위치를 BigQuery가 관리하므로, 사용자는 테이블만 정의하면 됩니다.

Athena 엔진 버전 3은 오픈소스 SQL 엔진인 Trino를 기반으로 합니다. Trino는 데이터를 직접 보관하지 않고, 다른 곳에 있는 데이터를 읽어서 처리합니다. 그래서 데이터는 사용자의 S3에 파일로 있고, 테이블은 그 파일의 위치와 구조를 가리킵니다. 파티션도 파일을 어느 경로에 두는지로 정해집니다.

| | Athena (S3 파일 기반 테이블) | BigQuery (내부 테이블) |
|---|---|---|
| 쿼리 엔진 | Trino 기반 (엔진 버전 3) | Dremel |
| 데이터 위치 | 사용자의 S3 버킷 | BigQuery 저장소 (Colossus) |
| 파티션 | S3 폴더 경로로 나눔 | 테이블 정의에 지정 |
| 파티션 안에서 더 줄이기 | 버킷팅 | 클러스터링 |
| 데이터를 넣을 때 | 적재 작업이 경로 규칙을 맞춤 | 테이블에 넣으면 나뉘어 저장됨 |

Athena에서도 Iceberg 테이블을 쓰면 파티션을 테이블 정의에 지정할 수 있습니다. 파일은 똑같이 S3에 저장되지만, 어떤 파일이 어느 파티션에 속하는지는 테이블의 메타데이터에 기록되어 적재할 때 경로를 맞추지 않아도 됩니다.

## 6. 정리

이번에 사용한 약 730GB 로그 테이블 기준입니다. 조건과 컬럼을 하나씩 더했을 때의 스캔량과, 쿼리를 한 번 실행할 때의 요금을 정리했습니다. 무료 사용량은 반영하지 않았습니다.

| 쿼리 | 스캔량 | 도쿄 | 아이오와 |
|---|---|---|---|
| 조건 없이 전체 컬럼 (테이블 전체) | 약 730GB | 약 5달러 | 약 4.2달러 |
| + 한 달 조건 | 약 70GB | 약 0.5달러 | 약 0.4달러 |
| + 기기 ID 조건 | 약 6GB | 약 0.04달러 | 약 0.03달러 |
| + 필요한 컬럼 3개만 | 1GB 미만 | 0.01달러 미만 | 0.01달러 미만 |

## 마치며

같은 테이블에서도 조건과 컬럼에 따라 스캔량이 약 730GB에서 1GB 미만까지 달라졌습니다. 파티션과 클러스터링이 설정되어 있어도, 컬럼을 변환해서 비교하면 적용되지 않는 경우가 있었습니다.

## 참고 자료

- [BigQuery 요금](https://cloud.google.com/bigquery/pricing)
- [파티션을 나눈 테이블 소개 | BigQuery](https://docs.cloud.google.com/bigquery/docs/partitioned-tables)
- [클러스터링된 테이블 소개 | BigQuery](https://docs.cloud.google.com/bigquery/docs/clustered-tables)
- [Separation of storage and compute in BigQuery | Google Cloud Blog](https://cloud.google.com/blog/products/bigquery/separation-of-storage-and-compute-in-bigquery)
- [Athena engine version 3 | Amazon Athena](https://docs.aws.amazon.com/athena/latest/ug/engine-versions-reference-0003.html)
- [Use partitioning and bucketing | Amazon Athena](https://docs.aws.amazon.com/athena/latest/ug/ctas-partitioning-and-bucketing.html)
- [Create Iceberg tables | Amazon Athena](https://docs.aws.amazon.com/athena/latest/ug/querying-iceberg-creating-tables.html)

긴 글 읽어 주셔서 감사합니다.
