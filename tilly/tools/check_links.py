#!/usr/bin/env python3
"""QA the self-contained Tilly the Tiger sub-site under tilly/.

Run from the repository root:
    python3 tilly/tools/check_links.py

Checks, across the seven generated Tilly pages:
  * local href/src/srcset targets exist and stay inside tilly/ (no root-relative,
    no file://, no parent-directory escapes, no links to the main studio site),
    and index pages are linked by their clean directory URL (never .../index.html),
  * tilly/sitemap.xml lists the seven canonical URLs with hreflang alternates,
  * in-page and cross-page #fragments resolve to a real id, and ids are unique,
  * every <img> has an alt and width/height; the hero image is not lazy,
  * canonical, og:url, og:image, twitter:image and the hreflang alternates use
    https://rydergamestudio.com/tilly/ and point at real OG cards,
  * no <script>, no inline event handlers, no https:// link to the main site,
  * the store matrix from tools/books.json: Apple and Kindle links (English only),
    no store links on the Vietnamese page, Kindle only on the English page, and
    no Apple link for the English 01 book that is not on Apple Books yet,
  * every YouTube read-aloud, the channel link, all ten localized covers, the
    localized titles, the language switcher and the FAQ / section structure,
  * the Apple Books and Kindle badges are byte-identical to the official files,
  * CSS url() targets exist, the Hallmark stamp is on line 1, and no main-site
    HTML page, sitemap or robots file mentions tilly.
"""
from __future__ import annotations

import hashlib
import html as htmllib
import json
import os
import re
import sys
import urllib.parse
from html.parser import HTMLParser

TOOLS_DIR = os.path.dirname(os.path.abspath(__file__))
TILLY_DIR = os.path.dirname(TOOLS_DIR)
REPO_ROOT = os.path.dirname(TILLY_DIR)
BOOKS_JSON = os.path.join(TOOLS_DIR, "books.json")
CSS_PATH = os.path.join(TILLY_DIR, "assets", "css", "site.css")

LANGS = ["en", "fr", "es", "da", "zh", "ja", "vi"]
BASE = "https://rydergamestudio.com/tilly"
ALLOWED_EXTERNAL_HOSTS = {"books.apple.com", "www.amazon.com", "www.youtube.com"}
BADGE_SHA256 = {
    "assets/brand/apple-books-badge.png": "dd5e00f7f8baeaf1d8ba35bfc0fd0ffb51800a751d7df6510fa5c13152427378",
    "assets/brand/kindle.png": "730c4648049420e77c4806ec9dc1174c16f81a19a2ce082b02876cd10ea6a0d3",
}
REQUIRED_SECTION_IDS = [
    "top", "main", "hero-title", "books", "peek", "more-books",
    "read", "friends", "grownups", "languages",
]
SKIP_MAIN_DIRS = {".git", "tilly", "tools", "plans", "docs", "node_modules"}
MAIN_SCAN_EXTS = (".html", ".htm", ".xml", ".txt", ".css", ".js")


