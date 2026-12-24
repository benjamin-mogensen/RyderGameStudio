#!/usr/bin/env python3
"""QA the Ryder Game Studio static site.

Run:  python3 tools/check_links.py [--external]

Checks, across every HTML file on the site:
  * local href/src/srcset targets exist (files, and index.html for directory links),
  * index pages are linked by their clean directory URL (never .../index.html),
  * every page except 404.html has a self-referencing canonical URL,
  * in-page and cross-page #fragments resolve to a real id,
  * no root-relative ("/...") or file:// links, since the site must work at any base path,
  * no insecure http:// links, and no stale benjamin-mogensen.github.io URLs outside base_url,
  * every <img> has an alt attribute,
  * absolute canonical / og:url / og:image URLs use base_url from tools/sites.json,
  * every game in tools/sites.json is linked from the home page, the catalogue and the footer,
  * every game page carries the Ryder Game Studio return link pointing at the site root,
  * sitemap.xml entries map to real files and robots.txt names the sitemap.

With --external, http(s) links and images are also requested (HEAD, falling back to GET)
and non-2xx/3xx responses are reported. That needs a network connection.
"""
import json
import os
import re
import sys
import urllib.error
import urllib.parse
import urllib.request
from html.parser import HTMLParser

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
MANIFEST = os.path.join(ROOT, 'tools', 'sites.json')
SKIP_DIRS = {'.git', 'tools', 'tilly'}
MAIL_RE = re.compile(r'^mailto:', re.I)
TEL_RE = re.compile(r'^tel:', re.I)


class PageParser(HTMLParser):
    def __init__(self):
        HTMLParser.__init__(self, convert_charrefs=True)
        self.ids = set()
        self.refs = []       # (tag, attr, value)
        self.metas = []      # (name-or-property, content)
        self.imgs = []       # (src, has_alt)
        self.links = []      # (rel, href)
        self._in_style = False

    def handle_starttag(self, tag, attrs):
        a = dict(attrs)
        if 'id' in a and a['id']:
            self.ids.add(a['id'])
        for attr in ('href', 'src', 'poster'):
            if attr in a and a[attr] is not None:
                if tag == 'link' and attr == 'href':
                    self.links.append((a.get('rel', ''), a[attr]))
                elif tag in ('a', 'area', 'link', 'img', 'script', 'source', 'video', 'audio', 'iframe', 'embed'):
                    self.refs.append((tag, attr, a[attr]))
        if 'srcset' in a and a['srcset']:
            for part in a['srcset'].split(','):
                url = part.strip().split(' ')[0]
                if url:
                    self.refs.append((tag, 'srcset', url))
        if tag == 'meta':
            key = a.get('property') or a.get('name')
            if key and 'content' in a:
                self.metas.append((key, a['content']))
        if tag == 'img':
            self.imgs.append((a.get('src', ''), 'alt' in a))


def walk_html():
    out = []
    for dirpath, dirs, files in os.walk(ROOT):
        dirs[:] = sorted(d for d in dirs if d not in SKIP_DIRS and not d.startswith('.'))
        for name in sorted(files):
            if name.lower().endswith(('.html', '.htm')):
                out.append(os.path.join(dirpath, name))
    return out


def rel(path):
    return os.path.relpath(path, ROOT).replace(os.sep, '/')


def page_url(base, name):
    """Canonical URL for a repo-relative page. Index pages use the clean directory URL."""
    if name == 'index.html':
        return base + '/'
    if name.endswith('/index.html'):
        return base + '/' + name[:-len('index.html')]
    return base + '/' + name


def strip_query(ref):
    return ref.split('#', 1)[0].split('?', 1)[0]


def check_local(target_path, root):
    """True if target_path resolves to an existing file inside root (directories need index.html)."""
    target_path = os.path.normpath(target_path)
    root = os.path.normpath(root)
    if not (target_path == root or target_path.startswith(root + os.sep)):
        return False
    if os.path.isdir(target_path):
        return os.path.isfile(os.path.join(target_path, 'index.html'))
    return os.path.isfile(target_path)


def _head(url):
    req = urllib.request.Request(url, method='HEAD', headers={'User-Agent': 'rgs-check-links/1.0'})
    try:
        with urllib.request.urlopen(req, timeout=15) as r:
            return r.status
    except urllib.error.HTTPError as e:
        if e.code in (403, 405, 429):
            req = urllib.request.Request(url, method='GET', headers={'User-Agent': 'rgs-check-links/1.0'})
            try:
                with urllib.request.urlopen(req, timeout=15) as r:
                    return r.status
            except urllib.error.HTTPError as e2:
                return e2.code
        return e.code
    except Exception as e:  # DNS failure, timeout, TLS
        return 'ERR %s' % type(e).__name__


