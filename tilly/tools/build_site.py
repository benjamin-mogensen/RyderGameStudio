#!/usr/bin/env python3
"""Build the Tilly the Tiger pages from tools/books.json and tools/ui.json.

Run from the repository root:
    python3 tilly/tools/build_site.py

Writes tilly/index.html (English), tilly/<lang>/index.html for French,
Spanish, Danish, Simplified Chinese, Japanese and Vietnamese, and
tilly/sitemap.xml. The generated HTML and sitemap are committed, so the
published site has no build step at serve time. Every local href and src is
relative, and the pages never link to the main Ryder Game Studio site.
"""
from __future__ import annotations

import datetime
import html
import json
import sys
from pathlib import Path

TOOLS_DIR = Path(__file__).resolve().parent
TILLY_DIR = TOOLS_DIR.parent
BASE_URL = "https://rydergamestudio.com/tilly"
LANGS = ["en", "fr", "es", "da", "zh", "ja", "vi"]
LANGS_JSON = "tools/books.json"
UI_JSON = "tools/ui.json"


def esc(value: object) -> str:
    return html.escape(str(value), quote=True)


SPRITE = """
<svg class="icon-sprite" xmlns="http://www.w3.org/2000/svg" aria-hidden="true" focusable="false">
  <symbol id="icon-play" viewBox="0 0 24 24"><path d="M9 6.1 18.6 12 9 17.9Z" fill="currentColor" stroke="currentColor" stroke-width="2" stroke-linejoin="round"/></symbol>
  <symbol id="icon-external" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.2" stroke-linecap="round" stroke-linejoin="round"><path d="M8.4 15.6 15.6 8.4M9.8 8.4h5.8v5.8"/></symbol>
  <symbol id="icon-arrow-down" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.2" stroke-linecap="round" stroke-linejoin="round"><path d="M12 5v14m-5.2-5.2L12 19l5.2-5.2"/></symbol>
  <symbol id="icon-arrow-right" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.2" stroke-linecap="round" stroke-linejoin="round"><path d="M5 12h14m-5.2-5.2L19 12l-5.2 5.2"/></symbol>
  <symbol id="icon-arrow-up" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.2" stroke-linecap="round" stroke-linejoin="round"><path d="M12 19V5m-5.2 5.2L12 5l5.2 5.2"/></symbol>
  <symbol id="icon-globe" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><circle cx="12" cy="12" r="8.6"/><path d="M3.5 12h17M12 3.4c3.1 3.3 3.1 14 0 17.2-3.1-3.2-3.1-13.9 0-17.2Z"/></symbol>
  <symbol id="icon-chevron" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.2" stroke-linecap="round" stroke-linejoin="round"><path d="m6.5 9.2 5.5 5.6 5.5-5.6"/></symbol>
  <symbol id="icon-clock" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><circle cx="12" cy="12" r="8.6"/><path d="M12 7.6V12l3 1.8"/></symbol>
  <symbol id="icon-info" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><circle cx="12" cy="12" r="8.6"/><path d="M12 11v5.3M12 7.8v.2"/></symbol>
  <symbol id="icon-check" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.3" stroke-linecap="round" stroke-linejoin="round"><path d="m5.4 12.6 4.2 4.2 9-9.6"/></symbol>
  <symbol id="icon-heart" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><path d="M12 19.6S5 15.4 5 10.4A4 4 0 0 1 12 7.6a4 4 0 0 1 7 2.8c0 5-7 9.2-7 9.2Z"/></symbol>
  <symbol id="icon-book" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><path d="M4.5 6.2c2.4-.7 5.1-.4 7.5 1v11.6c-2.4-1.4-5.1-1.7-7.5-1ZM19.5 6.2c-2.4-.7-5.1-.4-7.5 1v11.6c2.4-1.4 5.1-1.7 7.5-1ZM12 7.2v11.6"/></symbol>
  <symbol id="icon-brush" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><path d="M19.6 4.4c-3.7 2.3-7.2 5.4-10 9.2M9.6 13.5l1.9 2.4M6.2 13.1c-1.8 1.2-2.3 3.4-1.7 5.7 2.2-.4 4.2-1.5 5.2-3.6"/></symbol>
  <symbol id="motif-sprig" viewBox="0 0 96 96">
    <path d="M13 84C29 68 47 45 65 17" fill="none" stroke="#3f6f5a" stroke-width="3" stroke-linecap="round"/>
    <path d="M33 63C22 62 14 56 11 47c10-1 18 5 22 16Z" fill="#a9c6a4" stroke="#3f6f5a" stroke-width="2" stroke-linejoin="round"/>
    <path d="M47 45c1-10 7-17 16-20 1 9-5 17-16 20Z" fill="#a9c6a4" stroke="#3f6f5a" stroke-width="2" stroke-linejoin="round"/>
    <path d="M24 72c-9 1-17-3-22-10 9-3 17 1 22 10Z" fill="#c7d9ba" stroke="#3f6f5a" stroke-width="2" stroke-linejoin="round"/>
    <path d="M57 31c4-6 10-9 17-9-2 7-8 11-17 9Z" fill="#c7d9ba" stroke="#3f6f5a" stroke-width="2" stroke-linejoin="round"/>
    <path d="M62 54c2-4 5-6 9-7M70 62c3-3 6-4 10-4M56 66c1-4 4-7 8-8" fill="none" stroke="#3f6f5a" stroke-width="2" stroke-linecap="round"/>
    <circle cx="62" cy="54" r="5.6" fill="#b84a37"/>
    <circle cx="74" cy="62" r="4.8" fill="#c96b55"/>
    <circle cx="56" cy="70" r="4" fill="#b84a37"/>
    <circle cx="35" cy="52" r="3.6" fill="#3d7d9a"/>
    <circle cx="41" cy="61" r="2.8" fill="#5a94ac"/>
  </symbol>
</svg>
"""