class PageParser(HTMLParser):
    def __init__(self):
        HTMLParser.__init__(self, convert_charrefs=True)
        self.html_attrs = {}
        self.ids = []
        self.refs = []          # (tag, attr, value)
        self.metas = []         # (key, content)
        self.imgs = []          # dict of attrs
        self.links = []         # (rel, href)
        self.anchors = []       # dict(href, target, rel, hreflang, lang, aria_label, text)
        self.titles = []
        self.scripts = []
        self.on_attrs = []
        self._in_title = False
        self._title_buf = []
        self._a_depth = 0
        self._a_current = None

    def handle_starttag(self, tag, attrs):
        a = {k: (v if v is not None else "") for k, v in attrs}
        if tag == "html":
            self.html_attrs = a
        if "id" in a and a["id"]:
            self.ids.append(a["id"])
        for k in a:
            if k.lower().startswith("on"):
                self.on_attrs.append((tag, k))
        if tag == "script":
            self.scripts.append(a.get("src", "inline"))
        if tag == "title":
            self._in_title = True
            self._title_buf = []
        if tag == "meta":
            key = a.get("property") or a.get("name")
            if key and "content" in a:
                self.metas.append((key, a["content"]))
        if tag == "img":
            self.imgs.append(a)
            if a.get("src"):
                self.refs.append(("img", "src", a["src"]))
        if tag == "a":
            self._a_depth += 1
            if self._a_current is None:
                self._a_current = {
                    "href": a.get("href", ""),
                    "target": a.get("target", ""),
                    "rel": a.get("rel", ""),
                    "hreflang": a.get("hreflang", ""),
                    "lang": a.get("lang", ""),
                    "aria_label": a.get("aria-label", ""),
                    "text": "",
                }
        if tag == "link":
            rel = a.get("rel", "").lower()
            href = a.get("href", "")
            if "canonical" in rel or "alternate" in rel:
                self.links.append((rel, href))
            elif href:
                self.refs.append(("link", "href", href))
        elif tag in ("a", "area"):
            if a.get("href"):
                self.refs.append((tag, "href", a["href"]))
        elif tag in ("source", "video", "audio", "iframe", "embed", "track"):
            for attr in ("src", "poster"):
                if a.get(attr):
                    self.refs.append((tag, attr, a[attr]))
        elif tag == "use":
            if a.get("href"):
                self.refs.append(("use", "href", a["href"]))
            if a.get("xlink:href"):
                self.refs.append(("use", "xlink:href", a["xlink:href"]))
        if a.get("srcset"):
            for part in a["srcset"].split(","):
                url = part.strip().split(" ")[0]
                if url:
                    self.refs.append((tag, "srcset", url))

    def handle_endtag(self, tag):
        if tag == "title":
            self._in_title = False
            self.titles.append("".join(self._title_buf).strip())
        if tag == "a" and self._a_depth:
            self._a_depth -= 1
            if self._a_depth == 0 and self._a_current is not None:
                self._a_current["text"] = " ".join(self._a_current["text"].split())
                self.anchors.append(self._a_current)
                self._a_current = None

    def handle_data(self, data):
        if self._in_title:
            self._title_buf.append(data)
        if self._a_current is not None:
            self._a_current["text"] += data


def esc(value):
    return htmllib.escape(str(value), quote=True)


def strip_query(ref):
    return ref.split("#", 1)[0].split("?", 1)[0]


def inside_tilly(path):
    root = os.path.normpath(TILLY_DIR)
    path = os.path.normpath(path)
    return path == root or path.startswith(root + os.sep)


def local_exists(path):
    if not inside_tilly(path):
        return False
    if os.path.isdir(path):
        return os.path.isfile(os.path.join(path, "index.html"))
    return os.path.isfile(path)


def page_paths(books):
    out = {}
    for lang in LANGS:
        rel = books["languages"][lang]["path"].rstrip("/")
        out[lang] = os.path.join(TILLY_DIR, rel, "index.html") if rel else os.path.join(TILLY_DIR, "index.html")
    return out


def rel_page(lang, target_lang, books):
    """Link from the page in `lang` to the page in `target_lang` (clean directory URL)."""
    if target_lang == lang:
        return "./"
    up = "" if lang == "en" else "../"
    return f"{up}{books['languages'][target_lang]['path']}"


