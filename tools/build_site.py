#!/usr/bin/env python3
"""Build the static, per-language lhdesk.com pages from src/ into the repo root.

Usage:
  python3 tools/build_site.py           # build + validate + write files
  python3 tools/build_site.py --check   # validate and fail if committed files are stale

GitHub Pages serves the repo root directly; no server-side runtime is needed.
"""
from __future__ import annotations

import argparse
import html
import json
import re
import sys
import xml.etree.ElementTree as ET
from html.parser import HTMLParser
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SITE = "https://lhdesk.com"
VERSION = "1.0.5"
LAST_MOD = "2026-12-19"
V106_MOD = "2026-12-22"
STABLE_DOWNLOAD = ("https://github.com/H8rjgcwy74-lgtm/LocalHarness/"
                   "releases/latest/download/LocalHarness.zip")
RELEASE_PAGE_V105 = ("https://github.com/H8rjgcwy74-lgtm/LocalHarness/releases/"
                     "tag/v1.0.5")
V106_DOWNLOAD = ("https://github.com/H8rjgcwy74-lgtm/LocalHarness/releases/"
                 "download/v1.0.6-BETA/LocalHarnessv1.0.6-BETA.zip")
V106_RELEASE_PAGE = ("https://github.com/H8rjgcwy74-lgtm/LocalHarness/releases/"
                     "tag/v1.0.6-BETA")
GITHUB = "https://github.com/H8rjgcwy74-lgtm/LocalHarness"

PAGES = [
    {"key": "home", "lang": "zh", "out": "index.html", "url": "/",
     "zh": "/", "en": "/en/", "xdefault": "/"},
    {"key": "home", "lang": "en", "out": "en/index.html", "url": "/en/",
     "zh": "/", "en": "/en/", "xdefault": "/"},
    {"key": "v106", "lang": "zh", "out": "v1.0.6-beta/index.html", "url": "/v1.0.6-beta/",
     "zh": "/v1.0.6-beta/", "en": "/en/v1.0.6-beta/", "xdefault": "/v1.0.6-beta/"},
    {"key": "v106", "lang": "en", "out": "en/v1.0.6-beta/index.html", "url": "/en/v1.0.6-beta/",
     "zh": "/v1.0.6-beta/", "en": "/en/v1.0.6-beta/", "xdefault": "/v1.0.6-beta/"},
]

STATIC_ASSETS = [
    "assets/logo.ico", "assets/logo.png", "assets/logo_icon.png",
    "assets/apple-touch-icon.png", "assets/og-card-zh.png", "assets/og-card-en.png",
]

PH_RE = re.compile(r"\{\{(!?)([A-Za-z0-9_.\-]+)\}\}")


class BuildError(Exception):
    pass


def absurl(path: str) -> str:
    return SITE + path


def render(tpl: str, mapping: dict[str, str], where: str) -> str:
    def repl(m: re.Match) -> str:
        raw = m.group(1) == "!"
        key = m.group(2)
        if key not in mapping:
            raise BuildError(f"{where}: missing placeholder {{{{!{raw and '!' or ''}{key}}}}}")
        val = str(mapping[key])
        return val if raw else html.escape(val, quote=True)

    out = PH_RE.sub(repl, tpl)
    if "{{" in out or "}}" in out:
        idx = out.find("{{")
        snippet = out[idx:idx + 80] if idx >= 0 else out[out.find("}}") - 40:out.find("}}") + 40]
        raise BuildError(f"{where}: unrendered placeholder near {snippet!r}")
    return out


def check_content(obj: dict, where: str = "content") -> None:
    if not isinstance(obj, dict):
        raise BuildError(f"{where}: expected object")
    for k, v in obj.items():
        if isinstance(v, dict):
            check_content(v, f"{where}.{k}")
        elif isinstance(v, str):
            if not v.strip():
                raise BuildError(f"{where}.{k}: empty string")
        else:
            raise BuildError(f"{where}.{k}: unsupported type {type(v)}")


def same_shape(a, b, path="") -> None:
    if isinstance(a, dict) and isinstance(b, dict):
        if set(a) != set(b):
            raise BuildError(f"zh/en keys differ at {path}: {sorted(set(a) ^ set(b))}")
        for k in a:
            same_shape(a[k], b[k], f"{path}.{k}")
    elif type(a) is not type(b):
        raise BuildError(f"zh/en type differs at {path}")


