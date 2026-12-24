#!/usr/bin/env python3
"""Refresh manifest-derived metadata for the Ryder Game Studio site.

Run from anywhere:  python3 tools/sync_sites.py [--check]

All game mini-sites live in this repo under games/<slug>/ and are edited directly.
For every game in tools/sites.json, this script:
  1. refreshes the game counts in the studio pages (<!--rgs:stat:...--> markers),
  2. rewrites absolute URLs in the root-level pages when base_url changes,
  3. regenerates sitemap.xml and robots.txt from the manifest.

It never copies, overwrites or deletes game pages. With --check it only verifies
that every page listed in the manifest exists on disk.
"""
import datetime
import json
import os
import re
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
MANIFEST = os.path.join(ROOT, 'tools', 'sites.json')


def load_manifest():
    with open(MANIFEST) as f:
        return json.load(f)


def update_stats(games):
    total = len(games)
    live = sum(1 for g in games if g.get('status') == 'live')
    values = {'games': total, 'live': live}
    touched = []
    for dirpath, dirs, files in os.walk(ROOT):
        # tilly/ is a self-contained sub-site with its own QA (tilly/tools/check_links.py)
        dirs[:] = [d for d in dirs if d not in ('games', '.git', 'assets', 'tilly')]
        for name in files:
            if not name.endswith('.html'):
                continue
            path = os.path.join(dirpath, name)
            with open(path, encoding='utf-8') as f:
                html = f.read()
            new = html
            for key, value in values.items():
                new = re.sub(
                    r'(<!--rgs:stat:%s-->).*?(<!--/rgs:stat:%s-->)' % (key, key),
                    lambda m, v=value: m.group(1) + str(v) + m.group(2), new)
            if new != html:
                with open(path, 'w', encoding='utf-8') as f:
                    f.write(new)
                touched.append(os.path.relpath(path, ROOT))
    return values, touched


def update_base_urls(manifest):
    """Keep the absolute URLs baked into the root-level pages (canonical, og:*, 404 links)
    in step with base_url. Each page records the base it was written for in
    <meta name="rgs:base">; when base_url changes, every occurrence is rewritten."""
    base = manifest['base_url'].rstrip('/')
    changed = []
    for name in ['index.html', '404.html', 'press.html', 'support.html', 'privacy.html', 'games/index.html']:
        path = os.path.join(ROOT, name)
        if not os.path.isfile(path):
            continue
        with open(path, encoding='utf-8') as f:
            html = f.read()
        m = re.search(r'<meta name="rgs:base" content="([^"]+)">', html)
        if not m:
            print('  warning: %s has no rgs:base marker; absolute URLs not synced' % name)
            continue
        old = m.group(1).rstrip('/')
        if old == base or old not in html:
            continue
        # the marker itself is rewritten with the rest
        html = html.replace(old, base)
        with open(path, 'w', encoding='utf-8') as f:
            f.write(html)
        changed.append(name)
    return changed


def page_url(base, page):
    """Canonical URL for a repo-relative page. Index pages use the clean directory URL."""
    if page == 'index.html':
        return base + '/'
    if page.endswith('/index.html'):
        return base + '/' + page[:-len('index.html')]
    return base + '/' + page


def write_sitemap_and_robots(manifest):
    base = manifest['base_url'].rstrip('/')
    sites_dir = manifest['sites_dir']
    today = datetime.date.today().isoformat()
    urls = []
    for page in ['index.html', 'games/index.html', 'press.html', 'support.html', 'privacy.html']:
        path = os.path.join(ROOT, page)
        if os.path.isfile(path):
            loc = page_url(base, page)
            urls.append((loc, '1.0' if page == 'index.html' else '0.6'))
    for game in manifest['games']:
        for page in game['pages']:
            loc = page_url(base, '%s/%s/%s' % (sites_dir, game['slug'], page))
            prio = '0.8' if page == 'index.html' else '0.4'
            urls.append((loc, prio))
    lines = ['<?xml version="1.0" encoding="UTF-8"?>',
             '<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">']
    for loc, prio in urls:
        lines += ['  <url>', '    <loc>%s</loc>' % loc, '    <lastmod>%s</lastmod>' % today,
                  '    <priority>%s</priority>' % prio, '  </url>']
    lines.append('</urlset>')
    with open(os.path.join(ROOT, 'sitemap.xml'), 'w', encoding='utf-8') as f:
        f.write('\n'.join(lines) + '\n')
    with open(os.path.join(ROOT, 'robots.txt'), 'w', encoding='utf-8') as f:
        f.write('User-agent: *\nAllow: /\n\nSitemap: %s/sitemap.xml\n' % base)
    return len(urls)


def main():
    check_only = '--check' in sys.argv
    manifest = load_manifest()
    base_url, sites_dir, games = manifest['base_url'], manifest['sites_dir'], manifest['games']

    # sanity: every game must carry at least a marketing page, a privacy page and a support page
    for game in games:
        for required in ('index.html', 'privacy.html', 'support.html'):
            if required not in game['pages']:
                raise SystemExit('%s: missing required page %s in manifest' % (game['slug'], required))

    if check_only:
        problems = 0
        for game in games:
            dst = os.path.join(ROOT, sites_dir, game['slug'])
            for page in game['pages']:
                if not os.path.isfile(os.path.join(dst, page)):
                    print('MISSING  %s/%s/%s' % (sites_dir, game['slug'], page))
                    problems += 1
        print('checked %d games, %d missing pages' % (len(games), problems))
        return 1 if problems else 0

    total_pages = total_bytes = 0
    for game in games:
        dst = os.path.join(ROOT, sites_dir, game['slug'])
        missing = [p for p in game['pages'] if not os.path.isfile(os.path.join(dst, p))]
        if missing:
            raise SystemExit('%s: pages missing in %s: %s' % (
                game['slug'], os.path.relpath(dst, ROOT), ', '.join(missing)))
        pages = len(game['pages'])
        size = sum(os.path.getsize(os.path.join(dp, n)) for dp, _d, fs in os.walk(dst) for n in fs)
        print('  %-12s %3d pages  %6.1f MB' % (game['slug'], pages, size / 1e6))
        total_pages += pages
        total_bytes += size

    values, touched = update_stats(games)
    rebased = update_base_urls(manifest)
    count = write_sitemap_and_robots(manifest)
    print('%d games, %d listed pages, %.1f MB' % (len(games), total_pages, total_bytes / 1e6))
    print('stats: %s (updated %s)' % (values, ', '.join(touched) or 'nothing'))
    if rebased:
        print('base url: rewrote %s' % ', '.join(rebased))
    print('sitemap.xml: %d urls; robots.txt written' % count)
    return 0


if __name__ == '__main__':
    sys.exit(main())