def check_page(lang, path, books, problems, ext_urls):
    meta = books["languages"][lang]
    where = os.path.relpath(path, REPO_ROOT).replace(os.sep, "/")
    raw = open(path, encoding="utf-8").read()
    p = PageParser()
    try:
        p.feed(raw)
        p.close()
    except Exception as exc:  # malformed markup
        problems.append((where, f"HTML does not parse cleanly: {exc}"))
        return

    def fail(msg):
        problems.append((where, msg))

    if p.scripts:
        fail(f"unexpected <script> tags ({len(p.scripts)}); the sub-site is JS-free")
    if p.on_attrs:
        fail(f"inline event handlers found: {p.on_attrs[:3]}")
    if p.html_attrs.get("lang") != meta["html_lang"]:
        fail(f"<html lang> is {p.html_attrs.get('lang')!r}, expected {meta['html_lang']!r}")
    if f'class="lang-{lang}"' not in raw:
        fail(f"body is missing class lang-{lang}")
    if not p.titles or not p.titles[0]:
        fail("missing <title>")
    if len(p.ids) != len(set(p.ids)):
        dupes = sorted({x for x in p.ids if p.ids.count(x) > 1})
        fail(f"duplicate ids: {dupes}")
    ids = set(p.ids)

    for ea in p.imgs:
        src = ea.get("src", "")
        if "alt" not in ea:
            fail(f'<img src="{src[:60]}"> has no alt attribute')
        if not ea.get("width") or not ea.get("height"):
            fail(f'<img src="{src[:60]}"> is missing width/height')
        if "hero/berries-" in src:
            if ea.get("loading") == "lazy":
                fail("hero LCP image is lazy-loaded")
            if ea.get("fetchpriority") != "high":
                fail("hero LCP image missing fetchpriority=high")

    for tag, attr, ref in p.refs:
        if not ref:
            fail(f"empty {attr} on <{tag}>")
            continue
        if ref.startswith("#"):
            frag = ref[1:]
            if not frag:
                fail(f"empty fragment link on <{tag}>")
            elif frag not in ids:
                fail(f"missing in-page anchor {ref} on <{tag}>")
            continue
        low = ref.lower()
        if low.startswith(("mailto:", "tel:", "data:")):
            continue
        if low.startswith("javascript:"):
            fail(f"javascript: reference on <{tag}>")
            continue
        if ref.startswith("//"):
            fail(f"protocol-relative reference {ref}")
            continue
        if low.startswith("file:"):
            fail(f"file:// reference {ref}")
            continue
        if re.match(r"^[a-z][a-z0-9+.-]*:", ref, re.I):
            if tag == "a" and re.match(r"^https?://", ref, re.I):
                continue  # external anchor: validated against the store/YouTube matrix below
            fail(f"unexpected absolute reference in {tag}[{attr}]: {ref}")
            continue
        if ref.startswith("/"):
            fail(f"root-relative reference {ref} (must stay relative)")
            continue
        target, _, frag = ref.partition("#")
        target = urllib.parse.unquote(strip_query(target))
        if target.endswith("index.html"):
            fail(f"links index.html directly ({ref}); use the clean directory URL")
            continue
        here = os.path.dirname(path)
        resolved = os.path.join(here, target) if target else path
        if not inside_tilly(resolved):
            fail(f"reference escapes tilly/: {ref}")
            continue
        if not local_exists(resolved):
            fail(f"broken local reference: {ref}")
            continue
        if frag:
            anchor_path = os.path.join(resolved, "index.html") if os.path.isdir(resolved) else resolved
            if os.path.isfile(anchor_path) and anchor_path.lower().endswith(".html"):
                tlang = next((k for k, v in page_paths(books).items() if os.path.normpath(v) == os.path.normpath(anchor_path)), None)
                if tlang is not None:
                    tr = open(anchor_path, encoding="utf-8").read()
                    tp = PageParser()
                    tp.feed(tr)
                    tp.close()
                    if frag not in set(tp.ids):
                        fail(f"anchor #{frag} not found in {os.path.relpath(anchor_path, REPO_ROOT)}")

    # Metadata: canonical, OG, Twitter, hreflang matrix
    page_url = BASE + "/" + meta["path"]
    og_image = f"{BASE}/assets/brand/og-{lang}.jpg"
    link_map = {}
    for rel_, href in p.links:
        link_map.setdefault(rel_, []).append(href)
    if link_map.get("canonical") != [page_url]:
        fail(f"canonical is {link_map.get('canonical')}, expected [{page_url}]")
    alternates = {href: None for rel_, href in p.links if "alternate" in rel_ and "canonical" not in rel_}
    expected_alts = {BASE + "/" + books["languages"][c]["path"] for c in LANGS}
    expected_alts.add(BASE + "/")
    if set(alternates) != expected_alts:
        fail(f"hreflang alternates mismatch: missing {sorted(expected_alts - set(alternates))}, extra {sorted(set(alternates) - expected_alts)}")
    alt_hreflangs = []
    for m in re.finditer(r'<link\s+rel="alternate"\s+hreflang="([^"]+)"\s+href="([^"]+)">', raw):
        alt_hreflangs.append(m.group(1))
    expected_codes = {books["languages"][c]["hreflang"] for c in LANGS} | {"x-default"}
    if set(alt_hreflangs) != expected_codes:
        fail(f"hreflang codes mismatch: {sorted(set(alt_hreflangs))} vs {sorted(expected_codes)}")

    meta_map = {}
    for k, v in p.metas:
        meta_map.setdefault(k, []).append(v)
    if meta_map.get("og:url") != [page_url]:
        fail(f"og:url is {meta_map.get('og:url')}, expected [{page_url}]")
    if meta_map.get("og:image") != [og_image]:
        fail(f"og:image is {meta_map.get('og:image')}, expected [{og_image}]")
    if meta_map.get("twitter:image") != [og_image]:
        fail(f"twitter:image is {meta_map.get('twitter:image')}, expected [{og_image}]")
    for key in ("og:url", "og:image", "twitter:image"):
        for val in meta_map.get(key, []):
            if not val.startswith(BASE + "/"):
                fail(f"{key} uses {val}, expected under {BASE}/")
    if meta_map.get("og:locale") != [meta["og_locale"]]:
        fail(f"og:locale is {meta_map.get('og:locale')}, expected [{meta['og_locale']}]")
    alts_og = set(meta_map.get("og:locale:alternate", []))
    if alts_og != {books["languages"][c]["og_locale"] for c in LANGS if c != lang}:
        fail("og:locale:alternate set does not match the other six editions")
    if meta_map.get("viewport") != ["width=device-width, initial-scale=1"]:
        fail("missing or unexpected viewport meta")
    desc = (meta_map.get("description") or [""])[0]
    if len(desc) < 50:
        fail(f"meta description is short ({len(desc)} chars)")
    if meta_map.get("robots") != ["index,follow"]:
        fail("meta robots should be index,follow")
    og_file = os.path.join(TILLY_DIR, "assets", "brand", f"og-{lang}.jpg")
    if not os.path.isfile(og_file):
        fail(f"missing OG image {os.path.relpath(og_file, TILLY_DIR)}")

    # Fonts are preloaded from local paths
    for font in ("Fraunces-Variable.woff2", "Nunito-Variable.woff2"):
        if f'assets/fonts/{font}' not in raw or 'as="font"' not in raw:
            fail(f"font not preloaded: {font}")

    # Section structure and repeated blocks
    for sid in REQUIRED_SECTION_IDS:
        if sid not in ids:
            fail(f"missing required id #{sid}")
    counts = {
        "book cards": (len(re.findall(r'class="book-card"', raw)), 9),
        "peek figures": (len(re.findall(r'class="peek__item peek__item--', raw)), 3),
        "read-aloud cards": (len(re.findall(r'class="video-card(?:[ "]|--)', raw)), 10),
        "language cards": (len(re.findall(r'class="langs__item"', raw)), 7),
        "FAQ items": (len(re.findall(r'class="faq__item"', raw)), 4),
        "value rows": (len(re.findall(r'class="value"', raw)), 3),
        "nested <details>": (len(re.findall(r"<details\b", raw)), 5),
    }
    for label, (got, want) in counts.items():
        if got != want:
            fail(f"{label}: found {got}, expected {want}")

    # Localized titles and all ten localized covers on each page
    for book in books["books"]:
        edition = book["editions"][lang]
        if esc(edition["title"]) not in raw:
            fail(f"missing localized title for {book['slug']}: {edition['title']!r}")
        for ext in ("webp", "jpg"):
            need = f"covers/{book['slug']}-{lang}.{ext}"
            if need not in raw:
                fail(f"missing localized cover reference: {need}")
    for code in LANGS:
        for ext in ("webp", "jpg"):
            need = f"covers/dentist-{code}.{ext}"
            if need not in raw:
                fail(f"missing language-card cover: {need}")
    for art in ("inside-dentist", "inside-traffic", "inside-playground", "friends-900", "tilly-friend-240", "pippa-friend-240"):
        for ext in ("webp", "jpg"):
            if f"art/{art}.{ext}" not in raw:
                fail(f"missing art reference: art/{art}.{ext}")

    # External anchors: store matrix, YouTube, isolation, link hygiene
    external = {}
    for a in p.anchors:
        href = a["href"].strip()
        if not re.match(r"^https?://", href, re.I):
            continue
        external.setdefault(href.split("#", 1)[0], []).append(a)
    for url in external:
        ext_urls.add(url)
        parts = urllib.parse.urlsplit(url)
        if parts.scheme != "https":
            fail(f"insecure external link: {url}")
        if parts.hostname not in ALLOWED_EXTERNAL_HOSTS:
            fail(f"external link to disallowed host: {url}")
        for a in external[url]:
            if a["target"] != "_blank":
                fail(f"external link missing target=_blank: {url}")
            rel_tokens = set(a["rel"].split())
            if not {"noopener", "noreferrer"} <= rel_tokens:
                fail(f"external link missing rel=noopener noreferrer: {url}")
    # No visible link to the main studio site, even same-tab
    for a in p.anchors:
        if "rydergamestudio.com" in a["href"]:
            fail(f"page links to the main studio site: {a['href']}")

    stores = books["stores"]
    yt_urls = set(stores["youtube_shorts"].values()) | {stores["youtube_channel"]}
    expected = set(yt_urls)
    if lang == "en":
        expected |= {stores["kindle"], stores["apple_author"]["en"]}
        expected |= {
            b["editions"]["en"]["apple"]
            for b in books["books"]
            if b["editions"]["en"]["apple_status"] == "available"
        }
    elif lang != "vi":
        expected |= {stores["apple_author"][lang]}
        expected |= {b["editions"][lang]["apple"] for b in books["books"]}
    got = set(external)
    missing = sorted(expected - got)
    extra = sorted(got - expected)
    if missing:
        fail(f"missing expected external links ({len(missing)}): {missing[:5]}")
    if extra:
        fail(f"unexpected external links ({len(extra)}): {extra[:5]}")

    if lang == "vi":
        for url in got:
            if "apple.com" in url or "amazon.com" in url:
                fail(f"Vietnamese page has store link: {url}")
        if "kindle.png" in raw or "apple-books-badge.png" in raw:
            fail("Vietnamese page shows a store badge")
        english_links = [a for a in p.anchors if a["href"] == "../" and a["lang"] == "en"]
        if len(english_links) < 3:
            fail(f"Vietnamese page should point to the English books in at least 3 places, found {len(english_links)}")
    else:
        if "apple-books-badge.png" not in raw:
            fail("missing Apple Books badge")
        if lang == "en":
            if "kindle.png" not in raw:
                fail("missing Kindle badge on the English page")
            if stores["kindle"] not in got:
                fail("missing Kindle store link on the English page")
            if books["books"][0]["editions"]["en"]["apple"]:
                fail("English 01 book unexpectedly has an Apple Books URL in books.json")
        else:
            if "kindle.png" in raw:
                fail("Kindle badge must only appear on the English page")
            if any("amazon.com" in u for u in got):
                fail("Kindle link must only appear on the English page")

    # Localized language links appear in the switcher, the language band and the footer
    href_counts = {}
    for a in p.anchors:
        href_counts[a["href"]] = href_counts.get(a["href"], 0) + 1
    for code in LANGS:
        want = rel_page(lang, code, books)
        if href_counts.get(want, 0) < 2:
            fail(f"language link {want} for {code} appears {href_counts.get(want, 0)} times, expected at least 2")
        lm = books["languages"][code]
        lang_anchors = [
            a for a in p.anchors
            if a["href"] == want and a["hreflang"] == lm["hreflang"]
        ]
        if len(lang_anchors) < 2:
            fail(f"language anchors for {code} missing hreflang={lm['hreflang']}")
        if code == lang:
            current = [a for a in p.anchors if a["href"] == want and a["hreflang"] == lm["hreflang"]]
            if len(current) < 2:
                fail("current language link missing from switcher/footer")

    # Hero copy + primary actions + read-aloud count
    for video_id, url in stores["youtube_shorts"].items():
        if url not in got:
            fail(f"missing read-aloud video link for {video_id}")
    if len([u for u in got if "/shorts/" in u]) < 11:
        fail("expected all 11 read-aloud video URLs")
    if href_counts.get(stores["youtube_channel"], 0) < 3:
        fail("YouTube channel link should appear in the channel card, closing band and footer")


