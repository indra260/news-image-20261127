#!/usr/bin/env python3
"""THE WORLD TODAY - one page of world news for Friday, 27 November 2026.

A pure-stdlib Python program. It draws a one-page newspaper front page,
pixel by pixel, from a small bitmap font atlas (fontdata.bin, generated at
build time from the Liberation fonts) and writes /output/entry.png.

Deterministic: no clock, no randomness, no network, no environment input
other than MAKEFUN_OUTPUT_DIR. Two runs produce byte-identical PNGs.

Layout (1024 x 1024, newspaper front page):
  masthead + date bar, lead story (Kuwait), two-column row (US storm, Gaza),
  three-column row (Britain, France, Spain), bottom row (Geneva chess with a
  small board, "Also today" briefs), source footer.
"""
import os
import struct
import sys
import zlib

# The grader runs `python3 -P -s`, which drops the script's folder from
# sys.path. Resolve our own folder first so anything we load from beside
# this file (the font atlas) is found no matter how we are invoked.
SCRIPT_DIR = os.path.dirname(os.path.abspath(__file__))
if SCRIPT_DIR not in sys.path:
    sys.path.insert(0, SCRIPT_DIR)

WIDTH = 1024
HEIGHT = 1024

PAPER = (246, 241, 227)
INK = (20, 18, 16)
RED = (163, 22, 33)
DARK_SQUARE = (46, 44, 38)
SOFT = (112, 107, 96)

MARGIN = 36
RIGHT = WIDTH - MARGIN


# ---------------------------------------------------------------- font atlas
class Font:
    """One bitmap font from the NFNT atlas."""

    def __init__(self, name, size, glyphs):
        self.name = name
        self.size = size
        self.glyphs = glyphs  # codepoint -> (w, h, xoff, yoff, adv, bits)

    def glyph(self, char):
        code = ord(char)
        if code in self.glyphs:
            return self.glyphs[code]
        return self.glyphs[ord("?")]

    def text_width(self, text, tracking=0):
        total = 0
        for i, char in enumerate(text):
            total += self.glyph(char)[4]
            if tracking and i < len(text) - 1:
                total += tracking
        return total


def load_fonts(path):
    with open(path, "rb") as handle:
        data = handle.read()
    if data[:4] != b"NFNT":
        raise ValueError("fontdata.bin: bad magic")
    _version, count = struct.unpack_from(">HH", data, 4)
    offset = 8
    fonts = {}
    for _ in range(count):
        name_len = data[offset]
        offset += 1
        name = data[offset:offset + name_len].decode("ascii")
        offset += name_len
        size, glyph_count = struct.unpack_from(">HH", data, offset)
        offset += 4
        glyphs = {}
        for _ in range(glyph_count):
            code, w, h, xoff, yoff, adv = struct.unpack_from(
                ">IBBbbB", data, offset)
            offset += 9
            stride = (w + 7) // 8
            bits = data[offset:offset + stride * h]
            offset += stride * h
            glyphs[code] = (w, h, xoff, yoff, adv, bits)
        fonts[name] = Font(name, size, glyphs)
    return fonts


