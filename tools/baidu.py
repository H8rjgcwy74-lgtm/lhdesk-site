#!/usr/bin/env python3
"""Submit lhdesk.com URLs to Baidu's URL push API.

The API token is read from the BAIDU_PUSH_TOKEN environment variable (GitHub
Actions secret in CI) and is never stored in the repository.

Usage:
  python3 tools/baidu.py --dry-run    # print the payload only
  python3 tools/baidu.py --wait       # wait up to 300s for URLs to go live
  python3 tools/baidu.py              # submit all sitemap.xml URLs
  python3 tools/baidu.py URL ...      # submit specific URLs
"""
from __future__ import annotations

import argparse
import json
import os
import sys
import time
import urllib.error
import urllib.parse
import urllib.request
import xml.etree.ElementTree as ET
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SITE = "https://lhdesk.com"
ENDPOINT = "http://data.zz.baidu.com/urls"
UA = "lhdesk-baidu/1.0"


def sitemap_urls() -> list[str]:
    ns = {"s": "http://www.sitemaps.org/schemas/sitemap/0.9"}
    tree = ET.parse(ROOT / "sitemap.xml")
    return [el.text for el in tree.getroot().findall("s:url/s:loc", ns) if el.text]


def wait_for_pages(urls: list[str], timeout: int) -> bool:
    deadline = time.time() + timeout
    pending = list(urls)
    while True:
        still: list[str] = []
        for url in pending:
            sep = "&" if "?" in url else "?"
            req = urllib.request.Request(
                f"{url}{sep}cb={int(time.time())}",
                headers={"Cache-Control": "no-cache", "User-Agent": UA},
                method="GET",
            )
            try:
                with urllib.request.urlopen(req, timeout=15) as resp:
                    ok = resp.status == 200
            except Exception:
                ok = False
            if not ok:
                still.append(url)
        pending = still
        if not pending:
            print(f"Baidu target pages are live ({len(urls)} URLs)")
            return True
        if time.time() >= deadline:
            print(f"Pages still not live within {timeout}s: {pending}", file=sys.stderr)
            return False
        print(f"waiting for {len(pending)} page(s) to go live...", file=sys.stderr)
        time.sleep(10)


def main() -> int:
    ap = argparse.ArgumentParser(description="Submit URLs to Baidu")
    ap.add_argument("--dry-run", action="store_true", help="print payload without submitting")
    ap.add_argument("--wait", nargs="?", const=300, type=int, default=0, metavar="SECONDS",
                    help="wait for target pages to become publicly reachable (default 300s)")
    ap.add_argument("urls", nargs="*", help="override sitemap URLs")
    args = ap.parse_args()

    urls = args.urls or sitemap_urls()
    print(json.dumps({"site": SITE, "urls": urls, "count": len(urls)},
                     ensure_ascii=False, indent=2))
    if args.dry_run:
        return 0
    token = os.environ.get("BAIDU_PUSH_TOKEN", "").strip()
    if not token:
        print("BAIDU_PUSH_TOKEN is not set", file=sys.stderr)
        return 1
    if args.wait and not wait_for_pages(urls, args.wait):
        return 1

    # Baidu expects the site value unescaped (https://lhdesk.com); urlencoding
    # the colon/slashes returns {"error":400,"message":"site init fail"}.
    query = f"site={SITE}&token={urllib.parse.quote(token, safe='')}"
    req = urllib.request.Request(
        f"{ENDPOINT}?{query}",
        data=("\n".join(urls) + "\n").encode("utf-8"),
        headers={"Content-Type": "text/plain", "User-Agent": UA},
        method="POST",
    )
    try:
        with urllib.request.urlopen(req, timeout=30) as resp:
            body = resp.read().decode("utf-8", "replace")
            print(f"Baidu HTTP {resp.status}: {body}")
            try:
                data = json.loads(body)
            except Exception:
                return 1
            if data.get("error") or (data.get("success", 0) == 0 and data.get("remain") is None):
                return 1
            return 0
    except urllib.error.HTTPError as exc:
        print(f"Baidu HTTP {exc.code}: {exc.read().decode('utf-8', 'replace')}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
