# Tilly the Tiger — picture-book sub-site

A self-contained, children-friendly landing site for the *Tilly the Tiger* picture-book series by
Ben Ryder, published at `https://rydergamestudio.com/tilly/`. It is static, dependency-free
HTML/CSS with **no JavaScript**, no third-party requests and self-hosted fonts. Every language
edition is one page with the same storybook structure: hero, store availability, book 01 spotlight,
a peek inside, the other nine books, read-aloud videos, friends, grown-ups' values and FAQ, a
language band and a closing call to action.

The sub-site is deliberately isolated from the main Ryder Game Studio site: neither side links to
the other, it has its own stylesheet, assets, fonts, QA script and sitemap (`tilly/sitemap.xml`),
and it is not listed in the main `tools/sites.json`, `sitemap.xml` or `robots.txt`.

## Pages and languages

| Edition | URL | File | Series name | Stores |
|---|---|---|---|---|
| English | `/tilly/` | `index.html` | Tilly the Tiger | Apple Books + Kindle (book 01 Apple Books coming early February 2027) |
| French | `/tilly/fr/` | `fr/index.html` | Tigri la tigresse | Apple Books only |
| Spanish | `/tilly/es/` | `es/index.html` | Tilly la tigresa | Apple Books only |
| Danish | `/tilly/da/` | `da/index.html` | Tilly tigeren | Apple Books only |
| Simplified Chinese | `/tilly/zh/` | `zh/index.html` | 花花小老虎 | Apple Books only |
| Japanese | `/tilly/ja/` | `ja/index.html` | トラちゃん | Apple Books only |
| Vietnamese | `/tilly/vi/` | `vi/index.html` | Cô hổ Tí | Not on sale yet; points readers to the English books |

Store availability rules enforced by `tools/check_links.py`:

- **English** is the only edition with Kindle links. All ten English books share the single Kindle
  series page `https://www.amazon.com/dp/B0HQG173TJ`.
- **English book 01** (*Tilly and Pippa Go to the Dentist*) is **Kindle only for now**; its Apple
  Books edition is shown as "coming early February 2027" with no Apple link. The other nine English
  books link to both Apple Books and Kindle.
- **French, Spanish, Danish, Chinese and Japanese** editions are Apple Books only, with one
  localized Apple author page and one Apple product link per book.
- **Vietnamese** is not for sale anywhere yet. Its page shows an honest notice, has no Apple or
  Amazon links, and links to the English books at `../` instead. The English read-aloud
  videos are linked from every edition with an "in English" note where the UI copy calls for it.
- **Read-aloud videos** are English-only YouTube Shorts on
  `https://www.youtube.com/channel/UCrpXON7AGRAgQdbL1FaUGhg`. All ten books have a short; book 10
  (*in the forest*) is split into two parts.
- The Apple Books and Kindle badge files under `assets/brand/` are copied byte-for-byte from
  `../children-books/assets/brands/`; `tools/check_links.py` pins their SHA-256 hashes so they stay
  unaltered. The Apple badge is always first in the store strip.

## Files

| Path | Purpose |
|---|---|
| `index.html`, `<lang>/index.html` | Committed generated HTML for the seven editions |
| `sitemap.xml` | Generated sitemap of the seven clean canonical URLs with hreflang alternates (submit at `https://rydergamestudio.com/tilly/sitemap.xml` in Search Console) |
| `assets/css/site.css` | The one sub-site stylesheet, with all colours/fonts/spacing as `:root` tokens and the Hallmark stamp on line 1 |
| `assets/covers/` | Localized 16:10 covers (`<slug>-<lang>.jpg` + `.webp`, 960×600), ten books × seven languages |
| `assets/hero/` | Berry-picking hero art: wide banners (`berries-1500`, `berries-800`) for the side-by-side layout and a 5:4 illustration-only crop (`berries-art`, `berries-art-720`) for the stacked layout, all jpg + webp |
| `assets/art/` | Peek-inside page plates (localized story text is overlaid in HTML), friends illustration and Tilly/Pippa portraits |
| `assets/brand/` | Avatar, favicons, Apple/Kindle badges, paper-grain tile and localized OG cards `og-<lang>.jpg` |
| `assets/fonts/` | Self-hosted Fraunces and Nunito variable WOFF2 files with their OFL licences (see `assets/fonts/README.md`) |
| `tools/books.json` | Generated source of truth for books, editions, store links, video IDs, languages and the three localized peek-inside page texts (do not hand-edit) |
| `tools/ui.json` | Hand-edited UI copy and translations for all seven editions |
| `tools/build_site.py` | Standard-library generator that turns `books.json` + `ui.json` into the seven HTML pages and `sitemap.xml` |
| `tools/update_from_source.py` | Rebuilds `books.json` and web assets from `../children-books` |
| `tools/check_links.py` | Standard-library QA for links, anchors, alt text, store matrix, isolation and badge hashes |

All book material and the `../children-books` working tree are not deployed; only the copied and
optimized files under `tilly/assets/` are committed. No build step is needed to serve the site.

## Editing and regenerating

Run commands from the repository root.