def check_css(problems):
    where = "tilly/assets/css/site.css"
    if not os.path.isfile(CSS_PATH):
        problems.append((where, "missing stylesheet"))
        return
    css = open(CSS_PATH, encoding="utf-8").read()
    first = next((ln for ln in css.splitlines() if ln.strip()), "")
    if not first.startswith("/* Hallmark"):
        problems.append((where, "Hallmark stamp is not on the first non-empty line"))
    if "transition: all" in css:
        problems.append((where, "transition: all is forbidden"))
    if "@import" in css:
        problems.append((where, "@import is not allowed in the stylesheet"))
    for m in re.finditer(r"url\(\s*['\"]?([^'\")]+)['\"]?\s*\)", css):
        ref = m.group(1).strip()
        if ref.startswith("data:"):
            continue
        if re.match(r"^[a-z][a-z0-9+.-]*:", ref, re.I) or ref.startswith("//") or ref.startswith("/"):
            problems.append((where, f"non-local or absolute url() reference: {ref}"))
            continue
        resolved = os.path.normpath(os.path.join(os.path.dirname(CSS_PATH), strip_query(ref)))
        if not inside_tilly(resolved) or not os.path.isfile(resolved):
            problems.append((where, f"broken CSS url() reference: {ref}"))


def check_badges(problems):
    for rel_path, want in BADGE_SHA256.items():
        path = os.path.join(TILLY_DIR, rel_path)
        if not os.path.isfile(path):
            problems.append(("tilly/" + rel_path, "badge file missing"))
            continue
        got = hashlib.sha256(open(path, "rb").read()).hexdigest()
        if got != want:
            problems.append(("tilly/" + rel_path, f"badge bytes changed (sha256 {got[:12]}..., expected {want[:12]}...)"))