# ------------------------------------------------------------------- canvas
class Page:
    def __init__(self, width, height, background):
        self.width = width
        self.height = height
        self.pixels = bytearray(background * (width * height))

    def _put(self, x, y, color):
        if 0 <= x < self.width and 0 <= y < self.height:
            base = (y * self.width + x) * 3
            self.pixels[base:base + 3] = bytes(color)

    def rect(self, x, y, w, h, color):
        for yy in range(y, y + h):
            for xx in range(x, x + w):
                self._put(xx, yy, color)

    def hline(self, x0, x1, y, color, thick=1):
        self.rect(x0, y, x1 - x0, thick, color)

    def vline(self, x, y0, y1, color, thick=1):
        self.rect(x, y0, thick, y1 - y0, color)

    def draw_glyph(self, font, char, pen_x, baseline, color):
        w, h, xoff, yoff, adv, bits = font.glyph(char)
        if w == 0 or h == 0:
            return adv
        stride = (w + 7) // 8
        for row in range(h):
            for col in range(w):
                byte = bits[row * stride + col // 8]
                if byte & (0x80 >> (col % 8)):
                    self._put(pen_x + xoff + col, baseline + yoff + row,
                              color)
        return adv

    def draw_text(self, font, text, x, baseline, color, tracking=0):
        pen = x
        for i, char in enumerate(text):
            pen += self.draw_glyph(font, char, pen, baseline, color)
            if tracking and i < len(text) - 1:
                pen += tracking
        return pen

    def draw_centered(self, font, text, center_x, baseline, color,
                       tracking=0):
        width = font.text_width(text, tracking)
        self.draw_text(font, text, center_x - width // 2, baseline, color,
                       tracking)

    def wrap(self, font, text, width, tracking=0):
        """Greedy word wrap; returns a list of lines that fit `width`."""
        lines = []
        for paragraph in text.split("\n"):
            words = paragraph.split(" ")
            line = ""
            for word in words:
                trial = word if not line else line + " " + word
                if font.text_width(trial, tracking) <= width or not line:
                    line = trial
                else:
                    lines.append(line)
                    line = word
            if line:
                lines.append(line)
        return lines

    def draw_block(self, font, text, x, baseline, width, color,
                   line_height, tracking=0):
        """Draw wrapped text; returns the baseline of the last line."""
        y = baseline
        for line in self.wrap(font, text, width, tracking):
            self.draw_text(font, line, x, y, color, tracking)
            y += line_height
        return y - line_height

    def draw_brief(self, label_font, body_font, label, text, x, baseline,
                   width, color, line_height):
        """A brief: bold label on the first line, body text flowing after it.

        Returns the baseline of the last line drawn.
        """
        gap = 6
        label_width = label_font.text_width(label)
        first_width = width - label_width - gap
        lines = []
        words = text.split(" ")
        line = ""
        capacity = first_width
        for word in words:
            trial = word if not line else line + " " + word
            if body_font.text_width(trial) <= capacity or not line:
                line = trial
            else:
                lines.append(line)
                line = word
                capacity = width
        if line:
            lines.append(line)
        y = baseline
        self.draw_text(label_font, label, x, y, color)
        for i, line in enumerate(lines):
            lx = x + label_width + gap if i == 0 else x
            self.draw_text(body_font, line, lx, y, color)
            y += line_height
        return y - line_height


# ---------------------------------------------------------------------- png
def write_png(path, page):
    raw = bytearray()
    stride = page.width * 3
    for y in range(page.height):
        raw.append(0)  # filter: none
        raw += page.pixels[y * stride:(y + 1) * stride]
    compressed = zlib.compress(bytes(raw), 9)

    def chunk(tag, payload):
        out = struct.pack(">I", len(payload)) + tag + payload
        return out + struct.pack(">I", zlib.crc32(tag + payload) & 0xFFFFFFFF)

    header = struct.pack(">IIBBBBB", page.width, page.height, 8, 2, 0, 0, 0)
    png = (b"\x89PNG\r\n\x1a\n"
           + chunk(b"IHDR", header)
           + chunk(b"IDAT", compressed)
           + chunk(b"IEND", b""))
    with open(path, "wb") as handle:
        handle.write(png)
    return len(png)


# ------------------------------------------------------------------ content
LEAD_KICKER = "THE GULF \u2014 KUWAIT"
LEAD_HEADLINE = ("DRONE STRIKE IN KUWAIT KILLS TWO ITALIANS;\n"
                 "IRAN BLAMED, TEHRAN DENIES")
LEAD_BODY = ("Two Italian technicians were killed when drones struck a "
             "Kuwaiti air-defence site where they were servicing radar "
             "antennas for the defence firm Rheinmetall Italia. Italy and "
             "Kuwait blamed Iran; Tehran denied any role and called the "
             "attack a possible false flag. Two other people were wounded.")

US_KICKER = "WEATHER \u2014 UNITED STATES"
US_HEADLINE = "STORM WRECKS THANKSGIVING;\nPARADE PUT OFF"
US_BODY = ("A powerful coastal storm left more than 900,000 homes and "
           "businesses without power and cancelled more than 400 flights. "
           "New York postponed the Macy\u2019s Thanksgiving Day Parade "
           "\u2014 a first in its 100-year history \u2014 to Saturday.")

GAZA_KICKER = "MIDDLE EAST \u2014 GAZA"
GAZA_HEADLINE = "ISRAELI STRIKES KILL NINE\nIN GAZA ON THIRD NIGHT"
GAZA_BODY = ("Israeli strikes killed at least nine Palestinians overnight, "
             "including Hamas deputy education minister Khaled Abu Nada and "
             "his wife in Deir al-Balah. It was the third straight night of "
             "attacks despite the year-old ceasefire.")

BRITAIN_KICKER = "BRITAIN \u2014 LONDON"
BRITAIN_HEADLINE = "NET MIGRATION FALLS\nTO LOWEST SINCE 1997"
BRITAIN_BODY = ("Net migration fell to 77,000 in the year to June 2026, the "
                "lowest outside the pandemic since 1997, the statistics "
                "office said. Arrivals fell to 738,000; 661,000 left.")

FRANCE_KICKER = "FRANCE \u2014 PARIS"
FRANCE_HEADLINE = "DEPARDIEU TO STAND\nTRIAL FOR ALLEGED RAPE"
FRANCE_BODY = ("A Paris appeals court ruled the 77-year-old star must face "
               "trial over the alleged rape of actress Charlotte Arnould in "
               "2018, which he denies. If convicted, he faces 15 to 20 "
               "years in prison.")

SPAIN_KICKER = "SPAIN \u2014 IBIZA"
SPAIN_HEADLINE = "TANKER CAPSIZES OFF\nIBIZA; ONE CREW MEMBER DIES"
SPAIN_BODY = ("A tanker carrying 7,000 tonnes of diesel capsized off Ibiza "
              "in the early hours of Thursday. All 17 crew were rescued, "
              "but one later died in hospital; Spain is assessing the "
              "pollution risk.")

CHESS_KICKER = "SPORT \u2014 GENEVA"
CHESS_HEADLINE = "GUKESH AND SINDAROV\nDRAW AGAIN IN GENEVA"
CHESS_BODY = ("Game 3 of the World Chess Championship ended in a 60-move "
              "draw, the third in a row, leaving the match level at "
              "1.5\u20131.5. Gukesh played a rare Berlin Defence line.")

# A mid-game position, white (capitals) at the bottom.
BOARD = [
    "r.bqk.nr",
    "ppp.pp.p",
    "..n.....",
    "...p....",
    "...P....",
    "..N.....",
    "PPP.PPPP",
    "R.BQKBNR",
]

BRIEFS = [
    ("EUROPE \u2014 ",
     "Leaders in Brussels argued over the budget and Ukraine funding; "
     "Italy says a deal is still far off."),
    ("SOUTH KOREA \u2014 ",
     "The central bank raised rates to 3.25%, citing booming AI-chip "
     "exports."),
    ("THAILAND \u2014 ",
     "A blast at a Bangkok oil refinery set it ablaze and injured nine "
     "people, three critically."),
    ("UNITED STATES \u2014 ",
     "Trump sought a probe into \u201cfake\u201d GDP figures after growth "
     "was revised up to 4.3%."),
]

FOOTER = ("Compiled from reports by Reuters \u2022 BBC \u2022 CNN \u2022 "
          "The Times \u2022 AP \u2022 Chess.com \u2022 USA TODAY \u2022 WSJ")


# -------------------------------------------------------------------- layout
def draw_chessboard(page, font, x, y, cell=12):
    size = cell * 8
    page.rect(x - 2, y - 2, size + 4, size + 4, INK)
    for row in range(8):
        for col in range(8):
            dark = (row + col) % 2 == 1
            colour = DARK_SQUARE if dark else PAPER
            page.rect(x + col * cell, y + row * cell, cell, cell, colour)
            piece = BOARD[row][col]
            if piece != ".":
                letter_colour = PAPER if dark else INK
                glyph = font.glyph(piece)
                px = x + col * cell + (cell - glyph[0]) // 2 - glyph[2]
                baseline = y + row * cell + cell - 2
                page.draw_text(font, piece, px, baseline, letter_colour)


def build():
    fonts = load_fonts(os.path.join(SCRIPT_DIR, "fontdata.bin"))
    mast = fonts["mast"]
    h1 = fonts["h1"]
    h2 = fonts["h2"]
    h3 = fonts["h3"]
    body = fonts["body"]
    small = fonts["small"]
    smallb = fonts["smallb"]
    kick = fonts["kick"]
    date = fonts["date"]
    foot = fonts["foot"]
    chess = fonts["chess"]

    page = Page(WIDTH, HEIGHT, PAPER)

    # ---- top furniture -------------------------------------------------
    page.hline(MARGIN, RIGHT, 24, INK)
    page.draw_centered(kick, "ALL THE DAY\u2019S NEWS \u2014 ON ONE PAGE",
                       WIDTH // 2, 44, INK, tracking=3)
    page.hline(MARGIN, RIGHT, 50, INK, thick=4)
    page.draw_centered(mast, "THE WORLD TODAY", WIDTH // 2, 136, INK)
    page.hline(MARGIN, RIGHT, 146, INK)

    # ---- date bar ------------------------------------------------------
    page.rect(MARGIN, 152, RIGHT - MARGIN, 32, INK)
    page.draw_text(date, "FRIDAY, 27 NOVEMBER 2026", MARGIN + 12, 175, PAPER)
    right_label = "THE DAY IN ONE IMAGE"
    page.draw_text(date, right_label,
                   RIGHT - 12 - date.text_width(right_label), 175, PAPER)

    # ---- lead story ----------------------------------------------------
    # Rows flow from a cursor: each row's height is measured from the lines
    # its text actually wraps to, so a long headline can never spill into
    # the row below it.
    page.draw_text(kick, LEAD_KICKER, MARGIN, 202, RED)
    y = page.draw_block(h1, LEAD_HEADLINE, MARGIN, 240, RIGHT - MARGIN,
                        INK, 42)
    y = page.draw_block(body, LEAD_BODY, MARGIN, y + 28,
                        RIGHT - MARGIN, INK, 22)
    cursor = y + 16
    page.hline(MARGIN, RIGHT, cursor, INK)

    # ---- two-column row: US storm | Gaza -------------------------------
    top = cursor + 16
    mid_x = 506
    right_x = mid_x + 18
    left_w = mid_x - 18 - MARGIN
    right_w = RIGHT - right_x
    page.draw_text(kick, US_KICKER, MARGIN, top, RED)
    page.draw_text(kick, GAZA_KICKER, right_x, top, RED)
    y1 = page.draw_block(h2, US_HEADLINE, MARGIN, top + 34, left_w,
                         INK, 32)
    y1 = page.draw_block(body, US_BODY, MARGIN, y1 + 26, left_w, INK, 22)
    y2 = page.draw_block(h2, GAZA_HEADLINE, right_x, top + 34, right_w,
                         INK, 32)
    y2 = page.draw_block(body, GAZA_BODY, right_x, y2 + 26, right_w,
                         INK, 22)
    row_bottom = max(y1, y2)
    page.vline(mid_x, top - 12, row_bottom + 6, INK)
    cursor = row_bottom + 14
    page.hline(MARGIN, RIGHT, cursor, INK)

    # ---- three-column row: Britain | France | Spain --------------------
    top = cursor + 16
    div1, div2 = 348, 672
    cols = [
        (MARGIN, div1 - 12 - MARGIN, BRITAIN_KICKER, BRITAIN_HEADLINE,
         BRITAIN_BODY),
        (div1 + 12, div2 - 12 - (div1 + 12), FRANCE_KICKER, FRANCE_HEADLINE,
         FRANCE_BODY),
        (div2 + 12, RIGHT - (div2 + 12), SPAIN_KICKER, SPAIN_HEADLINE,
         SPAIN_BODY),
    ]
    bottoms = []
    for x, w, kicker, headline, text in cols:
        page.draw_text(kick, kicker, x, top, RED)
        y = page.draw_block(h3, headline, x, top + 28, w, INK, 26)
        y = page.draw_block(small, text, x, y + 22, w, INK, 20)
        bottoms.append(y)
    row_bottom = max(bottoms)
    page.vline(div1, top - 12, row_bottom + 6, INK)
    page.vline(div2, top - 12, row_bottom + 6, INK)
    cursor = row_bottom + 14
    page.hline(MARGIN, RIGHT, cursor, INK)

    # ---- bottom row: chess | also today --------------------------------
    top = cursor + 16
    board_cell = 12
    board_size = board_cell * 8
    board_x = 392
    board_y = top - 6
    chess_text_w = board_x - 12 - MARGIN
    page.draw_text(kick, CHESS_KICKER, MARGIN, top, RED)
    y = page.draw_block(h3, CHESS_HEADLINE, MARGIN, top + 28,
                        chess_text_w, INK, 26)
    y = page.draw_block(small, CHESS_BODY, MARGIN, y + 22, chess_text_w,
                        INK, 20)
    chess_bottom = y
    draw_chessboard(page, chess, board_x, board_y, cell=board_cell)

    page.draw_text(kick, "ALSO TODAY", right_x, top, RED)
    y = top + 24
    for label, text in BRIEFS:
        # draw_brief returns the LAST baseline drawn, so advance a full
        # line height plus the gap before the next brief starts.
        y = page.draw_brief(smallb, small, label, text, right_x, y,
                            right_w, INK, 19)
        y += 19 + 4
    briefs_bottom = y - 19 - 4
    row_bottom = max(chess_bottom, briefs_bottom, board_y + board_size)
    page.vline(mid_x, top - 12, row_bottom + 6, INK)
    cursor = row_bottom + 14
    page.hline(MARGIN, RIGHT, cursor, INK)

    # ---- footer ---------------------------------------------------------
    page.draw_centered(foot, FOOTER, WIDTH // 2, cursor + 14, SOFT)
    return page, cursor + 14


def main():
    out_dir = os.environ.get("MAKEFUN_OUTPUT_DIR") or "/output"
    os.makedirs(out_dir, exist_ok=True)
    page, last_y = build()
    out_path = os.path.join(out_dir, "entry.png")
    size = write_png(out_path, page)
    print(f"wrote {out_path}: {size} bytes, "
          f"{page.width}x{page.height}, last baseline y={last_y}")


if __name__ == "__main__":
    main()