```sh
# 1. Change copy or translations in tilly/tools/ui.json, or metadata/links via the source tree.
# 2. Rebuild the committed HTML pages:
python3 tilly/tools/build_site.py

# Optional: refresh assets and books.json from the children-books working tree
# (needs Pillow; font subsetting also needs fontTools + brotli):
python3 tilly/tools/update_from_source.py

# Metadata only, without touching images:
python3 tilly/tools/update_from_source.py --json-only

# QA the sub-site:
python3 tilly/tools/check_links.py
```

- Book titles, subtitles, summaries, covers, Apple book URLs, the SEO/OG metadata, YouTube video
  IDs and the peek-inside page texts come from `tools/books.json`. They are derived from
  `../children-books` metadata, the Apple ledger and the built EPUB page files
  (`<book>/output/build-<lang>/OEBPS/pages/page-XX.xhtml`, including ruby for Chinese and Japanese),
  so prefer updating the source and re-running `update_from_source.py` over editing `books.json` by
  hand. Preview dialogue is set with typographic apostrophes and guillemets where the print page
  uses dashes.
- Interface strings, section headings, FAQ answers, image alt text and facts live in
  `tools/ui.json`. `build_site.py` validates that every language has all required keys before it
  writes anything. After changing copy, rerun `build_site.py` so the committed HTML stays in sync.
- The generated HTML can be read like hand-edited static HTML, but running `build_site.py` again
  overwrites it — make durable edits in `books.json`/`ui.json` (or the generator) instead.
- When the English 01 book lands on Apple Books, add its URL to the children-books Apple ledger,
  rerun `update_from_source.py --json-only`, and update the English spotlight branch in
  `tools/build_site.py` (it currently renders the coming-soon status and Kindle-first action by
  design). Then add the expected Apple URL to the checks and rebuild.
- To refresh a cover/art file, replace the pair under `tilly/assets/` (or re-run
  `update_from_source.py`), then rebuild and run the QA script.

## Design and accessibility notes

- **Look:** storybook editorial watercolor on cream paper (`#fbf5e8`), deep forest green, berry red,
  teal and ochre accents, Fraunces display type and Nunito body type. All colors, fonts, spacing,
  shadows and textures are tokens in `:root`; no literals are used in selectors.
- **No JavaScript:** the language switcher and the grown-ups FAQ use native `<details>`/`<summary>`.
  All internal links are relative clean directory URLs (`./`, `../`, `fr/`, …) so the pages work
  from `python3 -m http.server` and from the `/tilly/` sub-path; canonical, OG and hreflang URLs
  use the same clean `https://rydergamestudio.com/tilly/...` addresses, and `sitemap.xml` lists
  them with the full hreflang matrix. Never link `.../index.html` directly: both forms are served
  on GitHub Pages, and the `index.html` form is reported by Search Console as "Alternative page
  with proper canonical tag".
- **Accessibility:** semantic landmarks and headings, skip link, localized `lang`/`hreflang`
  attributes, descriptive alt text on cover/preview art (decorative avatars and thumbnails use
  `alt=""` inside text-labelled links), visible focus rings (teal on light, gold on dark), 44–52 px
  minimum controls, `prefers-reduced-motion` support, no horizontal overflow down to 320 px, and
  explicit transitions only.
- **Images:** WebP with JPEG fallback via `<picture>`, explicit width/height, lazy loading below the
  fold, and a non-lazy `fetchpriority="high"` hero image. The hero keeps its copy beside the art
  down to 841 px and switches to the illustration-only 5:4 crop when stacked. Peek-inside story
  words sit over the page art as real, selectable HTML text sized with container query units.
- **Hallmark stamp:** `assets/css/site.css` line 1 carries the Hallmark stamp and a justified waiver
  for gate 65 (the cream paper + berry accent + Fraunces look is pinned by the watercolor book
  covers and the brief).

## QA

```sh
python3 tilly/tools/check_links.py
```

This checks all seven pages for local link/anchor/asset resolution inside `tilly/` (clean
directory URLs, never direct `index.html` links), `tilly/sitemap.xml`, unique ids, alt
text and image dimensions, canonical/OG/Twitter/hreflang metadata, no scripts or inline handlers, the
full store/YouTube link matrix from `books.json`, Vietnamese no-sale behavior, English 01 coming-soon
behavior, localized titles and covers, the language switcher matrix, CSS `url()` targets, the Hallmark
stamp, byte-identical badges, and that no published main-site HTML/XML/TXT/CSS mentions `tilly` (and
vice versa).

The main site QA still runs independently:

```sh
python3 tools/check_links.py
python3 tools/sync_sites.py --check
```

`tools/check_links.py` skips `tilly/`, and `tools/sync_sites.py` skips `tilly/` when refreshing
counters and the main sitemap/robots.

Optional visual lint from the Hallmark design skill (not required to serve the site): run
`sloplint.mjs tilly --genre playful` from the skill's `scripts/` folder.

Current result: 0 FAIL, 5 WARN (visible-word count on the ten-book catalogue pages), 1 WAIVED
(gate 65, justified in the stylesheet stamp).

## Local preview

```sh
python3 -m http.server 8000
# English: http://localhost:8000/tilly/
# French:  http://localhost:8000/tilly/fr/
# Others:  /tilly/es/, /tilly/da/, /tilly/zh/, /tilly/ja/, /tilly/vi/
```