def check_pointwise_files(problems):
    """Only the seven expected HTML files live in tilly/."""
    found = set()
    for dirpath, dirs, files in os.walk(TILLY_DIR):
        dirs[:] = [d for d in dirs if d != "__pycache__"]
        for name in files:
            if name.lower().endswith((".html", ".htm")):
                found.add(os.path.relpath(os.path.join(dirpath, name), TILLY_DIR).replace(os.sep, "/"))
    expected = {"index.html"} | {f"{c}/index.html" for c in LANGS if c != "en"}
    if found != expected:
        problems.append(("tilly/", f"HTML pages mismatch: missing {sorted(expected - found)}, extra {sorted(found - expected)}"))


def check_main_site_isolation(problems):
    """Published main-site files must not mention or link to tilly."""
    leaks = []
    for dirpath, dirs, files in os.walk(REPO_ROOT):
        rel_dir = os.path.relpath(dirpath, REPO_ROOT).replace(os.sep, "/")
        top = rel_dir.split("/")[0] if rel_dir != "." else ""
        if top in SKIP_MAIN_DIRS:
            dirs[:] = []
            continue
        dirs[:] = sorted(d for d in dirs if d not in SKIP_MAIN_DIRS and not d.startswith("."))
        for name in sorted(files):
            if not name.lower().endswith(MAIN_SCAN_EXTS):
                continue
            path = os.path.join(dirpath, name)
            rel = os.path.relpath(path, REPO_ROOT).replace(os.sep, "/")
            if name.lower().endswith((".min.js", ".min.css")):
                continue
            text = open(path, encoding="utf-8", errors="ignore").read()
            if re.search(r"tilly", text, re.I):
                leaks.append(rel)
    for rel in leaks:
        problems.append((rel, "main-site file mentions tilly (sub-sites must stay isolated)"))
    for name in ("sitemap.xml", "robots.txt"):
        path = os.path.join(REPO_ROOT, name)
        if not os.path.isfile(path):
            continue
        if "tilly" in open(path, encoding="utf-8").read().lower():
            problems.append((name, "main sitemap/robots must not include tilly"))