def icon(name: str, cls: str = "") -> str:
    extra = f" {cls}" if cls else ""
    return (
        f'<svg class="icon{extra}" aria-hidden="true" focusable="false">'
        f'<use href="#icon-{name}"></use></svg>'
    )


def motif(cls: str) -> str:
    return (
        f'<svg class="{cls}" aria-hidden="true" focusable="false">'
        '<use href="#motif-sprig"></use></svg>'
    )


def picture(
    prefix: str,
    base: str,
    alt: str,
    width: int,
    height: int,
    *,
    cls: str = "",
    lazy: bool = True,
    sizes: str | None = None,
) -> str:
    """WebP + JPEG pair built from assets/<base>.{webp,jpg}."""
    class_attr = f' class="{cls}"' if cls else ""
    loading = ' loading="lazy"' if lazy else ""
    sizes_attr = f' sizes="{esc(sizes)}"' if sizes else ""
    return (
        f"<picture{class_attr}>"
        f'<source type="image/webp" srcset="{prefix}assets/{base}.webp"{sizes_attr}>'
        f'<img src="{prefix}assets/{base}.jpg" alt="{esc(alt)}" width="{width}" height="{height}"'
        f'{sizes_attr}{loading} decoding="async">'
        "</picture>"
    )


def rel_home(lang: str) -> str:
    """Relative link to this edition's canonical page (clean directory URL)."""
    return "./" if lang == "en" else "../"


def rel_page(lang: str, target_lang: str, meta: dict) -> str:
    """Relative link from the page in `lang` to the page in `target_lang`."""
    if target_lang == lang:
        return "./"
    up = "" if lang == "en" else "../"
    return f"{up}{meta['path']}"


def page_url(lang: str, meta: dict) -> str:
    return f"{BASE_URL}/{meta['path']}"


def sitemap_xml(books: dict) -> str:
    """Sitemap of the seven canonical language URLs with hreflang alternates."""
    today = datetime.date.today().isoformat()
    urls = [(code, page_url(code, books["languages"][code])) for code in LANGS]
    alternates = [
        f'    <xhtml:link rel="alternate" hreflang="{books["languages"][code]["hreflang"]}" href="{url}"/>'
        for code, url in urls
    ]
    alternates.append(f'    <xhtml:link rel="alternate" hreflang="x-default" href="{BASE_URL}/"/>')
    lines = [
        '<?xml version="1.0" encoding="UTF-8"?>',
        '<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9"',
        '        xmlns:xhtml="http://www.w3.org/1999/xhtml">',
    ]
    for code, url in urls:
        lines += [
            '  <url>',
            f'    <loc>{url}</loc>',
            f'    <lastmod>{today}</lastmod>',
            f'    <priority>{"1.0" if code == "en" else "0.8"}</priority>',
        ]
        lines += alternates
        lines.append('  </url>')
    lines.append('</urlset>')
    return '\n'.join(lines) + '\n'


def lang_name(lang: str, books: dict) -> str:
    """This edition's localized series name (from its own publishing metadata)."""
    return books["books"][0]["editions"][lang]["series"]


def head_html(lang: str, ui: dict, books: dict, meta: dict, prefix: str) -> str:
    page_urls = {code: BASE_URL + "/" + LANG_META(code, books)["path"] for code in LANGS}
    canonical = page_url(lang, meta)
    og_image = f"{BASE_URL}/assets/brand/og-{lang}.jpg"
    alternates = "\n".join(
        f'<link rel="alternate" hreflang="{LANG_META(code, books)["hreflang"]}" href="{page_urls[code]}">'
        for code in LANGS
    )
    locale_alts = "\n".join(
        f'<meta property="og:locale:alternate" content="{LANG_META(code, books)["og_locale"]}">'
        for code in LANGS
        if code != lang
    )
    return f"""<!doctype html>
<html lang="{meta['html_lang']}">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>{esc(ui['meta_title'])}</title>
<meta name="description" content="{esc(ui['meta_description'])}">
<meta name="author" content="Ben Ryder">
<meta name="robots" content="index,follow">
<meta name="theme-color" content="#fbf5e8">
<link rel="canonical" href="{canonical}">
{alternates}
<link rel="alternate" hreflang="x-default" href="{BASE_URL}/">
<meta property="og:type" content="website">
<meta property="og:site_name" content="{esc(books['books'][0]['editions'][lang]['series'])}">
<meta property="og:title" content="{esc(ui['meta_title'])}">
<meta property="og:description" content="{esc(ui['meta_description'])}">
<meta property="og:url" content="{canonical}">
<meta property="og:image" content="{og_image}">
<meta property="og:image:width" content="1200">
<meta property="og:image:height" content="630">
<meta property="og:image:alt" content="{esc(ui['hero_alt'])}">
<meta property="og:locale" content="{meta['og_locale']}">
{locale_alts}
<meta name="twitter:card" content="summary_large_image">
<meta name="twitter:title" content="{esc(ui['meta_title'])}">
<meta name="twitter:description" content="{esc(ui['meta_description'])}">
<meta name="twitter:image" content="{og_image}">
<link rel="icon" href="{prefix}assets/brand/favicon.ico" sizes="any">
<link rel="icon" type="image/png" href="{prefix}assets/brand/favicon-32.png">
<link rel="apple-touch-icon" href="{prefix}assets/brand/apple-touch-icon.png">
<link rel="preload" href="{prefix}assets/fonts/Fraunces-Variable.woff2" as="font" type="font/woff2" crossorigin>
<link rel="preload" href="{prefix}assets/fonts/Nunito-Variable.woff2" as="font" type="font/woff2" crossorigin>
<link rel="stylesheet" href="{prefix}assets/css/site.css">
</head>"""


