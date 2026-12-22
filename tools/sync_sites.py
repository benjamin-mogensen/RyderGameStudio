#!/usr/bin/env python3
"""Mirror the sibling game sites into games/<slug>/ under the Ryder Game Studio site.

Run from anywhere:  python3 tools/sync_sites.py [--check]

For every game in tools/sites.json that names a sibling repo in `source`, it:
  1. copies the sibling repo (e.g. ../sudoku-site) to games/<slug>/ (no .git, README, .gitignore),
  2. rewrites the old benjamin-mogensen.github.io/<source>/ URLs to <base_url>/games/<slug>/,
  3. injects a small "Ryder Game Studio" return link before </body> on every page,
  4. refreshes the game counts in the main site (<!--rgs:stat:...--> markers),
  5. regenerates sitemap.xml and robots.txt from the manifest.

The sibling repos stay the source of truth for those games' pages; re-run this after
pulling them. A game with `"source": null` is studio-owned: its pages in games/<slug>/
are edited directly in this repo, so the sync skips it and never deletes or overwrites
them, while `--check`, the counters and sitemap.xml still cover it. Nothing outside
games/<slug>/, sitemap.xml, robots.txt and the stat markers is ever modified.
"""
import datetime
import json
import os
import re
import shutil
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
WORKSPACE = os.path.dirname(ROOT)
MANIFEST = os.path.join(ROOT, 'tools', 'sites.json')
EXCLUDE = {'.git', '.gitignore', '.nojekyll', 'README.md', '.DS_Store', 'Thumbs.db'}

RETURN_START = '<!-- rgs:return:start -->'
RETURN_END = '<!-- rgs:return:end -->'
RETURN_TEMPLATE = '''<!-- rgs:return:start -->
<style>
.rgs-return{display:flex;justify-content:center;margin:0;padding:1.5rem 1rem 1.75rem;font:600 .68rem/1.4 -apple-system,BlinkMacSystemFont,"Segoe UI",Roboto,Helvetica,Arial,sans-serif;letter-spacing:.18em;text-transform:uppercase;text-align:center}
.rgs-return a{display:inline-flex;align-items:center;gap:.6em;padding:.45em .2em;color:inherit;opacity:.62;text-decoration:none;border:0}
.rgs-return a:hover,.rgs-return a:focus-visible{opacity:1;text-decoration:none}
.rgs-return svg{width:.74em;height:.66em;flex:none;fill:#EF3A17}
</style>
<nav class="rgs-return" aria-label="Studio"><a href="__HREF__"><svg viewBox="0 0 67 63" aria-hidden="true"><path d="M0 0v63h67z"/></svg>Ryder Game Studio</a></nav>
<!-- rgs:return:end -->'''


def load_manifest():
    with open(MANIFEST) as f:
        return json.load(f)


def is_studio_owned(game):
    """True when the game's pages live directly in this repo (`"source": null`)."""
    return game.get('source') is None


def mirror_game(game, sites_dir, base_url):
    slug, source = game['slug'], game['source']
    # `source` is the legacy GitHub repo name (also the URL prefix rewritten below);
    # `source_dir` optionally names a differently-named local checkout.
    src = os.path.join(WORKSPACE, game.get('source_dir', source))
    dst = os.path.join(ROOT, sites_dir, slug)
    if not os.path.isdir(src):
        raise SystemExit('missing sibling repo: %s (expected at %s)' % (game.get('source_dir', source), src))

    if os.path.isdir(dst):
        shutil.rmtree(dst)
    shutil.copytree(src, dst, ignore=shutil.ignore_patterns(*EXCLUDE))

    legacy = 'https://benjamin-mogensen.github.io/%s/' % source
    new = '%s/%s/%s/' % (base_url.rstrip('/'), sites_dir, slug)

    pages, rewritten = 0, 0
    for dirpath, _dirs, files in os.walk(dst):
        for name in sorted(files):
            if not name.lower().endswith(('.html', '.htm')):
                continue
            path = os.path.join(dirpath, name)
            with open(path, encoding='utf-8') as f:
                html = f.read()
            original = html

            # 1. drop any earlier return block, then inject a fresh one before </body>
            html = re.sub(re.escape(RETURN_START) + r'.*?' + re.escape(RETURN_END) + r'\n?', '', html, flags=re.S)
            href = os.path.relpath(os.path.join(ROOT, 'index.html'), dirpath).replace(os.sep, '/')
            snippet = RETURN_TEMPLATE.replace('__HREF__', href)
            if re.search(r'</body>', html, flags=re.I):
                html = re.sub(r'</body>', lambda m: snippet + '\n</body>', html, count=1, flags=re.I)
            else:
                print('  warning: no </body> in %s' % os.path.relpath(path, ROOT))
                html = html.rstrip() + '\n' + snippet + '\n'

            # 2. point canonical / og / press-kit absolute URLs at the new home
            if legacy in html:
                html = html.replace(legacy, new)
                rewritten += 1

            if html != original:
                with open(path, 'w', encoding='utf-8') as f:
                    f.write(html)
            pages += 1
    return dst, pages, rewritten


