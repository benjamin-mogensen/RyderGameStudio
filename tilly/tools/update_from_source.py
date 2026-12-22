#!/usr/bin/env python3
"""Rebuild tilly/tools/books.json and the Tilly web assets from ../children-books.

Usage (from the repo root):
    python3 tilly/tools/update_from_source.py [--source /path/to/children-books]

Needs Pillow for the image resizing step. The generated files are committed, so
this script is only run when the books, covers, store links or YouTube videos
change. build_site.py then turns books.json + ui.json into the static HTML.
"""
from __future__ import annotations

import argparse
import html as htmllib
import json
import random
import re
import shutil
import sys
import xml.etree.ElementTree as ET
from pathlib import Path

try:
    from PIL import Image, ImageDraw, ImageFont, ImageOps
except ImportError:  # pragma: no cover
    sys.exit("Pillow is required: python3 -m pip install pillow")

try:
    from fontTools import subset as font_subset
    from fontTools.ttLib import TTFont
except ImportError:  # font conversion is optional when the woff2 files are already committed
    font_subset = None
    TTFont = None

TOOLS_DIR = Path(__file__).resolve().parent
TILLY_DIR = TOOLS_DIR.parent
REPO_ROOT = TILLY_DIR.parent
DEFAULT_SOURCE = REPO_ROOT.parent / "children-books"

LANGS = ["en", "fr", "es", "da", "zh", "ja", "vi"]
LANG_META = {
    "en": {"name": "English", "native": "English", "html_lang": "en", "hreflang": "en", "og_locale": "en_US", "path": ""},
    "fr": {"name": "French", "native": "Français", "html_lang": "fr", "hreflang": "fr", "og_locale": "fr_FR", "path": "fr/"},
    "es": {"name": "Spanish", "native": "Español", "html_lang": "es", "hreflang": "es", "og_locale": "es_ES", "path": "es/"},
    "da": {"name": "Danish", "native": "Dansk", "html_lang": "da", "hreflang": "da", "og_locale": "da_DK", "path": "da/"},
    "zh": {"name": "Simplified Chinese", "native": "简体中文", "html_lang": "zh-Hans", "hreflang": "zh-Hans", "og_locale": "zh_CN", "path": "zh/"},
    "ja": {"name": "Japanese", "native": "日本語", "html_lang": "ja", "hreflang": "ja", "og_locale": "ja_JP", "path": "ja/"},
    "vi": {"name": "Vietnamese", "native": "Tiếng Việt", "html_lang": "vi", "hreflang": "vi", "og_locale": "vi_VN", "path": "vi/"},
}

BOOKS = [
    ("01-dentist", "dentist", "jHit2g4sIkw"),
    ("02-school", "school", "-_KGn2Be4UE"),
    ("03-bicycle", "bicycle", "Ge8WFmfRHck"),
    ("04-shopping", "shopping", "N8yNIKrw-lg"),
    ("05-traffic", "traffic", "qctr3Hgo2vw"),
    ("06-sleepover", "sleepover", "6pH2SIm8rYs"),
    ("07-playground", "playground", "da9xAV2fJQI"),
    ("08-cooking", "cooking", "hu8oCDkganE"),
    ("09-beach", "beach", "fkYRw22PCSw"),
    ("10-forrest", "forest", "EAabkUADoj0"),
]

# 10-forrest is published as two YouTube Shorts.
VIDEO_PARTS = {
    "forest": ["EAabkUADoj0", "f3Vqk4Rt9o8"],
}

CHANNEL_URL = "https://www.youtube.com/channel/UCrpXON7AGRAgQdbL1FaUGhg"
KINDLE_URL = "https://www.amazon.com/dp/B0HQG173TJ"
APPLE_AUTHOR = {
    "en": "https://books.apple.com/us/author/ben-ryder/id6836532060?see-all=books",
    "fr": "https://books.apple.com/fr/author/ben-ryder/id6836532060?see-all=books",
    "es": "https://books.apple.com/es/author/ben-ryder/id6836532060?see-all=books",
    "da": "https://books.apple.com/dk/author/ben-ryder/id6836532060?see-all=books",
    "zh": "https://books.apple.com/us/author/%E6%9C%AC-%E8%B5%96%E5%BE%B7/id6835256286?see-all=books",
    "ja": "https://books.apple.com/jp/author/%E3%83%99%E3%83%B3-%E3%83%A9%E3%82%A4%E3%83%80%E3%83%BC/id6833429999?see-all=books",
    "vi": None,
}