def LANG_META(code: str, books: dict) -> dict:
    return books["languages"][code]


def header_html(lang: str, ui: dict, books: dict, meta: dict, prefix: str) -> str:
    series = lang_name(lang, books)
    lang_items = []
    for code in LANGS:
        lm = books["languages"][code]
        href = rel_page(lang, code, lm)
        current = ' aria-current="page"' if code == lang else ""
        lang_items.append(
            f'<li><a href="{href}" hreflang="{lm["hreflang"]}" lang="{lm["html_lang"]}"{current}>'
            f'{esc(lm["native"])}<span lang="{lm["html_lang"]}">{esc(lang_name(code, books))}</span></a></li>'
        )
    nav = ui["nav"]
    return f"""<body class="lang-{lang}" id="top">
<a class="skip-link" href="#main">{esc(ui['skip'])}</a>
{SPRITE}
<header class="site-header">
  <div class="site-header__inner">
    <a class="brand" href="{rel_home(lang)}">
      {picture(prefix, 'brand/avatar-96', '', 96, 96, cls='brand__avatar', lazy=False)}
      <span class="brand__name" lang="{meta['html_lang']}">{esc(series)}</span>
    </a>
    <nav class="site-nav" aria-label="{esc(ui['nav_label'])}">
      <a href="#books">{esc(nav['books'])}</a>
      <a href="#read">{esc(nav['read'])}</a>
      <a href="#friends">{esc(nav['friends'])}</a>
      <a href="#grownups">{esc(nav['grownups'])}</a>
    </nav>
    <details class="lang-switch">
      <summary aria-label="{esc(ui['language_switch_aria'])}">
        {icon('globe')}
        <span class="lang-switch__current" lang="{meta['html_lang']}">{esc(meta['native'])}</span>
        {icon('chevron', 'lang-switch__chev')}
      </summary>
      <ul class="lang-switch__menu">
        {''.join(lang_items)}
      </ul>
    </details>
  </div>
</header>
<main id="main">"""


def hero_html(lang: str, ui: dict, books: dict, meta: dict, prefix: str) -> str:
    series = lang_name(lang, books)
    facts = "".join(
        f'<div class="hero__fact"><dt class="hero__fact-label">{esc(label)}</dt>'
        f'<dd class="hero__fact-value">{esc(value)}</dd></div>'
        for value, label in ui["hero_facts"]
    )
    art = f"""<picture class="hero__art">
      <source media="(max-width: 840px)" type="image/webp" srcset="{prefix}assets/hero/berries-art-720.webp 720w, {prefix}assets/hero/berries-art.webp 1200w" sizes="100vw">
      <source media="(max-width: 840px)" type="image/jpeg" srcset="{prefix}assets/hero/berries-art-720.jpg 720w, {prefix}assets/hero/berries-art.jpg 1200w" sizes="100vw">
      <source type="image/webp" srcset="{prefix}assets/hero/berries-800.webp 800w, {prefix}assets/hero/berries-1500.webp 1500w" sizes="(min-width: 841px) 66vw, 100vw">
      <img src="{prefix}assets/hero/berries-1500.jpg" srcset="{prefix}assets/hero/berries-800.jpg 800w, {prefix}assets/hero/berries-1500.jpg 1500w" sizes="(min-width: 841px) 66vw, 100vw" alt="{esc(ui['hero_alt'])}" width="1500" height="938" fetchpriority="high" decoding="async">
    </picture>"""
    return f"""<section class="hero" aria-labelledby="hero-title">
  <div class="hero__inner">
    <div class="hero__copy">
      <h1 class="hero__title display" id="hero-title" lang="{meta['html_lang']}">{esc(series)}</h1>
      <svg class="hero__squiggle" viewBox="0 0 220 14" aria-hidden="true" focusable="false"><path d="M3 9.2c25-6.4 45-6.4 68-1.2s47 4.6 73-1 48-4.4 73 .6" fill="none" stroke="currentColor" stroke-width="3.2" stroke-linecap="round"/></svg>
      <p class="hero__lede">{esc(ui['hero_lede'])}</p>
      <div class="hero__actions">
        <a class="btn btn--primary" href="#books">{esc(ui['hero_primary'])}{icon('arrow-down')}</a>
        <a class="btn btn--ghost" href="#read"><span class="play-mark" aria-hidden="true">{icon('play')}</span>{esc(ui['hero_secondary'])}</a>
      </div>
      <dl class="hero__facts">{facts}</dl>
    </div>
  </div>
  {art}
</section>"""