def check_sitemap(problems, books):
    """tilly/sitemap.xml must list the seven canonical URLs with hreflang alternates."""
    where = "tilly/sitemap.xml"
    path = os.path.join(TILLY_DIR, "sitemap.xml")
    if not os.path.isfile(path):
        problems.append((where, "missing"))
        return
    xml = open(path, encoding="utf-8").read()
    if not xml.lstrip().startswith("<?xml"):
        problems.append((where, "missing XML declaration"))
    try:
        import xml.etree.ElementTree as ET
        ET.fromstring(xml)
    except Exception as exc:
        problems.append((where, f"XML does not parse: {exc}"))
    locs = re.findall(r"<loc>([^<]+)</loc>", xml)
    expected = {BASE + "/" + books["languages"][code]["path"] for code in LANGS}
    if set(locs) != expected:
        problems.append((where, "URLs mismatch: missing %s, extra %s" % (
            sorted(expected - set(locs)), sorted(set(locs) - expected))))
    if len(locs) != len(expected):
        problems.append((where, "duplicate or missing <url> entries (%d, expected %d)" % (len(locs), len(expected))))
    if "index.html" in xml:
        problems.append((where, "contains an index.html URL"))
    for code in LANGS:
        lm = books["languages"][code]
        want = f'<xhtml:link rel="alternate" hreflang="{lm["hreflang"]}" href="{BASE}/{lm["path"]}"/>'
        if xml.count(want) != len(LANGS):
            problems.append((where, f"hreflang {code} alternate should appear on every URL"))
    if f'hreflang="x-default" href="{BASE}/"' not in xml:
        problems.append((where, "missing x-default alternate"))


