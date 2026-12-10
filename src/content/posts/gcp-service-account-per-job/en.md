---
title: "Splitting a shared service account by job to organize permissions"
description: "How I reorganized permissions that had piled up on one service account into per-job accounts scoped at the dataset level, following Google Cloud's best practices."
date: 2026-12-10
tags: [gcp, iam, bigquery]
type: blog
draft: false
syndicate:
  devto: true
---

Hi, I'm gyahury, a data engineer who builds and runs data pipelines on BigQuery.

Working with GCP, I've come to feel that how you structure permission management as a whole matters more than setting each permission one by one. At the center of that structure are service accounts.

## 1. From one account to one account per job

When we first adopted BigQuery, we worked through a variety of jobs while testing them around a single service account. As the number of jobs grew, permissions for many different jobs gradually piled up on that one account.

When deciding how to clean this up, I referred to Google Cloud's best practices for service accounts. The documentation recommends creating separate service accounts for each purpose, and explains that when multiple workloads share one account, their access needs diverge over time, so the account ends up being granted more and more permissions. That was exactly our situation, so instead of adjusting permissions one at a time, I decided to rebuild the account structure in line with the recommendations.

## 2. One account per job, scoped at the dataset level

Based on the recommendations, I set two rules. Each data job gets its own service account, and following the principle of granting roles at the smallest scope needed, permissions are scoped mainly at the dataset level.

Rather than creating new permissions, I split the permissions the existing account already had and moved them to each job's account, only as much as each job was actually using. The running batch jobs were moved to their new accounts one by one, and after each move I ran them to confirm they worked.

Along the way, I also found permissions set up outside IAM using the service account's email address, such as shared spreadsheets and registrations in external APIs. I updated those to match each job's new account as well.

## Wrapping up

With one account per job and permissions scoped at the dataset level, the starting point for deciding permissions shifted from the account to the job. Once it's clear which datasets a job works with, its account and permissions can be decided by the same rules.

Having a structure built around service accounts also made it clear, when adjusting individual permissions later, which account and which scope to look at.

## References

- [Best practices for using service accounts](https://cloud.google.com/iam/docs/best-practices-service-accounts)
- [Use IAM securely](https://cloud.google.com/iam/docs/using-iam-securely)

Thanks for reading.