PREVIEWS = [
    ("inside-dentist", "01-dentist/output/pages/page-04.jpg"),
    ("inside-traffic", "05-traffic/output/pages/page-06.jpg"),
    ("inside-playground", "07-playground/output/pages/page-03.jpg"),
]

# Each peek-inside image is the art of a real book page; the story words for
# that page are overlaid on the web page in the book's text panel.
PREVIEW_PAGES = [
    ("inside-dentist", "01-dentist", 4),
    ("inside-traffic", "05-traffic", 6),
    ("inside-playground", "07-playground", 3),
]

# Latin + Vietnamese glyphs used by the site copy. CJK falls back to the
# reader's system fonts, so the web fonts stay small.
FONT_UNICODES = (
    "U+0020-007E,U+00A0-00FF,U+0100-017F,U+01A0-01B0,U+1E00-1EFF,"
    "U+2010-2027,U+2030-205E,U+20AC,U+2190-2193,U+2212,U+FB00-FB06"
)

OG_TAGLINES = {
    "en": "Picture books, read aloud",
    "fr": "Des albums à lire à voix haute",
    "es": "Cuentos para leer en voz alta",
    "da": "Billedbøger, læst højt",
    "zh": "绘本，也适合大声朗读",
    "ja": "絵本と、読み聞かせ",
    "vi": "Sách tranh, đọc to mỗi ngày",
}


def md_section(text: str, name: str) -> str:
    pattern = r"^##\s*" + re.escape(name) + r"\s*$\n(.*?)(?=^##\s|\Z)"
    m = re.search(pattern, text, re.M | re.S)
    return m.group(1).strip() if m else ""


def first_line(text: str) -> str:
    return text.split("\n", 1)[0].strip()


def parse_apple_links(source: Path) -> dict[tuple[str, str], str]:
    text = (source / "marketing" / "reddit-posts.md").read_text(encoding="utf-8")
    appendix = text.split("## Appendix", 1)[1]
    headings = {
        "English": "en",
        "French": "fr",
        "Spanish": "es",
        "Danish": "da",
        "Simplified Chinese": "zh",
        "Japanese": "ja",
        "Vietnamese": "vi",
    }
    links: dict[tuple[str, str], str] = {}
    lang = None
    for line in appendix.splitlines():
        h = re.match(r"^###\s+(.+)", line)
        if h:
            title = h.group(1).strip()
            lang = next((code for name, code in headings.items() if title.startswith(name)), None)
            continue
        if lang and line.startswith("|"):
            parts = [p.strip() for p in line.strip("|").split("|")]
            if len(parts) >= 3 and re.match(r"^\d\d-", parts[0]):
                url = parts[-1]
                if url.startswith("http"):
                    links[(parts[0], lang)] = url
    return links


def check_against_ledger(source: Path, links: dict[tuple[str, str], str]) -> list[str]:
    ledger_path = source / "distribution" / "apple" / "ledger.json"
    if not ledger_path.is_file():
        return []
    ledger = json.loads(ledger_path.read_text(encoding="utf-8")).get("editions", {})
    problems = []
    for key, entry in ledger.items():
        if "/" not in key:
            continue
        book, lang = key.split("/", 1)
        apple_id = entry.get("apple_id")
        url = links.get((book, lang))
        if apple_id:
            if not url or str(apple_id) not in url:
                problems.append(f"{key}: ledger apple_id {apple_id} does not match {url}")
        elif url:
            problems.append(f"{key}: ledger has no apple_id but marketing link is {url}")
    return problems