def stores_html(lang: str, ui: dict, books: dict, meta: dict, prefix: str) -> str:
    stores = books["stores"]
    if lang == "vi":
        body = f"""<div class="stores__notice">
        {icon('info', 'stores__notice-icon')}
        <p>{esc(ui['stores_note_vi'])}</p>
        <a class="stores__link" href="../" hreflang="en" lang="en">{esc(ui['vi_english_books'])}{icon('arrow-right')}</a>
      </div>"""
    else:
        apple_note = ui["stores_note"].format(series=lang_name(lang, books))
        apple = f"""<div class="stores__store">
        <a class="stores__badge stores__badge--apple" href="{stores['apple_author'][lang]}" target="_blank" rel="noopener noreferrer">
          <img src="{prefix}assets/brand/apple-books-badge.png" alt="{esc(ui['apple_badge_alt'])}" width="1400" height="398" decoding="async">
        </a>
        <p class="stores__note">{esc(apple_note)}</p>
      </div>"""
        kindle = ""
        if lang == "en":
            kindle = f"""
      <div class="stores__store">
        <a class="stores__badge stores__badge--kindle" href="{stores['kindle']}" target="_blank" rel="noopener noreferrer">
          <img src="{prefix}assets/brand/kindle.png" alt="{esc(ui['kindle_badge_alt'])}" width="900" height="518" decoding="async">
        </a>
        <p class="stores__note">{esc(ui['stores_note_kindle'])}</p>
      </div>"""
        body = f'<div class="stores__rows">{apple}{kindle}</div>'
    return f"""<section class="stores band" aria-labelledby="stores-title">
  <div class="container">
    <div class="stores__card">
      <h2 class="stores__title display" id="stores-title">{esc(ui['stores_title'])}</h2>
      {body}
    </div>
  </div>
</section>"""


def spotlight_html(lang: str, ui: dict, books: dict, meta: dict, prefix: str) -> str:
    book = books["books"][0]
    edition = book["editions"][lang]
    stores = books["stores"]
    prefix_path = prefix
    cover = picture(
        prefix_path,
        edition["cover"].removeprefix("assets/").removesuffix(".jpg"),
        ui["book_cover_alt"].format(title=edition["title"]),
        960,
        600,
        cls="cover-frame__img",
    )
    status = ""
    apple_btn = ""
    kindle_btn = ""
    watch_btn = ""
    if lang == "en":
        status = f'<p class="status">{icon("clock")}<span>{esc(ui["spotlight_apple_soon"])}</span></p>'
        kindle_btn = (
            f'<a class="btn btn--primary" href="{book["kindle"] or stores["kindle"]}" target="_blank" rel="noopener noreferrer">'
            f'{esc(ui["spotlight_kindle"])}{icon("external")}</a>'
        )
        watch_btn = (
            f'<a class="btn btn--ghost" href="{stores["youtube_shorts"][book["video_ids"][0]]}" target="_blank" rel="noopener noreferrer">'
            f'<span class="play-mark" aria-hidden="true">{icon("play")}</span>{esc(ui["spotlight_watch"])}</a>'
        )
        fineprint = f'<p class="spotlight__fineprint">{esc(ui["spotlight_kindle_note"])}</p>'
    elif lang == "vi":
        status = f'<p class="status">{icon("info")}<span>{esc(ui["spotlight_vi_note"])}</span></p>'
        apple_btn = (
            f'<a class="btn btn--primary" href="../" hreflang="en" lang="en">{esc(ui["vi_english_books"])}{icon("arrow-right")}</a>'
        )
        watch_btn = (
            f'<a class="btn btn--ghost" href="{stores["youtube_shorts"][book["video_ids"][0]]}" target="_blank" rel="noopener noreferrer">'
            f'<span class="play-mark" aria-hidden="true">{icon("play")}</span>{esc(ui["spotlight_watch_en"])}</a>'
        )
        fineprint = ""
    else:
        apple_btn = (
            f'<a class="btn btn--primary" href="{edition["apple"]}" target="_blank" rel="noopener noreferrer">'
            f'{esc(ui["spotlight_apple"])}{icon("external")}</a>'
        )
        watch_btn = (
            f'<a class="btn btn--ghost" href="{stores["youtube_shorts"][book["video_ids"][0]]}" target="_blank" rel="noopener noreferrer">'
            f'<span class="play-mark" aria-hidden="true">{icon("play")}</span>{esc(ui["spotlight_watch_en"])}</a>'
        )
        fineprint = ""
    return f"""<section class="spotlight band" id="books" aria-labelledby="spotlight-title">
  <div class="container spotlight__grid">
    <figure class="spotlight__art">
      {motif('spotlight__sprig')}
      <div class="cover-frame">
        {cover}
      </div>
      <figcaption class="spotlight__caption">{esc(ui['spotlight_meta'])}</figcaption>
    </figure>
    <div class="spotlight__copy">
      <h2 class="section-title display" id="spotlight-title">{esc(edition['title'])}</h2>
      <p class="spotlight__deck">{esc(edition['subtitle'])}</p>
      <p class="spotlight__summary">{esc(edition['summary'])}</p>
      <div class="spotlight__actions">
        {status}
        {apple_btn}
        {kindle_btn}
        {watch_btn}
      </div>
      {fineprint}
    </div>
  </div>
</section>"""


