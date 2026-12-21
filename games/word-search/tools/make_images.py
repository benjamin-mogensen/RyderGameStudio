#!/usr/bin/env python3
"""Generate the site artwork procedurally with Pillow.

No external assets: every pixel is drawn here, in the game's palette.
Run from the repository root:  python3 tools/make_images.py
"""

from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

OUT = Path(__file__).resolve().parent.parent / "images"

PAPER = (246, 235, 217)
CREAM = (255, 249, 238)
INK = (31, 58, 77)
INK_SOFT = (74, 100, 114)
TOMATO = (228, 87, 46)
MUSTARD = (242, 177, 52)
LEAF = (76, 159, 112)
SKY = (77, 168, 218)
PLUM = (122, 62, 101)

FONT_DIR = Path("/System/Library/Fonts")


def font(size, weight="demi"):
    """A system font, by role. Falls back through a few known paths."""
    choices = {
        "demi": [FONT_DIR / "Avenir Next.ttc", FONT_DIR / "Helvetica.ttc"],
        "medium": [FONT_DIR / "Avenir Next.ttc", FONT_DIR / "Helvetica.ttc"],
        "regular": [FONT_DIR / "Avenir Next.ttc", FONT_DIR / "Helvetica.ttc"],
    }
    index = {"demi": 2, "medium": 5, "regular": 7}[weight]
    for path in choices[weight]:
        if path.exists():
            return ImageFont.truetype(str(path), size, index=index)
    return ImageFont.load_default(size=size)


def tracked(draw, xy, text, fnt, fill, tracking=0, anchor="ls"):
    """Draw text with a little letter-spacing; returns the end x."""
    x, y = xy
    for ch in text:
        draw.text((x, y), ch, font=fnt, fill=fill, anchor=anchor)
        x += draw.textlength(ch, font=fnt) + tracking
    return x


def rounded(draw, box, radius, fill):
    draw.rounded_rectangle(box, radius=radius, fill=fill)


def make_icon():
    size = 1024
    im = Image.new("RGB", (size, size), INK)
    draw = ImageDraw.Draw(im, "RGBA")

    # A faint field of dots, like a grid waiting to be filled.
    for gy in range(64, size, 64):
        for gx in range(64, size, 64):
            draw.ellipse((gx - 3, gy - 3, gx + 3, gy + 3), fill=(255, 255, 255, 18))

    # 4 x 4 cream letter tiles with a hairline shadow.
    tile, gap = 180, 34
    span = 4 * tile + 3 * gap
    left = (size - span) // 2
    top = (size - span) // 2
    rows = [
        ["W", "O", "R", "D"],
        ["S", "E", "A", "R"],
        ["C", "A", "L", "M"],
        ["P", "I", "N", "E"],
    ]
    big = font(120, "demi")
    for r, letters in enumerate(rows):
        for c, letter in enumerate(letters):
            x = left + c * (tile + gap)
            y = top + r * (tile + gap)
            draw.rounded_rectangle(
                (x + 6, y + 10, x + tile + 6, y + tile + 10),
                radius=30,
                fill=(0, 0, 0, 45),
            )
            draw.rounded_rectangle(
                (x, y, x + tile, y + tile),
                radius=30,
                fill=CREAM,
            )
            draw.text(
                (x + tile / 2, y + tile / 2 + 4),
                letter,
                font=big,
                fill=INK,
                anchor="mm",
            )

    # One tomato marker stroke over the third row, the game's signature gesture.
    stroke_y = top + 2 * (tile + gap) + tile / 2
    x0 = left + 4
    x1 = left + 2 * (tile + gap) + tile - 4
    draw.rounded_rectangle(
        (x0, stroke_y - 58, x1, stroke_y + 58),
        radius=58,
        fill=TOMATO,
    )

    # Re-draw the three letters under the stroke so they stay legible.
    for c in range(3):
        x = left + c * (tile + gap)
        draw.text(
            (x + tile / 2, top + 2 * (tile + gap) + tile / 2 + 4),
            rows[2][c],
            font=big,
            fill=CREAM,
            anchor="mm",
        )

    OUT.mkdir(parents=True, exist_ok=True)
    im.save(OUT / "icon.png", "PNG", optimize=True)