def xhtml_inline(el: ET.Element) -> str:
    """Serialize a paragraph's text with only ruby/rt markup kept."""
    parts = []
    if el.text:
        parts.append(htmllib.escape(el.text, quote=False))
    for child in el:
        tag = child.tag.split("}")[-1]
        if tag in ("ruby", "rt"):
            parts.append(f"<{tag}>{xhtml_inline(child)}</{tag}>")
        else:
            parts.append(xhtml_inline(child))
        if child.tail:
            parts.append(htmllib.escape(child.tail, quote=False))
    return "".join(parts)


def preview_paragraph(lang: str, paragraph: str) -> str:
    """Set story text for the web: typographic apostrophes, no dash copy."""
    paragraph = paragraph.replace("'", "\u2019")
    if lang == "es":
        paragraph = re.sub(r"^—(.+?)\s—(.*)$", r"«\1», \2", paragraph)
    return paragraph


def read_preview_pages(source: Path) -> list[dict]:
    """Read each preview page's localized story text from the built EPUB pages."""
    previews = []
    for key, folder, page in PREVIEW_PAGES:
        texts = {}
        sides = set()
        for lang in LANGS:
            path = source / folder / "output" / f"build-{lang}" / "OEBPS" / "pages" / f"page-{page:02d}.xhtml"
            if not path.is_file():
                raise SystemExit(f"Missing preview page: {path}")
            root = ET.fromstring(path.read_text(encoding="utf-8"))
            body = next(el for el in root.iter() if el.tag.split("}")[-1] == "body")
            classes = body.attrib.get("class", "").split()
            side = "left" if "text-left" in classes else "right"
            sides.add(side)
            paragraphs = [
                preview_paragraph(lang, xhtml_inline(p).strip())
                for p in root.iter()
                if p.tag.split("}")[-1] == "p"
            ]
            if len(paragraphs) != 3 or not all(paragraphs):
                raise SystemExit(f"Expected 3 story paragraphs in {path}, found {len(paragraphs)}")
            texts[lang] = paragraphs
        if len(sides) != 1:
            raise SystemExit(f"Preview {key} has mixed text panel sides: {sorted(sides)}")
        previews.append(
            {
                "key": key,
                "folder": folder,
                "page": page,
                "side": sides.pop(),
                "texts": texts,
            }
        )
    return previews


def build_books_json(source: Path) -> dict:
    apple_links = parse_apple_links(source)
    ledger_problems = check_against_ledger(source, apple_links)
    books = []
    for index, (folder, slug, video_id) in enumerate(BOOKS, start=1):
        book_dir = source / folder
        video_ids = VIDEO_PARTS.get(slug, [video_id])
        editions = {}
        for lang in LANGS:
            pub = (book_dir / f"publishing-{lang}.md").read_text(encoding="utf-8")
            back = (book_dir / "back-cover" / f"{lang}.md").read_text(encoding="utf-8")
            title_page = [ln.strip() for ln in (book_dir / "title-page" / f"{lang}.md").read_text(encoding="utf-8").splitlines() if ln.strip()]
            credit = title_page[1].lstrip("# ").strip() if len(title_page) > 1 else ""
            apple = apple_links.get((folder, lang))
            if lang == "vi":
                apple_status = "not_on_sale"
            elif slug == "dentist" and lang == "en":
                apple_status = "coming_soon"
            elif apple:
                apple_status = "available"
            else:
                raise SystemExit(f"Missing Apple link for {folder}/{lang}")
            editions[lang] = {
                "title": first_line(md_section(pub, "Title")),
                "subtitle": first_line(md_section(pub, "Subtitle")),
                "summary": md_section(back, "Summary"),
                "retailer_summary": md_section(pub, "Retailer Summary"),
                "series": first_line(md_section(pub, "Series")),
                "author": first_line(md_section(pub, "Author")),
                "credit": credit,
                "apple": apple,
                "apple_status": apple_status,
                "cover": f"assets/covers/{slug}-{lang}.jpg",
                "cover_webp": f"assets/covers/{slug}-{lang}.webp",
            }
        books.append(
            {
                "id": f"{index:02d}",
                "number": index,
                "folder": folder,
                "slug": slug,
                "video_ids": video_ids,
                "kindle": KINDLE_URL if index >= 1 else None,
                "editions": editions,
            }
        )
    meta = {
        "generated_from": "children-books",
        "languages": LANG_META,
        "stores": {
            "apple_author": APPLE_AUTHOR,
            "kindle": KINDLE_URL,
            "youtube_channel": CHANNEL_URL,
            "youtube_handle": "@tillythetigerbooks",
            "youtube_shorts": {vid: f"https://www.youtube.com/shorts/{vid}" for _f, _s, _v in BOOKS for vid in [VIDEO_PARTS.get(_s, [_v])[0]]}
            | {vid: f"https://www.youtube.com/shorts/{vid}" for vids in VIDEO_PARTS.values() for vid in vids},
        },
        "books": books,
        "previews": read_preview_pages(source),
    }
    if ledger_problems:
        print("Apple link warnings:")
        for p in ledger_problems:
            print("  -", p)
    return meta