def peek_html(lang: str, ui: dict, books: dict, meta: dict, prefix: str) -> str:
    previews = books["previews"]
    items = []
    for index, (caption, alt) in enumerate(ui["peek_items"]):
        preview = previews[index]
        paragraphs = "".join(f"<p>{p}</p>" for p in preview["texts"][lang])
        items.append(
            f"""<figure class="peek__item peek__item--{index + 1}">
        <div class="peek__frame">
          <div class="peek__page">
          {picture(prefix, 'art/' + preview['key'], alt, 1100, 688)}
          <div class="peek__page-text peek__page-text--{preview['side']} peek__page-text--{preview['key']}" lang="{meta['html_lang']}">
            <div class="peek__page-inner">{paragraphs}</div>
          </div>
          </div>
        </div>
        <figcaption class="peek__caption">{esc(caption)}</figcaption>
      </figure>"""
        )
    return f"""<section class="peek band" id="peek" aria-labelledby="peek-title">
  <div class="container">
    <div class="section-head section-head--split">
      <h2 class="section-title display" id="peek-title">{esc(ui['peek_title'])}</h2>
      <p class="section-lede">{esc(ui['peek_lede'])}</p>
    </div>
    <div class="peek__gallery">
      {''.join(items)}
    </div>
  </div>
</section>"""


def books_html(lang: str, ui: dict, books: dict, meta: dict, prefix: str) -> str:
    stores = books["stores"]
    cards = []
    for book in books["books"][1:]:
        edition = book["editions"][lang]
        cover_base = edition["cover"].removeprefix("assets/").removesuffix(".jpg")
        cover = picture(
            prefix,
            cover_base,
            ui["book_cover_alt"].format(title=edition["title"]),
            960,
            600,
            cls="book-card__img",
        )
        actions = []
        if edition["apple_status"] == "available":
            actions.append(
                f'<a class="btn btn--small btn--primary" href="{edition["apple"]}" target="_blank" rel="noopener noreferrer"'
                f' aria-label="{esc(ui["aria_apple"].format(title=edition["title"]))}">{esc(ui["btn_apple"])}{icon("external")}</a>'
            )
        elif edition["apple_status"] == "coming_soon":
            actions.append(f'<span class="status status--small">{icon("clock")}<span>{esc(ui["card_apple_soon"])}</span></span>')
        if lang == "en":
            actions.append(
                f'<a class="btn btn--small btn--ghost" href="{stores["kindle"]}" target="_blank" rel="noopener noreferrer"'
                f' aria-label="{esc(ui["aria_kindle"].format(title=edition["title"]))}">{esc(ui["btn_kindle"])}{icon("external")}</a>'
            )
        elif lang == "vi":
            actions.append(f'<span class="status status--small">{icon("info")}<span>{esc(ui["card_not_on_sale"])}</span></span>')
        video_url = stores["youtube_shorts"][book["video_ids"][0]]
        watch = (
            f'<a class="watch-link" href="{video_url}" target="_blank" rel="noopener noreferrer"'
            f' aria-label="{esc(ui["aria_watch"].format(title=edition["title"]))}">'
            f'<span class="watch-link__icon" aria-hidden="true">{icon("play")}</span>{esc(ui["btn_watch"])}</a>'
        )
        cards.append(
            f"""<article class="book-card">
        <div class="book-card__cover">{cover}</div>
        <div class="book-card__body">
          <h3 class="book-card__title display">{esc(edition['title'])}</h3>
          <p class="book-card__deck">{esc(edition['subtitle'])}</p>
          <div class="book-card__actions">{''.join(actions)}</div>
          {watch}
        </div>
      </article>"""
        )
    return f"""<section class="books band" id="more-books" aria-labelledby="books-title">
  <div class="container">
    <div class="section-head section-head--stack">
      <h2 class="section-title display" id="books-title">{esc(ui['books_title'])}</h2>
      <p class="section-lede">{esc(ui['books_lede'])}</p>
    </div>
    <div class="books__grid">
      {''.join(cards)}
    </div>
  </div>
</section>"""


def read_html(lang: str, ui: dict, books: dict, meta: dict, prefix: str) -> str:
    stores = books["stores"]
    channel = stores["youtube_channel"]
    cards = []
    for book in books["books"]:
        edition = book["editions"][lang]
        cover_base = edition["cover"].removeprefix("assets/").removesuffix(".jpg")
        thumb = picture(
            prefix,
            cover_base,
            "",
            960,
            600,
            cls="video-card__img",
        )
        if len(book["video_ids"]) == 1:
            url = stores["youtube_shorts"][book["video_ids"][0]]
            cards.append(
                f"""<a class="video-card" href="{url}" target="_blank" rel="noopener noreferrer" aria-label="{esc(ui['read_aria'].format(title=edition['title']))}">
        <div class="video-card__thumb">{thumb}<span class="play-badge" aria-hidden="true">{icon('play')}</span></div>
        <div class="video-card__body">
          <h3 class="video-card__title display">{esc(edition['title'])}</h3>
          <span class="video-card__meta">{esc(ui['read_watch'])}{icon('external')}</span>
        </div>
      </a>"""
            )
        else:
            part_links = []
            for index, vid in enumerate(book["video_ids"]):
                part_label = ui["read_part1"] if index == 0 else ui["read_part2"]
                url = stores["youtube_shorts"][vid]
                aria = f"{ui['read_aria'].format(title=edition['title'])} ({part_label})"
                part_links.append(
                    f'<a class="video-card__part" href="{url}" target="_blank" rel="noopener noreferrer"'
                    f' aria-label="{esc(aria)}">{icon("play")}{esc(part_label)}</a>'
                )
            cards.append(
                f"""<article class="video-card video-card--parts">
        <div class="video-card__thumb">{thumb}<span class="play-badge" aria-hidden="true">{icon('play')}</span></div>
        <div class="video-card__body">
          <h3 class="video-card__title display">{esc(edition['title'])}</h3>
          <div class="video-card__parts">{''.join(part_links)}</div>
        </div>
      </article>"""
            )
    note = f'<p class="read__note">{esc(ui["read_note"])}</p>' if ui.get("read_note") else ""
    return f"""<section class="read band band--forest" id="read" aria-labelledby="read-title">
  <div class="container">
    <div class="read__head">
      <div class="read__intro">
        <h2 class="section-title display" id="read-title">{esc(ui['read_title'])}</h2>
        <p class="section-lede">{esc(ui['read_lede'])}</p>
        {note}
      </div>
      <aside class="channel-card" aria-labelledby="channel-title">
        {picture(prefix, 'brand/avatar-96', '', 96, 96, cls='channel-card__avatar')}
        <div class="channel-card__body">
          <h3 class="channel-card__title display" id="channel-title">{esc(ui['read_channel_card_title'])}</h3>
          <p class="channel-card__handle">{esc(stores['youtube_handle'])}</p>
          <p class="channel-card__text">{esc(ui['read_channel_card_text'])}</p>
          <a class="btn btn--small btn--primary" href="{channel}" target="_blank" rel="noopener noreferrer">{esc(ui['read_channel_card_btn'])}{icon('external')}</a>
        </div>
      </aside>
    </div>
    <div class="read__grid">
      {''.join(cards)}
    </div>
  </div>
</section>"""