def update_stats(games):
    total = len(games)
    live = sum(1 for g in games if g.get('status') == 'live')
    values = {'games': total, 'live': live}
    touched = []
    for dirpath, dirs, files in os.walk(ROOT):
        dirs[:] = [d for d in dirs if d not in ('games', 'Art', '.git', 'assets')]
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


def write_sitemap_and_robots(manifest):
    base = manifest['base_url'].rstrip('/')
    sites_dir = manifest['sites_dir']
    today = datetime.date.today().isoformat()
    urls = []
    for page in ['index.html', 'games/index.html', 'press.html', 'support.html', 'privacy.html']:
        path = os.path.join(ROOT, page)
        if os.path.isfile(path):
            loc = base + '/' + ('' if page == 'index.html' else page)
            urls.append((loc, '1.0' if page == 'index.html' else '0.6'))
    for game in manifest['games']:
        for page in game['pages']:
            loc = '%s/%s/%s/%s' % (base, sites_dir, game['slug'], page)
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

    # sanity: every game must say where its pages come from (`source`: sibling repo name,
    # or null when the studio owns games/<slug>/ directly) and must carry at least a
    # marketing page, a privacy page and a support page
    for game in games:
        if 'source' not in game or game['source'] == '':
            raise SystemExit('%s: manifest needs a sibling repo in "source" or null for studio-owned pages' % game['slug'])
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

    mirrored_games = 0
    total_pages = total_bytes = total_rewritten = 0
    for game in games:
        if is_studio_owned(game):
            dst = os.path.join(ROOT, sites_dir, game['slug'])
            missing = [p for p in game['pages'] if not os.path.isfile(os.path.join(dst, p))]
            if missing:
                raise SystemExit('%s: studio-owned pages missing in %s: %s' % (
                    game['slug'], os.path.relpath(dst, ROOT), ', '.join(missing)))
            pages = len(game['pages'])
            size = sum(os.path.getsize(os.path.join(dp, n)) for dp, _d, fs in os.walk(dst) for n in fs)
            print('  %-12s <- %-18s %3d pages  %6.1f MB  kept as-is (studio-owned)' % (
                game['slug'], 'studio-owned', pages, size / 1e6))
            continue
        dst, pages, rewritten = mirror_game(game, sites_dir, base_url)
        mirrored_games += 1
        size = sum(os.path.getsize(os.path.join(dp, n)) for dp, _d, fs in os.walk(dst) for n in fs)
        missing = [p for p in game['pages'] if not os.path.isfile(os.path.join(dst, p))]
        note = '' if not missing else '  MISSING: %s' % ', '.join(missing)
        print('  %-12s <- %-18s %3d pages  %6.1f MB  %d url rewrites%s' % (
            game['slug'], game['source'], pages, size / 1e6, rewritten, note))
        total_pages += pages
        total_bytes += size
        total_rewritten += rewritten

    values, touched = update_stats(games)
    rebased = update_base_urls(manifest)
    count = write_sitemap_and_robots(manifest)
    print('mirrored %d games, %d pages, %.1f MB, %d URL rewrites' % (
        mirrored_games, total_pages, total_bytes / 1e6, total_rewritten))
    print('stats: %s (updated %s)' % (values, ', '.join(touched) or 'nothing'))
    if rebased:
        print('base url: rewrote %s' % ', '.join(rebased))
    print('sitemap.xml: %d urls; robots.txt written' % count)
    return 0


if __name__ == '__main__':
    sys.exit(main())