def make_header():
    w, h = 2400, 1000
    im = Image.new("RGB", (w, h), PAPER)
    draw = ImageDraw.Draw(im, "RGBA")

    # Warm paper: two soft washes and a faint dot field.
    draw.ellipse((-500, -700, 1100, 520), fill=(242, 177, 52, 26))
    draw.ellipse((1750, 620, 3100, 1750), fill=(77, 168, 218, 20))
    for gy in range(40, h, 48):
        for gx in range(40, w, 48):
            draw.ellipse((gx, gy, gx + 2, gy + 2), fill=(31, 58, 77, 16))

    # Right-hand 5 x 5 tile field, flush to the trim.
    tile, gap = 146, 20
    grid_x, grid_y = 1500, 95
    rows = [
        ["W", "O", "R", "D", "S"],
        ["E", "A", "R", "T", "H"],
        ["S", "P", "A", "C", "E"],
        ["C", "A", "L", "M", "S"],
        ["P", "I", "N", "E", "S"],
    ]
    letter_font = font(78, "demi")
    for r, letters in enumerate(rows):
        for c, letter in enumerate(letters):
            x = grid_x + c * (tile + gap)
            y = grid_y + r * (tile + gap)
            draw.rounded_rectangle((x, y, x + tile, y + tile), radius=22, fill=CREAM)
            draw.rounded_rectangle(
                (x, y, x + tile, y + tile),
                radius=22,
                outline=(31, 58, 77, 30),
                width=2,
            )
            draw.text(
                (x + tile / 2, y + tile / 2 + 4),
                letter,
                font=letter_font,
                fill=INK,
                anchor="mm",
            )

    # Tomato marker stroke over "CALM", with the letters lifted to cream.
    row_y = grid_y + 3 * (tile + gap)
    band_top, band_bottom = row_y + 28, row_y + tile - 28
    draw.rounded_rectangle(
        (grid_x - 6, band_top, grid_x + 3 * (tile + gap) + tile + 6, band_bottom),
        radius=45,
        fill=TOMATO,
    )
    for c in range(4):
        x = grid_x + c * (tile + gap)
        draw.text(
            (x + tile / 2, row_y + tile / 2 + 4),
            rows[3][c],
            font=letter_font,
            fill=CREAM,
            anchor="mm",
        )

    # Wordmark.
    small = font(38, "demi")
    tracked(draw, (150, 300), "A CALM WORD SEARCH", small, PLUM, tracking=6)

    title_font = font(112, "demi")
    draw.text((142, 445), "Word Search – No Ads!", font=title_font, fill=INK, anchor="ls")

    tag_font = font(42, "regular")
    draw.text(
        (150, 530),
        "Twelve categories. Five board sizes. One quiet desk.",
        font=tag_font,
        fill=INK_SOFT,
        anchor="ls",
    )

    # Palette rule: small dashes of the marker colours.
    for i, colour in enumerate((TOMATO, MUSTARD, LEAF, SKY, PLUM)):
        x = 150 + i * 54
        draw.rounded_rectangle((x, 590, x + 38, 598), radius=4, fill=colour)

    badge_font = font(38, "demi")
    badges = ["No ads", "No accounts", "One-time unlock", "Plays offline"]
    x = 150
    for text in badges:
        width = draw.textlength(text, font=badge_font) + 60
        draw.rounded_rectangle(
            (x, 650, x + width, 724),
            radius=37,
            fill=(255, 249, 238, 215),
            outline=(31, 58, 77, 40),
            width=2,
        )
        draw.text((x + 30, 687), text, font=badge_font, fill=INK, anchor="lm")
        x += width + 16

    im.save(OUT / "header.png", "PNG", optimize=True)


def make_social_card():
    w, h = 1200, 630
    im = Image.new("RGB", (w, h), PAPER)
    draw = ImageDraw.Draw(im, "RGBA")

    draw.ellipse((-300, -380, 600, 420), fill=(242, 177, 52, 26))
    draw.ellipse((880, 400, 1520, 940), fill=(77, 168, 218, 22))

    # Small 3 x 3 tile mark.
    tile, gap = 48, 7
    letters = [["W", "O", "R"], ["D", "S", "E"], ["A", "R", "C"]]
    small = font(30, "demi")
    for r in range(3):
        for c in range(3):
            x = 84 + c * (tile + gap)
            y = 64 + r * (tile + gap)
            ink_tile = (r, c) == (0, 0)
            draw.rounded_rectangle(
                (x, y, x + tile, y + tile), radius=10, fill=INK if ink_tile else CREAM
            )
            draw.text(
                (x + tile / 2, y + tile / 2 + 1),
                letters[r][c],
                font=small,
                fill=CREAM if ink_tile else INK,
                anchor="mm",
            )

    title_font = font(76, "demi")
    draw.text((84, 310), "Word Search", font=title_font, fill=INK, anchor="ls")
    x = 84 + draw.textlength("Word Search", font=title_font)
    draw.text((x, 310), " – ", font=title_font, fill=TOMATO, anchor="ls")
    x += draw.textlength(" – ", font=title_font)
    draw.text((x, 310), "No Ads!", font=title_font, fill=TOMATO, anchor="ls")

    tag_font = font(30, "regular")
    draw.text(
        (84, 372),
        "A calm word search for iPhone, iPad and wide windows.",
        font=tag_font,
        fill=INK_SOFT,
        anchor="ls",
    )

    draw.rounded_rectangle((84, 420, w - 84, 422), radius=1, fill=(31, 58, 77, 34))

    meta_font = font(26, "regular")
    draw.text(
        (84, 482),
        "12 categories · 300 boards · English and Spanish",
        font=meta_font,
        fill=INK_SOFT,
        anchor="ls",
    )
    promise_font = font(26, "demi")
    draw.text(
        (84, 536),
        "No ads · No accounts · No tracking · Plays offline",
        font=promise_font,
        fill=PLUM,
        anchor="ls",
    )

    im.save(OUT / "social-card.png", "PNG", optimize=True)


if __name__ == "__main__":
    make_icon()
    make_header()
    make_social_card()
    for name in ("icon.png", "header.png", "social-card.png"):
        with Image.open(OUT / name) as im:
            print(f"{name}: {im.size[0]}x{im.size[1]} {im.mode}")