def jsonld(page: dict, content: dict, meta: dict) -> str:
    lang = page["lang"]
    in_lang = content["meta"]["lang"]
    if page["key"] == "home":
        obj = {
            "@context": "https://schema.org",
            "@graph": [
                {
                    "@type": "WebSite",
                    "@id": SITE + "/#website",
                    "url": SITE + "/",
                    "name": "Local Harness",
                    "inLanguage": ["zh-CN", "en"],
                    "publisher": {
                        "@type": "Organization",
                        "name": "Local Harness contributors",
                        "logo": {"@type": "ImageObject", "url": SITE + "/assets/logo.png"},
                    },
                },
                {
                    "@type": "SoftwareApplication",
                    "@id": SITE + "/#software",
                    "name": "Local Harness",
                    "applicationCategory": "DeveloperApplication",
                    "operatingSystem": "macOS, Windows, Linux",
                    "description": meta["description"],
                    "license": "https://www.gnu.org/licenses/agpl-3.0.html",
                    "url": SITE + "/",
                    "downloadUrl": STABLE_DOWNLOAD,
                    "softwareVersion": VERSION,
                    "releaseNotes": RELEASE_PAGE_V105,
                    "offers": {"@type": "Offer", "price": "0", "priceCurrency": "USD"},
                    "sameAs": [GITHUB],
                    "inLanguage": in_lang,
                    "isPartOf": {"@id": SITE + "/#website"},
                },
            ],
        }
    else:
        home_url = absurl("/" if lang == "zh" else "/en/")
        obj = {
            "@context": "https://schema.org",
            "@graph": [
                {
                    "@type": "BreadcrumbList",
                    "itemListElement": [
                        {"@type": "ListItem", "position": 1,
                         "name": "首页" if lang == "zh" else "Home", "item": home_url},
                        {"@type": "ListItem", "position": 2,
                         "name": "v1.0.6-BETA" if page.get("key") == "v106" else "v1.0.5",
                         "item": absurl(page["url"])},
                    ],
                },
                {
                    "@type": "Article",
                    "headline": meta["title"],
                    "description": meta["description"],
                    "inLanguage": in_lang,
                    "datePublished": LAST_MOD,
                    "dateModified": V106_MOD if page.get("key") == "v106" else LAST_MOD,
                    "author": {"@type": "Organization", "name": "Local Harness contributors"},
                    "publisher": {
                        "@type": "Organization",
                        "name": "Local Harness contributors",
                        "logo": {"@type": "ImageObject", "url": SITE + "/assets/logo.png"},
                    },
                    "mainEntityOfPage": {"@type": "WebPage", "@id": absurl(page["url"])},
                    "image": SITE + "/assets/" + meta["og_image"],
                    "about": {"@type": "SoftwareApplication", "name": "Local Harness",
                              "softwareVersion": "1.0.6-BETA" if page.get("key") == "v106" else VERSION},
                    "isPartOf": {"@id": SITE + "/#website"},
                },
            ],
        }
    return json.dumps(obj, ensure_ascii=False, indent=2)


def build_sitemap() -> str:
    out = ['<?xml version="1.0" encoding="UTF-8"?>',
           '<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9" '
           'xmlns:xhtml="http://www.w3.org/1999/xhtml">']
    for p in PAGES:
        out.append("  <url>")
        out.append(f"    <loc>{absurl(p['url'])}</loc>")
        out.append(f"    <lastmod>{V106_MOD if p.get('key') == 'v106' else LAST_MOD}</lastmod>")
        out.append(f"    <xhtml:link rel=\"alternate\" hreflang=\"zh-CN\" href=\"{absurl(p['zh'])}\"/>")
        out.append(f"    <xhtml:link rel=\"alternate\" hreflang=\"en\" href=\"{absurl(p['en'])}\"/>")
        out.append(f"    <xhtml:link rel=\"alternate\" hreflang=\"x-default\" href=\"{absurl(p['xdefault'])}\"/>")
        out.append("  </url>")
    out.append("</urlset>\n")
    return "\n".join(out)


ROBOTS = """User-agent: *
Allow: /

Sitemap: https://lhdesk.com/sitemap.xml
"""


def legacy_redirect(target: str, lang: str) -> str:
    return f"""<!DOCTYPE html>
<html lang="{lang}">
<head>
<meta charset="UTF-8">
<meta name="robots" content="noindex, follow">
<meta http-equiv="refresh" content="0; url={target}">
<link rel="canonical" href="{SITE}{target}">
<title>Redirecting…</title>
</head>
<body>
<p>Redirecting to <a href="{target}">{target}</a>…</p>
</body>
</html>
"""