def save_pair(image: Image.Image, jpg_path: Path, webp_path: Path, quality_jpg: int = 82, quality_webp: int = 80) -> None:
    jpg_path.parent.mkdir(parents=True, exist_ok=True)
    image.convert("RGB").save(jpg_path, "JPEG", quality=quality_jpg, optimize=True, progressive=True)
    image.convert("RGB").save(webp_path, "WEBP", quality=quality_webp, method=6)


def resized_cover(path: Path, size=(960, 600)) -> Image.Image:
    with Image.open(path) as im:
        return ImageOps.fit(im.convert("RGB"), size, method=Image.Resampling.LANCZOS, centering=(0.5, 0.5))


def prepare_images(source: Path, books_meta: dict) -> None:
    assets = TILLY_DIR / "assets"

    # Localized landscape covers.
    for book in books_meta["books"]:
        folder = source / book["folder"]
        for lang in LANGS:
            art_dir = folder / "output" / "cover_artwork"
            if lang == "ja":
                thumb = art_dir / "cover-ja-thumbnail.jpg"
                src = thumb if thumb.is_file() else art_dir / "cover-ja.jpg"
            else:
                src = art_dir / f"cover-{lang}.jpg"
            if not src.is_file():
                raise SystemExit(f"Missing cover: {src}")
            out_jpg = TILLY_DIR / book["editions"][lang]["cover"]
            out_webp = TILLY_DIR / book["editions"][lang]["cover_webp"]
            save_pair(resized_cover(src), out_jpg, out_webp, 82, 80)

    # Hero art. The wide banner keeps its quiet left field for the desktop copy;
    # the stacked layout uses a 5:4 crop of the illustration on the right.
    hero_src = source / "assets" / "channel" / "banner-base.jpg"
    with Image.open(hero_src) as im:
        hero = im.convert("RGB")
        for width, height, name in [(1500, 938, "berries-1500"), (800, 500, "berries-800")]:
            out = hero.resize((width, height), Image.Resampling.LANCZOS)
            save_pair(out, assets / "hero" / f"{name}.jpg", assets / "hero" / f"{name}.webp", 82, 80)
        w, h = hero.size
        art_crop = hero.crop((round(w * 0.39), round(h * 0.085), w, round(h * 0.866)))
        for width, suffix in [(1200, ""), (720, "-720")]:
            out = ImageOps.fit(art_crop, (width, round(width * 0.8)), method=Image.Resampling.LANCZOS)
            save_pair(out, assets / "hero" / f"berries-art{suffix}.jpg", assets / "hero" / f"berries-art{suffix}.webp", 82, 80)

    # Series / friends art, plus circular character portraits cropped from it.
    series_src = source / "series" / "tilly-series-cover.jpg"
    with Image.open(series_src) as im:
        series = im.convert("RGB")
        friends = ImageOps.fit(series, (900, 900), method=Image.Resampling.LANCZOS)
        save_pair(friends, assets / "art" / "friends-900.jpg", assets / "art" / "friends-900.webp", 82, 80)
        # Crop boxes are in 1024px source coordinates, centred on each face.
        for name, box in {
            "tilly-friend": (336, 500, 570, 734),
            "pippa-friend": (500, 496, 736, 732),
        }.items():
            portrait = series.crop(box).resize((240, 240), Image.Resampling.LANCZOS)
            save_pair(portrait, assets / "art" / f"{name}-240.jpg", assets / "art" / f"{name}-240.webp", 86, 84)

    # Interior previews use the same 2560x1600 page art as the EPUB pages.
    for name, rel in PREVIEWS:
        with Image.open(source / rel) as im:
            preview = ImageOps.fit(im.convert("RGB"), (1100, 688), method=Image.Resampling.LANCZOS)
            save_pair(preview, assets / "art" / f"{name}.jpg", assets / "art" / f"{name}.webp", 82, 80)

    # Avatar, favicons and app icons.
    avatar_src = source / "assets" / "channel" / "avatar-800.png"
    with Image.open(avatar_src) as im:
        av = im.convert("RGB")
        for size in (96, 240):
            small = ImageOps.fit(av, (size, size), method=Image.Resampling.LANCZOS)
            save_pair(small, assets / "brand" / f"avatar-{size}.jpg", assets / "brand" / f"avatar-{size}.webp", 86, 84)
        icon = ImageOps.fit(av, (180, 180), method=Image.Resampling.LANCZOS)
        icon.save(assets / "brand" / "apple-touch-icon.png", "PNG", optimize=True)
        fav = ImageOps.fit(av, (64, 64), method=Image.Resampling.LANCZOS)
        fav.save(assets / "brand" / "favicon-32.png", "PNG", optimize=True)
        fav.save(assets / "brand" / "favicon.ico", format="ICO", sizes=[(16, 16), (32, 32), (48, 48)])

    # Retailer badges — copied byte-for-byte, never redrawn or recoloured.
    for name in ("apple-books-badge.png", "kindle.png"):
        src = source / "assets" / "brands" / name
        dst = assets / "brand" / name
        dst.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(src, dst)

    # Paper grain tile (dark and light flecks that sit on cream and forest alike).
    (assets / "brand").mkdir(parents=True, exist_ok=True)
    make_paper_grain(assets / "brand" / "paper-grain.png")

    # Series font + licence, subset to Latin + Vietnamese and saved as woff2.
    prepare_fonts(source, assets / "fonts")

    # Open Graph cards, localized, using the hero art and the page font.
    make_og_cards(source, books_meta, assets)


