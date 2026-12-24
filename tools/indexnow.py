#!/usr/bin/env python3
"""Submit lhdesk.com URLs to IndexNow using the key file at the repo root.

Usage:
  python3 tools/indexnow.py --dry-run   # print the payload only
  python3 tools/indexnow.py             # submit all sitemap.xml URLs
  python3 tools/indexnow.py URL ...     # submit specific URLs
"""
from __future__ import annotations

import argparse
import json
import re
import sys
import urllib.error
import urllib.request
import xml.etree.ElementTree as ET
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
HOST = "lhdesk.com"
ENDPOINT = "https://api.indexnow.org/indexnow"
KEY_RE = re.compile(r"[A-Za-z0-9-]{8,128}")


def find_key() -> tuple[str, Path]:
    for path in sorted(ROOT.glob("*.txt")):
        if path.name == "robots.txt" or not KEY_RE.fullmatch(path.stem):
            continue
        if path.read_text(encoding="utf-8").strip() == path.stem:
            return path.stem, path
    raise SystemExit("No IndexNow key file found at the repository root")


def sitemap_urls() -> list[str]:
    ns = {"s": "http://www.sitemaps.org/schemas/sitemap/0.9"}
    tree = ET.parse(ROOT / "sitemap.xml")
    return [el.text for el in tree.getroot().findall("s:url/s:loc", ns) if el.text]


def main() -> int:
    ap = argparse.ArgumentParser(description="Submit URLs to IndexNow")
    ap.add_argument("--dry-run", action="store_true", help="print payload without submitting")
    ap.add_argument("urls", nargs="*", help="override sitemap URLs")
    args = ap.parse_args()

    key, _ = find_key()
    urls = args.urls or sitemap_urls()
    payload = {
        "host": HOST,
        "key": key,
        "keyLocation": f"https://{HOST}/{key}.txt",
        "urlList": urls,
    }
    body = json.dumps(payload, ensure_ascii=False).encode("utf-8")
    print(json.dumps(payload, ensure_ascii=False, indent=2))
    if args.dry_run:
        return 0

    req = urllib.request.Request(
        ENDPOINT,
        data=body,
        headers={"Content-Type": "application/json; charset=utf-8"},
        method="POST",
    )
    try:
        with urllib.request.urlopen(req, timeout=30) as resp:
            print(f"IndexNow HTTP {resp.status}")
    except urllib.error.HTTPError as exc:
        print(f"IndexNow HTTP {exc.code}: {exc.read().decode('utf-8', 'replace')}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