def generate() -> tuple[dict[str, str], dict[str, str]]:
    zh = json.loads((ROOT / "src/content/zh.json").read_text(encoding="utf-8"))
    en = json.loads((ROOT / "src/content/en.json").read_text(encoding="utf-8"))
    same_shape(zh, en)
    check_content(zh, "zh")
    check_content(en, "en")
    content = {"zh": zh, "en": en}

    head_tpl = (ROOT / "src/templates/head.html").read_text(encoding="utf-8")
    body_tpls = {
        "home": (ROOT / "src/templates/home.html").read_text(encoding="utf-8"),
        "version": (ROOT / "src/templates/version.html").read_text(encoding="utf-8"),
        "v106": (ROOT / "src/templates/v106.html").read_text(encoding="utf-8"),
    }
    nf_tpl = (ROOT / "src/templates/404.html").read_text(encoding="utf-8")
    css = (ROOT / "src/style.css").read_text(encoding="utf-8")
    js = (ROOT / "src/site.js").read_text(encoding="utf-8")

    outputs: dict[str, str] = {}
    page_meta: dict[str, dict] = {}
    for page in PAGES:
        c = content[page["lang"]]
        meta = c["meta"][page["key"]]
        page_vars = dict(c[page["key"]])
        zh_active = "active" if page["lang"] == "zh" else ""
        en_active = "active" if page["lang"] == "en" else ""
        page_vars.update({
            "ZH_ACTIVE": zh_active,
            "EN_ACTIVE": en_active,
        })
        if page["key"] == "home":
            page_vars["VERSION_URL"] = "/v1.0.6-beta/" if page["lang"] == "zh" else "/en/v1.0.6-beta/"
            page_vars["PRE_DETAIL_URL"] = "/v1.0.6-beta/" if page["lang"] == "zh" else "/en/v1.0.6-beta/"
            page_vars["PRE_RELEASE_URL"] = V106_RELEASE_PAGE
        else:
            page_vars["HOME_URL"] = "/" if page["lang"] == "zh" else "/en/"
            if page["key"] == "v106":
                page_vars["PRE_DOWNLOAD_URL"] = V106_DOWNLOAD
                page_vars["RELEASE_URL"] = V106_RELEASE_PAGE
            else:
                page_vars["PRE_DOWNLOAD_URL"] = PRE_DOWNLOAD
                page_vars["RELEASE_URL"] = RELEASE_PAGE
        head_vars = {
            "HTML_LANG": c["meta"]["lang"],
            "TITLE": meta["title"],
            "DESCRIPTION": meta["description"],
            "KEYWORDS": meta["keywords"],
            "ROBOTS": "index, follow",
            "CANONICAL": absurl(page["url"]),
            "ALT_ZH": absurl(page["zh"]),
            "ALT_EN": absurl(page["en"]),
            "ALT_XDEFAULT": absurl(page["xdefault"]),
            "OG_TYPE": "website" if page["key"] == "home" else "article",
            "OG_TITLE": meta["og_title"],
            "OG_DESCRIPTION": meta["og_description"],
            "OG_IMAGE": meta["og_image"],
            "OG_IMAGE_ALT": meta["og_image_alt"],
            "OG_LOCALE": c["meta"]["og_locale"],
            "OG_LOCALE_ALT": c["meta"]["og_locale_alternate"],
            "JSON_LD": jsonld(page, c, meta),
        }
        head_html = render(head_tpl, head_vars, f"head:{page['out']}")
        body_html = render(body_tpls[page["key"]], page_vars, f"body:{page['out']}")
        outputs[page["out"]] = head_html + "\n" + body_html
        page_meta[page["out"]] = {"page": page, "meta": meta, "content": c,
                                  "head_vars": head_vars, "page_vars": page_vars}

    nf = zh["meta"]["notfound"]
    outputs["404.html"] = render(nf_tpl, {
        "NF_TITLE": nf["title"], "NF_DESCRIPTION": nf["description"],
    }, "404")
    outputs["sitemap.xml"] = build_sitemap()
    outputs["robots.txt"] = ROBOTS
    outputs["assets/site.css"] = css
    outputs["assets/site.js"] = js
    # Retired v1.0.5 pre-release page: keep old URLs useful, but out of the sitemap.
    outputs["v1.0.5/index.html"] = legacy_redirect("/", "zh-CN")
    outputs["en/v1.0.5/index.html"] = legacy_redirect("/en/", "en")
    validate(outputs, page_meta, content)
    return outputs, page_meta