def check_sources(problems, books):
    """Guard against stale asset references in books.json."""
    for book in books["books"]:
        for lang in LANGS:
            ed = book["editions"][lang]
            for key in ("cover", "cover_webp"):
                path = os.path.join(TILLY_DIR, ed[key])
                if not os.path.isfile(path):
                    problems.append(("tilly/tools/books.json", f"missing asset {ed[key]} ({book['slug']}/{lang})"))
            if lang == "vi":
                if ed.get("apple") or ed.get("apple_status") != "not_on_sale":
                    problems.append(("tilly/tools/books.json", f"vi edition {book['slug']} must not be on sale"))
            else:
                if ed.get("apple_status") != "available" or not ed.get("apple"):
                    if not (lang == "en" and book["slug"] == "dentist" and ed.get("apple_status") == "coming_soon"):
                        problems.append(("tilly/tools/books.json", f"edition {book['slug']}/{lang} has no usable Apple status"))
                if ed.get("apple") and not ed["apple"].startswith("https://books.apple.com/"):
                    problems.append(("tilly/tools/books.json", f"non-Apple URL for {book['slug']}/{lang}"))


def main():
    books = json.load(open(BOOKS_JSON, encoding="utf-8"))
    problems = []
    ext_urls = set()

    paths = page_paths(books)
    check_pointwise_files(problems)
    for lang in LANGS:
        if not os.path.isfile(paths[lang]):
            problems.append((f"tilly/{books['languages'][lang]['path']}index.html", "page missing"))
            continue
        check_page(lang, paths[lang], books, problems, ext_urls)
    check_css(problems)
    check_badges(problems)
    check_sources(problems, books)
    check_sitemap(problems, books)
    check_main_site_isolation(problems)

    print("tilly pages checked: %d   external URLs: %d" % (len(LANGS), len(ext_urls)))
    for where, msg in problems:
        print("FAIL  %-42s %s" % (where, msg))
    print("RESULT: %s (%d problems)" % ("FAIL" if problems else "PASS", len(problems)))
    return 1 if problems else 0


if __name__ == "__main__":
    sys.exit(main())
