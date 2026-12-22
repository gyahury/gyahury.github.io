"""Publish English posts to dev.to.

Reads  src/content/posts/<slug>/en.md
Takes  posts with `draft: false` and `syndicate.devto: true`
Creates the article on dev.to, or updates it if an article with the same
title already exists (changing the title creates a new article). Needs the DEVTO_API_KEY environment variable.
Links to other blog posts (/en/posts/<slug>/) are pointed at the dev.to article
when that post is already on dev.to, otherwise at the blog.
Run with --dry-run to print what would be sent without calling the API.
"""
import json
import os
import re
import sys
import time
import urllib.error
import urllib.request
from pathlib import Path

POSTS = Path(__file__).resolve().parent.parent / "src/content/posts"
API = "https://dev.to/api"
DRY = "--dry-run" in sys.argv
SITE = "https://gyahury.github.io"
USER = "gyahury"
LINK = re.compile(r"\]\((?:https://gyahury\.github\.io)?/(ja|en|ko)/posts/([A-Za-z0-9_-]+)/?(#[^)\s]*)?\)")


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
    # dev.to answers 429 when requests come too fast; wait and send again.
    for attempt in range(6):
        try:
            with urllib.request.urlopen(req) as res:
                return json.loads(res.read() or "null")
        except urllib.error.HTTPError as e:
            if e.code != 429 or attempt == 5:
                raise
            retry_after = e.headers.get("Retry-After") or ""
            wait = min(int(retry_after), 120) + 1 if retry_after.isdigit() else 30
            print(f"429 on {method} {path}, retrying in {wait}s", flush=True)
            time.sleep(wait)


def my_articles():
    found, page = {}, 1
    while True:
        batch = call("GET", f"/articles/me/all?per_page=100&page={page}")
        if not batch:
            return found
        for a in batch:
            found[a["title"]] = {"id": a["id"], "url": a.get("url") if a.get("published") else None}
        page += 1


def public_articles():
    """Published articles without the API key (used by --dry-run)."""
    req = urllib.request.Request(
        f"{API}/articles?username={USER}&per_page=100", headers={"User-Agent": "gyahury-blog-sync"}
    )
    try:
        with urllib.request.urlopen(req, timeout=20) as res:
            return {a["title"]: {"id": a["id"], "url": a.get("url")} for a in json.loads(res.read())}
    except Exception as e:
        print(f"WARNING could not read public articles: {e}")
        return {}


def rewrite_links(body, titles, existing, where):
    def sub(m):
        lang, slug, frag = m.group(1), m.group(2), m.group(3) or ""
        if slug not in titles:
            print(f"WARNING {where}: link target not found: {slug}")
        url = (existing.get(titles.get(slug) or "") or {}).get("url") if lang == "en" else None
        target = f"{url}{frag}" if url else f"{SITE}/{lang}/posts/{slug}/{frag}"
        print(f"link {where}: /{lang}/posts/{slug}/ -> {target}")
        return f"]({target})"

    return LINK.sub(sub, body)


def main():
    existing = public_articles() if DRY else my_articles()
    titles = {}
    for d in POSTS.iterdir():
        if not d.is_dir():
            continue
        en = d / "en.md"
        m = parse(en.read_text(encoding="utf-8"))[0] if en.exists() else None
        titles[d.name] = unquote(m["title"]) if m and "title" in m else None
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
            "body_markdown": rewrite_links(body.lstrip("\n"), titles, existing, slug),
            "published": True,
            "tags": tags(meta.get("tags", "[]")),
            "description": unquote(meta.get("description", "")),
        }
        if not DRY:
            time.sleep(5)
        art_id = (existing.get(article["title"]) or {}).get("id")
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