class _Collector(HTMLParser):
    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.tags: list[tuple[str, dict]] = []
        self.h1 = 0
        self.title = ""
        self._in_title = False
        self._in_ld = False
        self.ld: list[str] = []
        self._ld_buf: list[str] = []
        self.attrs_by_tag: dict[str, list[dict]] = {}

    def handle_starttag(self, tag, attrs):
        a = dict(attrs)
        self.tags.append((tag, a))
        self.attrs_by_tag.setdefault(tag, []).append(a)
        if tag == "h1":
            self.h1 += 1
        elif tag == "title":
            self._in_title = True
        elif tag == "script" and a.get("type") == "application/ld+json":
            self._in_ld = True
            self._ld_buf = []

    def handle_endtag(self, tag):
        if tag == "title":
            self._in_title = False
        elif tag == "script" and self._in_ld:
            self._in_ld = False
            self.ld.append("".join(self._ld_buf))

    def handle_data(self, data):
        if self._in_title:
            self.title += data
        if self._in_ld:
            self._ld_buf.append(data)


def _exists_target(path: str, outputs: dict[str, str]) -> bool:
    path = path.split("#", 1)[0].split("?", 1)[0]
    if not path.startswith("/"):
        return True
    rel = path.lstrip("/")
    if path.endswith("/"):
        rel += "index.html"
    if rel in outputs:
        return True
    return (ROOT / rel).exists()


