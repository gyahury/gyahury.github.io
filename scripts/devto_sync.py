"""Publish English posts to dev.to.

Reads  src/content/posts/<slug>/en.md
Takes  posts with `draft: false` and `syndicate.devto: true`
Creates the article on dev.to, or updates it if an article with the same
title already exists (changing the title creates a new article). Needs the DEVTO_API_KEY environment variable.
Run with --dry-run to print what would be sent without calling the API.
"""
import json
import os
import re
import sys
import urllib.request
from pathlib import Path

POSTS = Path(__file__).resolve().parent.parent / "src/content/posts"
API = "https://dev.to/api"
DRY = "--dry-run" in sys.argv


def parse(text):
    m = re.match(r"^---\n(.*?)\n---\n(.*)$", text, re.S)
    if not m:
        return None, text
    meta, section = {}, None
    for line in m.group(1).splitlines():
        if not line.strip():
            continue
        indented = line.startswith((" ", "\t"))
        key, _, value = line.strip().partition(":")
        value = value.strip()
        if indented and section is not None:
            meta[section][key] = value
            continue
        if value == "":
            section = key
            meta[key] = {}
        else:
            section = None
            meta[key] = value
    return meta, m.group(2)


def unquote(v):
    return v[1:-1] if len(v) >= 2 and v[0] == v[-1] and v[0] in "\"'" else v


def tags(v):
    v = v.strip().strip("[]")
    out = [re.sub(r"[^a-z0-9]", "", unquote(t.strip()).lower()) for t in v.split(",")]
    return [t for t in out if t][:4]


def call(method, path, payload=None):
    req = urllib.request.Request(
        API + path,
        method=method,
        data=json.dumps(payload).encode() if payload is not None else None,
        headers={
            "api-key": os.environ["DEVTO_API_KEY"],
            "Content-Type": "application/json",
            "Accept": "application/vnd.forem.api-v1+json",
            "User-Agent": "gyahury-blog-sync",
        },
    )
    with urllib.request.urlopen(req) as res:
        return json.loads(res.read() or "null")


def my_articles():
    found, page = {}, 1
    while True:
        batch = call("GET", f"/articles/me/all?per_page=100&page={page}")
        if not batch:
            return found
        for a in batch:
            found[a["title"]] = a["id"]
        page += 1


def main():
    existing = {} if DRY else my_articles()
    for src in sorted(POSTS.glob("*/en.md")):
        meta, body = parse(src.read_text(encoding="utf-8"))
        if not meta:
            continue
        syn = meta.get("syndicate") or {}
        if meta.get("draft", "false") == "true" or syn.get("devto") != "true":
            continue
        slug = src.parent.name
        article = {
            "title": unquote(meta["title"]),
            "body_markdown": body.lstrip("\n"),
            "published": True,
            "tags": tags(meta.get("tags", "[]")),
            "description": unquote(meta.get("description", "")),
        }
        art_id = existing.get(article["title"])
        if DRY:
            info = {k: v for k, v in article.items() if k != "body_markdown"}
            print(json.dumps({"action": "update" if art_id else "create", **info}, ensure_ascii=False, indent=2))
            continue
        if art_id:
            res = call("PUT", f"/articles/{art_id}", {"article": article})
            print(f"updated {slug}: {res.get('url')}")
        else:
            res = call("POST", "/articles", {"article": article})
            print(f"created {slug}: {res.get('url')}")


if __name__ == "__main__":
    main()
