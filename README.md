# gyahury.github.io

Personal tech blog — 日本語 / English / 한국어

Built with [Astro](https://astro.build) and deployed to GitHub Pages by GitHub Actions.

## Writing a post

One folder per post, one file per language:

```
src/content/posts/<slug>/ja.md
src/content/posts/<slug>/en.md   (optional)
src/content/posts/<slug>/ko.md   (optional)
```

Front matter:

```yaml
---
title: "記事タイトル"
description: "一行の説明"
date: 2026-12-10
tags: [bigquery, gcp]
type: blog        # blog | case | project
draft: true       # drafts are shown only in `npm run dev`
---
```

## Local development

```bash
npm install
npm run dev      # http://localhost:4321
npm run build    # output in dist/
```