def friends_html(lang: str, ui: dict, prefix: str) -> str:
    return f"""<section class="friends band" id="friends" aria-labelledby="friends-title">
  <div class="container friends__grid">
    <div class="friends__visual">
      {motif('friends__sprig')}
      <figure class="friends__frame">
        {picture(prefix, 'art/friends-900', ui['friends_alt'], 900, 900)}
      </figure>
    </div>
    <div class="friends__copy">
      <h2 class="section-title display" id="friends-title">{esc(ui['friends_title'])}</h2>
      <p class="section-lede">{esc(ui['friends_lede'])}</p>
      <ul class="friends__list">
        <li class="friend">
          {picture(prefix, 'art/tilly-friend-240', '', 240, 240, cls='friend__portrait')}
          <div>
            <h3 class="friend__name display">{esc(ui['friend_tilly_name'])}</h3>
            <p class="friend__text">{esc(ui['friend_tilly'])}</p>
          </div>
        </li>
        <li class="friend">
          {picture(prefix, 'art/pippa-friend-240', '', 240, 240, cls='friend__portrait')}
          <div>
            <h3 class="friend__name display">{esc(ui['friend_pippa_name'])}</h3>
            <p class="friend__text">{esc(ui['friend_pippa'])}</p>
          </div>
        </li>
      </ul>
    </div>
  </div>
</section>"""


def grownups_html(lang: str, ui: dict) -> str:
    value_icons = ["heart", "book", "brush"]
    values = "".join(
        f"""<li class="value">
          <span class="value__icon">{icon(value_icons[index])}</span>
          <div>
            <h3 class="value__title display">{esc(title)}</h3>
            <p class="value__text">{esc(body)}</p>
          </div>
        </li>"""
        for index, (title, body) in enumerate(ui["values"])
    )
    faq_items = []
    for index, (question, answer) in enumerate(ui["faq"]):
        opened = " open" if index == 0 else ""
        faq_items.append(
            f"""<details class="faq__item"{opened}>
          <summary><span class="faq__question">{esc(question)}</span><span class="faq__icon" aria-hidden="true"></span></summary>
          <div class="faq__answer"><p>{esc(answer)}</p></div>
        </details>"""
        )
    return f"""<section class="grownups band" id="grownups" aria-labelledby="values-title">
  <div class="container">
    <div class="values">
      <h2 class="section-title display" id="values-title">{esc(ui['values_title'])}</h2>
      <ul class="values__list">
        {values}
      </ul>
    </div>
    <div class="faq">
      <div class="faq__intro">
        <h2 class="section-title display" id="faq-title">{esc(ui['faq_title'])}</h2>
        <p class="section-lede">{esc(ui['faq_lede'])}</p>
      </div>
      <div class="faq__list">
        {''.join(faq_items)}
      </div>
    </div>
  </div>
</section>"""


def langs_html(lang: str, ui: dict, books: dict, meta: dict, prefix: str) -> str:
    items = []
    for code in LANGS:
        lm = books["languages"][code]
        series = lang_name(code, books)
        cover = picture(prefix, f"covers/dentist-{code}", "", 960, 600, cls="lang-card__img")
        if code == "en":
            avail = ui["avail_apple_kindle"]
        elif code == "vi":
            avail = ui["avail_soon"]
        else:
            avail = ui["avail_apple"]
        if code == lang:
            items.append(
                f"""<li class="langs__item">
          <div class="lang-card is-current">
            <span class="lang-card__thumb">{cover}</span>
            <span class="lang-card__body">
              <span class="lang-card__series display" lang="{lm['html_lang']}">{esc(series)}</span>
              <span class="lang-card__native" lang="{lm['html_lang']}">{esc(lm['native'])}</span>
              <span class="lang-card__avail">{esc(avail)}</span>
              <span class="lang-card__current">{icon('check')}{esc(ui['current_label'])}</span>
            </span>
          </div>
        </li>"""
            )
        else:
            href = rel_page(lang, code, lm)
            items.append(
                f"""<li class="langs__item">
          <a class="lang-card" href="{href}" hreflang="{lm['hreflang']}" lang="{lm['html_lang']}">
            <span class="lang-card__thumb">{cover}</span>
            <span class="lang-card__body">
              <span class="lang-card__series display">{esc(series)}</span>
              <span class="lang-card__native">{esc(lm['native'])}</span>
              <span class="lang-card__avail">{esc(avail)}</span>
            </span>
          </a>
        </li>"""
            )
    return f"""<section class="langs band" id="languages" aria-labelledby="langs-title">
  <div class="container">
    <div class="section-head section-head--split">
      <h2 class="section-title display" id="langs-title">{esc(ui['langs_title'])}</h2>
      <p class="section-lede">{esc(ui['langs_lede'])}</p>
    </div>
    <ul class="langs__grid">
      {''.join(items)}
    </ul>
  </div>
</section>"""