def prepare_fonts(source: Path, fonts_dir: Path) -> None:
    fonts_dir.mkdir(parents=True, exist_ok=True)
    shutil.copyfile(source / "01-dentist" / "fonts" / "OFL.txt", fonts_dir / "OFL.txt")
    nunito_src = source / "01-dentist" / "fonts" / "Nunito-Variable.ttf"
    nunito_out = fonts_dir / "Nunito-Variable.woff2"
    if font_subset is None or TTFont is None:
        if not nunito_out.is_file():
            print("warning: fontTools not installed and Nunito-Variable.woff2 is missing; keeping the current font")
        else:
            print("note: fontTools not installed; kept the committed Nunito-Variable.woff2")
        return
    try:
        options = font_subset.Options()
        options.flavor = "woff2"
        options.layout_features = [
            "kern", "liga", "clig", "calt", "onum", "pnum", "tnum", "lnum",
            "case", "salt", "ss01", "ss02", "ss03", "frac", "ordn",
        ]
        options.name_IDs = [1, 2, 4, 6, 13, 14]
        options.drop_tables += ["DSIG"]
        font = TTFont(nunito_src)
        subsetter = font_subset.Subsetter(options=options)
        subsetter.populate(unicodes=font_subset.parse_unicodes(FONT_UNICODES))
        subsetter.subset(font)
        font.flavor = "woff2"
        font.save(nunito_out)
    except Exception as exc:  # brotli missing, or an unexpected font problem
        if not nunito_out.is_file():
            raise SystemExit(f"Could not build Nunito woff2 ({exc}); install brotli or restore the committed font")
        print(f"note: kept the committed Nunito-Variable.woff2 ({exc})")