def validate(outputs: dict[str, str], page_meta: dict[str, dict], content: dict) -> None:
    # static files
    if (ROOT / "CNAME").read_text(encoding="utf-8").strip() != "lhdesk.com":
        raise BuildError("CNAME must be lhdesk.com")
    for a in STATIC_ASSETS:
        if not (ROOT / a).is_file():
            raise BuildError(f"missing static asset: {a}")
    for p in list(page_meta) + ["404.html"]:
        text = outputs[p]
        if "raw.githubusercontent" in text:
            raise BuildError(f"{p}: still references raw.githubusercontent")
        if "data-i18n" in text or 'id="page-beta"' in text or 'id="page-home"' in text:
            raise BuildError(f"{p}: leftover single-page i18n markup")
        if "{{" in text or "}}" in text:
            raise BuildError(f"{p}: leftover template marker")

    # 404: must link both languages
    if 'href="/"' not in outputs["404.html"] or 'href="/en/"' not in outputs["404.html"]:
        raise BuildError("404.html must link / and /en/")

    for out, info in page_meta.items():
        page, meta, c, hv = info["page"], info["meta"], info["content"], info["head_vars"]
        text = outputs[out]
        col = _Collector()
        col.feed(text)
        if col.h1 != 1:
            raise BuildError(f"{out}: expected exactly 1 <h1>, got {col.h1}")
        if col.title.strip() != meta["title"]:
            raise BuildError(f"{out}: <title> mismatch")
        html_tag = col.attrs_by_tag.get("html", [{}])[0]
        if html_tag.get("lang") != c["meta"]["lang"]:
            raise BuildError(f"{out}: <html lang> mismatch")
        metas = col.attrs_by_tag.get("meta", [])
        def meta_val(name=None, prop=None):
            for m in metas:
                if name and m.get("name") == name:
                    return m.get("content")
                if prop and m.get("property") == prop:
                    return m.get("content")
            return None
        if meta_val(name="description") != meta["description"]:
            raise BuildError(f"{out}: meta description mismatch")
        if meta_val(name="robots") != "index, follow":
            raise BuildError(f"{out}: meta robots mismatch")
        if meta_val(prop="og:url") != absurl(page["url"]):
            raise BuildError(f"{out}: og:url mismatch")
        if meta_val(prop="og:title") != meta["og_title"]:
            raise BuildError(f"{out}: og:title mismatch")
        if meta_val(prop="og:image") != SITE + "/assets/" + meta["og_image"]:
            raise BuildError(f"{out}: og:image mismatch")
        if meta_val(prop="og:image:width") != "1200" or meta_val(prop="og:image:height") != "630":
            raise BuildError(f"{out}: og:image dimensions missing")
        if meta_val(name="twitter:card") != "summary_large_image":
            raise BuildError(f"{out}: twitter:card mismatch")
        for fld, want in (("og:locale", c["meta"]["og_locale"]),
                          ("og:locale:alternate", c["meta"]["og_locale_alternate"])):
            if meta_val(prop=fld) != want:
                raise BuildError(f"{out}: {fld} mismatch")
        # canonical + hreflang
        links = col.attrs_by_tag.get("link", [])
        canon = [l["href"] for l in links if l.get("rel") == "canonical"]
        if canon != [absurl(page["url"])]:
            raise BuildError(f"{out}: canonical mismatch {canon}")
        alts = {l.get("hreflang"): l.get("href") for l in links if l.get("rel") == "alternate"}
        want_alts = {"zh-CN": absurl(page["zh"]), "en": absurl(page["en"]),
                     "x-default": absurl(page["xdefault"])}
        if alts != want_alts:
            raise BuildError(f"{out}: hreflang mismatch {alts}")
        # icons are local
        icons = [l for l in links if l.get("rel") in ("icon", "apple-touch-icon")]
        if not icons or any(not (l.get("href") or "").startswith("/assets/") for l in icons):
            raise BuildError(f"{out}: icons must be local /assets/")
        # JSON-LD
        if len(col.ld) != 1:
            raise BuildError(f"{out}: expected 1 JSON-LD block, got {len(col.ld)}")
        try:
            ld = json.loads(col.ld[0])
        except Exception as e:
            raise BuildError(f"{out}: invalid JSON-LD: {e}")
        if ld.get("@context") != "https://schema.org" or not ld.get("@graph"):
            raise BuildError(f"{out}: JSON-LD missing @graph")
        # internal links exist
        for tag, attrs in col.tags:
            for attr in ("href", "src"):
                v = attrs.get(attr)
                if not v:
                    continue
                if v.startswith(("http://", "https://", "mailto:", "javascript:", "#", "data:")):
                    continue
                if not v.startswith("/"):
                    raise BuildError(f"{out}: unexpected relative URL {v!r}")
                if not _exists_target(v, outputs):
                    raise BuildError(f"{out}: broken internal link {v!r}")

    # sitemap
    ns = {"sm": "http://www.sitemaps.org/schemas/sitemap/0.9",
          "xh": "http://www.w3.org/1999/xhtml"}
    root = ET.fromstring(outputs["sitemap.xml"])
    urls = root.findall("sm:url", ns)
    locs = [u.findtext("sm:loc", namespaces=ns) for u in urls]
    if sorted(locs) != sorted(absurl(p["url"]) for p in PAGES):
        raise BuildError(f"sitemap locs mismatch: {locs}")
    for u, p in zip(urls, PAGES):
        links = u.findall("xh:link", ns)
        got = {l.attrib.get("hreflang"): l.attrib.get("href") for l in links}
        want = {"zh-CN": absurl(p["zh"]), "en": absurl(p["en"]),
                "x-default": absurl(p["xdefault"])}
        if got != want:
            raise BuildError(f"sitemap alternates mismatch for {p['url']}: {got}")
        if u.findtext("sm:lastmod", namespaces=ns) != (V106_MOD if p.get("key") == "v106" else LAST_MOD):
            raise BuildError("sitemap lastmod mismatch")

    # robots
    if "Sitemap: https://lhdesk.com/sitemap.xml" not in outputs["robots.txt"]:
        raise BuildError("robots.txt missing Sitemap line")


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--check", action="store_true",
                    help="verify committed files match generated output; do not write")
    args = ap.parse_args()
    try:
        outputs, _ = generate()
    except BuildError as e:
        print(f"BUILD ERROR: {e}", file=sys.stderr)
        return 1

    if args.check:
        stale = []
        for rel, text in sorted(outputs.items()):
            p = ROOT / rel
            if not p.is_file():
                stale.append(f"missing: {rel}")
            elif p.read_text(encoding="utf-8") != text:
                stale.append(f"stale:   {rel}")
        if stale:
            print("Site is out of date with src/:")
            for s in stale:
                print("  " + s)
            print("Run: python3 tools/build_site.py")
            return 1
        print(f"OK: {len(outputs)} generated files match src/ and pass checks")
        return 0

    for rel, text in sorted(outputs.items()):
        p = ROOT / rel
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text(text, encoding="utf-8")
    print(f"Built {len(PAGES)} pages + 404 + sitemap.xml + robots.txt + assets/site.(css|js)")
    print("Validated: hreflang/canonical, OG/Twitter, JSON-LD, local links, sitemap, robots")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