def closing_html(lang: str, ui: dict, books: dict, prefix: str) -> str:
    channel = books["stores"]["youtube_channel"]
    return f"""<section class="closing band" aria-labelledby="close-title">
  {motif('closing__sprig closing__sprig--left')}
  {motif('closing__sprig closing__sprig--right')}
  <div class="container closing__inner">
    {picture(prefix, 'brand/avatar-240', '', 240, 240, cls='closing__avatar')}
    <h2 class="section-title display" id="close-title">{esc(ui['close_title'])}</h2>
    <p class="closing__lede">{esc(ui['close_lede'])}</p>
    <div class="closing__actions">
      <a class="btn btn--primary" href="#books">{esc(ui['hero_primary'])}{icon('arrow-down')}</a>
      <a class="btn btn--ghost" href="{channel}" target="_blank" rel="noopener noreferrer"><span class="play-mark" aria-hidden="true">{icon('play')}</span>{esc(ui['close_youtube'])}{icon('external')}</a>
    </div>
  </div>
</section>"""


def footer_html(lang: str, ui: dict, books: dict, meta: dict, prefix: str) -> str:
    stores = books["stores"]
    nav = ui["nav"]
    lang_links = []
    for code in LANGS:
        lm = books["languages"][code]
        href = rel_page(lang, code, lm)
        current = ' aria-current="page"' if code == lang else ""
        lang_links.append(f'<li><a href="{href}" hreflang="{lm["hreflang"]}" lang="{lm["html_lang"]}"{current}>{esc(lm["native"])}</a></li>')
    find_links = []
    if lang == "vi":
        find_links.append('<li><a href="../" hreflang="en" lang="en">' + esc(ui["vi_english_books"]) + "</a></li>")
    else:
        find_links.append(
            f'<li><a href="{stores["apple_author"][lang]}" target="_blank" rel="noopener noreferrer">{esc(ui["btn_apple"])}{icon("external")}</a></li>'
        )
        if lang == "en":
            find_links.append(
                f'<li><a href="{stores["kindle"]}" target="_blank" rel="noopener noreferrer">{esc(ui["btn_kindle"])}{icon("external")}</a></li>'
            )
    find_links.append(
        f'<li><a href="{stores["youtube_channel"]}" target="_blank" rel="noopener noreferrer">{esc(ui["close_youtube"])}{icon("external")}</a></li>'
    )
    return f"""</main>
<footer class="site-footer band">
  <div class="container footer__grid">
    <div class="footer__brand">
      <a class="brand" href="{rel_home(lang)}">
        {picture(prefix, 'brand/avatar-96', '', 96, 96, cls='brand__avatar', lazy=False)}
        <span class="brand__name" lang="{meta['html_lang']}">{esc(lang_name(lang, books))}</span>
      </a>
      <p class="footer__blurb">{esc(ui['footer_blurb'])}</p>
      <p class="footer__credit">{esc(ui['footer_credit'])}</p>
    </div>
    <nav class="footer__col" aria-label="{esc(ui['footer_explore'])}">
      <p class="footer__heading">{esc(ui['footer_explore'])}</p>
      <ul>
        <li><a href="#books">{esc(nav['books'])}</a></li>
        <li><a href="#read">{esc(nav['read'])}</a></li>
        <li><a href="#friends">{esc(nav['friends'])}</a></li>
        <li><a href="#grownups">{esc(nav['grownups'])}</a></li>
      </ul>
    </nav>
    <nav class="footer__col" aria-label="{esc(ui['footer_languages'])}">
      <p class="footer__heading">{esc(ui['footer_languages'])}</p>
      <ul>{''.join(lang_links)}</ul>
    </nav>
    <nav class="footer__col" aria-label="{esc(ui['footer_find'])}">
      <p class="footer__heading">{esc(ui['footer_find'])}</p>
      <ul>{''.join(find_links)}</ul>
    </nav>
  </div>
  <div class="container footer__bottom">
    <p>{esc(ui['footer_copyright'])}</p>
    <a class="footer__top" href="#top">{esc(ui['footer_top'])}{icon('arrow-up')}</a>
  </div>
</footer>
</body>
</html>
"""