def make_paper_grain(path: Path) -> None:
    """A small seamless tile of soft dark and light fibres for the paper surfaces."""
    rng = random.Random(20261222)
    size = 160
    tile = Image.new("RGBA", (size, size), (0, 0, 0, 0))
    pixels = tile.load()
    for _ in range(1400):
        x = rng.randrange(size)
        y = rng.randrange(size)
        light = rng.random() < 0.45
        alpha = rng.randrange(8, 20) if not light else rng.randrange(6, 15)
        rgb = (255, 249, 233) if light else (81, 63, 38)
        length = rng.choice([1, 1, 2, 2, 3])
        dx, dy = rng.choice([(1, 0), (0, 1), (1, 1)])
        for step in range(length):
            px = (x + dx * step) % size
            py = (y + dy * step) % size
            old = pixels[px, py]
            if old[3] == 0:
                pixels[px, py] = rgb + (alpha,)
    path.parent.mkdir(parents=True, exist_ok=True)
    tile.save(path, "PNG", optimize=True)


def load_font(path: str, size: int, weight: int | None = None) -> ImageFont.FreeTypeFont:
    font = ImageFont.truetype(path, size)
    if weight is not None:
        try:
            font.set_variation_by_axes([weight])
        except Exception:
            pass
    return font


def pick_truetype(candidates: list[str]) -> str | None:
    for c in candidates:
        if Path(c).is_file():
            return c
    return None


def make_og_cards(source: Path, books_meta: dict, assets: Path) -> None:
    # The source TTF is easier for Pillow to read than the subset woff2.
    latin_font = str(source / "01-dentist" / "fonts" / "Nunito-Variable.ttf")
    cjk_font = pick_truetype(
        [
            "/System/Library/Fonts/Hiragino Sans GB.ttc",
            "/System/Library/Fonts/STHeiti Medium.ttc",
            "/System/Library/Fonts/Supplemental/Arial Unicode.ttf",
        ]
    )
    bg_path = source / "assets" / "channel" / "banner-base.jpg"
    with Image.open(bg_path) as im:
        bg = ImageOps.fit(im.convert("RGB"), (1200, 630), method=Image.Resampling.LANCZOS, centering=(0.5, 0.5))
    (assets / "brand").mkdir(parents=True, exist_ok=True)
    for lang in LANGS:
        series = books_meta["books"][0]["editions"][lang]["series"]
        tagline = OG_TAGLINES[lang]
        card = bg.copy()
        draw = ImageDraw.Draw(card)
        is_cjk = lang in ("zh", "ja")
        font_path = cjk_font if (is_cjk and cjk_font) else latin_font
        if is_cjk and not cjk_font:
            font_path = latin_font
        # Fit the series name inside the quiet left field of the art.
        max_w = 500
        size = 82
        while size > 40:
            f = load_font(font_path, size, None if is_cjk else 850)
            if draw.textlength(series, font=f) <= max_w:
                break
            size -= 4
        f_title = load_font(font_path, size, None if is_cjk else 850)
        f_tag = load_font(font_path, 27, None if is_cjk else 650)
        draw.text((78, 240), series, font=f_title, fill="#1f4a3d", anchor="ls")
        draw.text((82, 302), tagline, font=f_tag, fill="#3d5d52", anchor="ls")
        out = assets / "brand" / f"og-{lang}.jpg"
        card.save(out, "JPEG", quality=86, optimize=True, progressive=True)


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--source", type=Path, default=DEFAULT_SOURCE, help="path to the children-books repository")
    parser.add_argument("--json-only", action="store_true", help="only rewrite tools/books.json")
    args = parser.parse_args()
    source = args.source.resolve()
    if not source.is_dir():
        sys.exit(f"children-books folder not found: {source}")
    meta = build_books_json(source)
    (TOOLS_DIR / "books.json").write_text(json.dumps(meta, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(f"wrote {TOOLS_DIR / 'books.json'}: {len(meta['books'])} books x {len(LANGS)} languages")
    if not args.json_only:
        prepare_images(source, meta)
        print("updated covers, hero art, previews, brand icons and font")


if __name__ == "__main__":
    main()