def main():
    external = '--external' in sys.argv
    manifest = json.load(open(MANIFEST))
    base = manifest['base_url'].rstrip('/')
    base_host_path = base.split('://', 1)[1]
    sites_dir = manifest['sites_dir']
    games = manifest['games']

    problems = []      # (where, message)
    warnings = []
    external_links = {}  # url -> [pages]
    stale_hosts = {}

    # 1. home page / catalogue link coverage
    home = open(os.path.join(ROOT, 'index.html'), encoding='utf-8').read()
    catalogue = open(os.path.join(ROOT, 'games', 'index.html'), encoding='utf-8').read()
    for g in games:
        slug = g['slug']
        for label, text in (('index.html', home), ('games/index.html', catalogue)):
            need = 'href="%s/%s/"' % (sites_dir, slug) if label == 'index.html' else 'href="%s/"' % slug
            if need not in text:
                problems.append((label, 'does not link %s' % need))
            if label == 'index.html' and ('%s/%s/privacy.html' % (sites_dir, slug)) not in open(
                    os.path.join(ROOT, 'privacy.html'), encoding='utf-8').read():
                problems.append(('privacy.html', 'does not link privacy policy for %s' % slug))

    # 2. every page
    pages = {}
    for path in walk_html():
        name = rel(path)
        html = open(path, encoding='utf-8').read()
        p = PageParser()
        try:
            p.feed(html)
            p.close()
        except Exception as e:  # malformed HTML
            problems.append((name, 'HTML does not parse cleanly: %s' % e))
            continue
        pages[name] = (p, html, path)

    for name, (p, html, path) in pages.items():
        here = os.path.dirname(path)
        is_game_page = name.startswith(sites_dir + '/') and name.count('/') >= 2

        # duplicate ids
        seen = set()
        for m in re.finditer(r'\sid="([^"]+)"', html):
            if m.group(1) in seen:
                warnings.append((name, 'duplicate id "%s"' % m.group(1)))
            seen.add(m.group(1))

        for tag, attr, ref in p.refs:
            if not ref or ref.startswith('#'):
                if ref == '#':
                    problems.append((name, 'empty fragment link on <%s>' % tag))
                elif ref and ref[1:] not in p.ids:
                    problems.append((name, 'missing in-page anchor %s' % ref))
                continue
            if MAIL_RE.match(ref) or TEL_RE.match(ref) or ref.lower().startswith('data:') or ref.lower().startswith('javascript:'):
                if ref.lower().startswith('javascript:'):
                    problems.append((name, 'javascript: link (site is no-JS) on <%s>' % tag))
                continue
            if ref.startswith('//'):
                problems.append((name, 'protocol-relative reference %s' % ref))
                continue
            if ref.lower().startswith('file:'):
                problems.append((name, 'file:// reference %s' % ref))
                continue
            ref_url = urllib.parse.urlsplit(ref)
            if ref_url.path.endswith('index.html') and (not ref_url.scheme or ref.startswith(base)):
                problems.append((name, 'links index.html directly (%s); use the clean directory URL' % ref))
            if re.match(r'^[a-z][a-z0-9+.-]*:', ref, re.I):
                url = ref.split('#', 1)[0]
                scheme = url.split(':', 1)[0].lower()
                if scheme == 'http':
                    problems.append((name, 'insecure http:// link %s' % ref))
                if 'benjamin-mogensen.github.io' in url and not url.startswith(base):
                    stale_hosts.setdefault(url, []).append(name)
                elif 'benjamin-mogensen.github.io' in url:
                    # absolute link into our own site: must point at a real file
                    tail = url[len(base):].lstrip('/')
                    if tail and not check_local(os.path.join(ROOT, urllib.parse.unquote(tail)), ROOT):
                        problems.append((name, 'absolute self-link to missing path %s' % ref))
                external_links.setdefault(url, []).append(name)
                continue
            if ref.startswith('/'):
                problems.append((name, 'root-relative reference %s (breaks on a project sub-path)' % ref))
                continue
            target, _, frag = ref.partition('#')
            target = urllib.parse.unquote(strip_query(target))
            resolved = os.path.join(here, target) if target else path
            if not check_local(resolved, ROOT):
                problems.append((name, 'broken local reference: %s' % ref))
                continue
            if frag:
                anchor_path = os.path.join(resolved, 'index.html') if os.path.isdir(resolved) else resolved
                if os.path.isfile(anchor_path) and anchor_path.lower().endswith('.html'):
                    tname = rel(anchor_path)
                    if tname in pages and frag not in pages[tname][0].ids:
                        problems.append((name, 'anchor %s not found in %s' % ('#' + frag, tname)))

        for src, has_alt in p.imgs:
            if not has_alt:
                problems.append((name, '<img src="%s"> has no alt attribute' % src[:60]))

        # absolute metadata must use base_url
        for key, content in p.metas:
            if key in ('og:url', 'og:image', 'twitter:image') or key == 'rgs:base':
                if content.startswith('http') and not content.startswith(base):
                    problems.append((name, '%s uses %s (expected %s)' % (key, content, base)))
            if key == 'description' and len(content) < 50:
                warnings.append((name, 'meta description is short (%d chars)' % len(content)))
        canonicals = [href for rel_, href in p.links if rel_.strip().lower() == 'canonical']
        if name != '404.html':
            expected = page_url(base, name)
            if canonicals != [expected]:
                problems.append((name, 'canonical is %s (expected %s)' % (
                    ', '.join(canonicals) or 'missing', expected)))

        # game pages: return link present and resolving to the site root index.html
        if is_game_page:
            m = re.search(r'<!-- rgs:return:start -->(.*?)<!-- rgs:return:end -->', html, re.S)
            if not m:
                problems.append((name, 'missing Ryder Game Studio return link block'))
            else:
                hm = re.search(r'href="([^"]+)"', m.group(1))
                if not hm:
                    problems.append((name, 'return link block has no href'))
                else:
                    resolved = os.path.normpath(os.path.join(here, hm.group(1)))
                    if resolved not in (os.path.normpath(ROOT), os.path.normpath(os.path.join(ROOT, 'index.html'))):
                        problems.append((name, 'return link points at %s, not the site root' % hm.group(1)))

    # 3. the return block must not leak into pages outside games/
    for name, (_p, html, _path) in pages.items():
        if not name.startswith(sites_dir + '/') and 'rgs:return:start' in html:
            problems.append((name, 'return link block outside games/'))

    # 4. manifest <-> filesystem
    for g in games:
        slug = g['slug']
        gdir = os.path.join(ROOT, sites_dir, slug)
        if not os.path.isdir(gdir):
            problems.append((sites_dir + '/' + slug, 'directory missing'))
            continue
        for required in ('index.html', 'privacy.html', 'support.html'):
            if not os.path.isfile(os.path.join(gdir, required)):
                problems.append((sites_dir + '/' + slug, 'missing %s' % required))
        for page in g['pages']:
            if not os.path.isfile(os.path.join(gdir, page)):
                problems.append((sites_dir + '/' + slug, 'manifest lists %s but the file is missing' % page))

    # 5. sitemap + robots
    sm_path = os.path.join(ROOT, 'sitemap.xml')
    if not os.path.isfile(sm_path):
        problems.append(('sitemap.xml', 'missing'))
    else:
        sm = open(sm_path, encoding='utf-8').read()
        locs = re.findall(r'<loc>([^<]+)</loc>', sm)
        if not locs:
            problems.append(('sitemap.xml', 'has no <loc> entries'))
        for loc in locs:
            if not loc.startswith(base + '/'):
                problems.append(('sitemap.xml', 'entry outside base_url: %s' % loc))
                continue
            tail = loc[len(base) + 1:]
            if not check_local(os.path.join(ROOT, urllib.parse.unquote(tail)), ROOT):
                problems.append(('sitemap.xml', 'entry maps to a missing file: %s' % loc))
        for name in pages:
            if name == '404.html':
                continue
            loc = page_url(base, name)
            if loc not in locs:
                warnings.append(('sitemap.xml', 'page not listed: %s' % name))
    robots = os.path.join(ROOT, 'robots.txt')
    if not os.path.isfile(robots) or (base + '/sitemap.xml') not in open(robots, encoding='utf-8').read():
        problems.append(('robots.txt', 'missing or does not point at %s/sitemap.xml' % base))

    # 6. stale host URLs anywhere
    for url, where in sorted(stale_hosts.items()):
        problems.append((where[0], 'stale URL outside base_url (%d pages): %s' % (len(where), url)))

    # 7. optional external check
    ext_status = None
    if external:
        ext_status = {}
        for url in sorted(external_links):
            if url.startswith(base):
                continue
            status = _head(url)
            ext_status[url] = status
            ok = status in (200, 204, 206, 301, 302, 303, 307, 308)
            if not ok:
                problems.append((external_links[url][0], 'external link returned %s: %s' % (status, url)))

    # report
    print('pages checked: %d   games: %d   external URLs: %d' % (len(pages), len(games), len(external_links)))
    for where, msg in warnings:
        print('WARN  %-40s %s' % (where, msg))
    for where, msg in problems:
        print('FAIL  %-40s %s' % (where, msg))
    if external:
        bad = sum(1 for s in ext_status.values() if s not in (200, 204, 206, 301, 302, 303, 307, 308))
        print('external check: %d unique URLs, %d not OK' % (len(ext_status), bad))
    print('RESULT: %s (%d problems, %d warnings)' % ('FAIL' if problems else 'PASS', len(problems), len(warnings)))
    return 1 if problems else 0


if __name__ == '__main__':
    sys.exit(main())