REQUIRED_KEYS = [
    "skip", "meta_title", "meta_description", "lang_menu", "language_switch_aria", "nav_label", "nav",
    "brand_tagline", "hero_lede", "hero_primary", "hero_secondary", "hero_facts", "stores_title",
    "spotlight_meta", "books_title", "books_lede", "book_cover_alt", "btn_apple",
    "btn_watch", "aria_apple", "aria_watch", "peek_title", "peek_lede", "peek_items", "read_title",
    "read_lede", "read_channel", "read_watch", "read_part1", "read_part2", "read_aria",
    "read_channel_card_title", "read_channel_card_text", "read_channel_card_btn", "friends_title", "friends_lede",
    "friend_tilly", "friend_pippa", "friend_tilly_name", "friend_pippa_name", "friends_alt",
    "values_title", "values", "faq_title", "faq_lede", "faq", "langs_title", "langs_lede",
    "avail_apple_kindle", "avail_apple", "avail_soon", "current_label", "close_title", "close_lede",
    "close_youtube", "footer_blurb", "footer_explore", "footer_languages", "footer_find",
    "footer_credit", "footer_copyright", "footer_top", "hero_alt",
]
LANG_REQUIRED = {
    "en": ["stores_note", "stores_note_kindle", "apple_badge_alt", "kindle_badge_alt", "spotlight_apple_soon",
           "spotlight_kindle", "spotlight_kindle_note", "spotlight_watch", "btn_kindle", "aria_kindle"],
    "fr": ["stores_note", "apple_badge_alt", "spotlight_apple", "spotlight_watch_en", "read_note"],
    "es": ["stores_note", "apple_badge_alt", "spotlight_apple", "spotlight_watch_en", "read_note"],
    "da": ["stores_note", "apple_badge_alt", "spotlight_apple", "spotlight_watch_en", "read_note"],
    "zh": ["stores_note", "apple_badge_alt", "spotlight_apple", "spotlight_watch_en", "read_note"],
    "ja": ["stores_note", "apple_badge_alt", "spotlight_apple", "spotlight_watch_en", "read_note"],
    "vi": ["stores_note_vi", "vi_english_books", "spotlight_vi_note", "spotlight_watch_en", "card_not_on_sale", "read_note"],
}


def validate(ui: dict) -> None:
    problems = []
    for lang in LANGS:
        if lang not in ui:
            problems.append(f"ui.json missing language {lang}")
            continue
        for key in REQUIRED_KEYS + LANG_REQUIRED[lang]:
            if key not in ui[lang]:
                problems.append(f"ui.json {lang} missing key {key}")
        nav = ui[lang].get("nav", {})
        for key in ("books", "read", "friends", "grownups"):
            if key not in nav:
                problems.append(f"ui.json {lang}.nav missing {key}")
        if len(ui[lang].get("hero_facts", [])) != 3:
            problems.append(f"ui.json {lang}.hero_facts must have 3 entries")
        if len(ui[lang].get("peek_items", [])) != 3:
            problems.append(f"ui.json {lang}.peek_items must have 3 entries")
        if len(ui[lang].get("values", [])) != 3:
            problems.append(f"ui.json {lang}.values must have 3 entries")
        if len(ui[lang].get("faq", [])) != 4:
            problems.append(f"ui.json {lang}.faq must have 4 entries")
    if problems:
        sys.exit("UI data problem:\n  " + "\n  ".join(problems))


def build_page(lang: str, ui: dict, books: dict) -> str:
    meta = books["languages"][lang]
    prefix = "" if lang == "en" else "../"
    parts = [
        head_html(lang, ui, books, meta, prefix),
        header_html(lang, ui, books, meta, prefix),
        hero_html(lang, ui, books, meta, prefix),
        stores_html(lang, ui, books, meta, prefix),
        spotlight_html(lang, ui, books, meta, prefix),
        peek_html(lang, ui, books, meta, prefix),
        books_html(lang, ui, books, meta, prefix),
        read_html(lang, ui, books, meta, prefix),
        friends_html(lang, ui, prefix),
        grownups_html(lang, ui),
        langs_html(lang, ui, books, meta, prefix),
        closing_html(lang, ui, books, prefix),
        footer_html(lang, ui, books, meta, prefix),
    ]
    return "\n".join(parts)


def main() -> None:
    books = json.loads((TOOLS_DIR / "books.json").read_text(encoding="utf-8"))
    ui = json.loads((TOOLS_DIR / "ui.json").read_text(encoding="utf-8"))
    validate(ui)
    previews = books.get("previews", [])
    if len(previews) != 3:
        sys.exit(f"books.json must contain 3 preview pages, found {len(previews)}")
    for preview in previews:
        for lang in LANGS:
            if len(preview.get("texts", {}).get(lang, [])) != 3:
                sys.exit(f"books.json preview {preview.get('key')} needs 3 {lang} paragraphs")
    written = []
    for lang in LANGS:
        meta = books["languages"][lang]
        out_dir = TILLY_DIR / meta["path"].rstrip("/") if meta["path"] else TILLY_DIR
        out_dir.mkdir(parents=True, exist_ok=True)
        out_path = out_dir / "index.html"
        html = "\n".join(line.rstrip() for line in build_page(lang, ui[lang], books).splitlines()) + "\n"
        out_path.write_text(html, encoding="utf-8")
        written.append(out_path.relative_to(TILLY_DIR.parent).as_posix())
    sitemap_path = TILLY_DIR / "sitemap.xml"
    sitemap_path.write_text(sitemap_xml(books), encoding="utf-8")
    print(f"built {len(written)} pages and tilly/sitemap.xml:")
    for path in written:
        print("  " + path)


if __name__ == "__main__":
    main()
