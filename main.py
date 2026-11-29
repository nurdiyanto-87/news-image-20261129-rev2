#!/usr/bin/env python3
"""news-image-20261129 rev2: "Ballot Sunday" -- sum up Sunday 29 November 2026.

A newspaper front page drawn as a 1024x1024 PNG using only the Python
standard library: a hand-written PNG encoder (zlib + struct chunks) and a
hand-written 5x7 bitmap font. Fully deterministic: no network, no random
numbers, no timestamps. Two runs produce byte-identical output.

Revision of the morning entry ("Patient Forge"): that image showed three
stories from Saturday 28 November (Kunar, the Los Angeles quake, the Taiwan
vote). This revision shows only stories that happen on Sunday 29 November
2026 itself, verified this morning against live reporting:

  1. SPAIN VOTES -- snap general election, polls 09:00-20:00 CET, 38.7m
     voters, 350 Congress seats, 176 for a majority. Final polls put
     Feijoo's PP ahead of Sanchez's PSOE, Vox third. (Newsquawk primer,
     Al Jazeera explainer, Clash Report, The Daily Context)
  2. DAVIS CUP FINAL -- Italy v Spain, 15:00 CET in Bologna. Spain beat
     Great Britain 2-0 on Saturday (Jodar 6-2, 7-5 v Norrie; Alcaraz
     6-2, 6-1 v Fery). Holders Italy chase a fourth straight title;
     it is captain David Ferrer's last tie. (Reuters)
  3. QATAR GRAND PRIX -- 57-lap race, 19:00 local in Lusail, round 22
     of 23. George Russell on pole, 0.128s clear of team-mate Kimi
     Antonelli; Lando Norris third. Antonelli leads the drivers'
     standings into the penultimate round. (Formula1.com, F1 Weekend)
"""

import math
import os
import struct
import sys
import zlib

WIDTH = 1024
HEIGHT = 1024

# ---------------------------------------------------------------- palette
PAPER = (247, 243, 232)   # warm newsprint
INK = (18, 18, 18)        # near-black text
RED = (178, 34, 34)       # masthead rule / accents
NAVY = (24, 52, 96)
TEAL = (14, 94, 88)
GOLD = (176, 124, 22)
BALL = (196, 205, 40)     # tennis-ball yellow-green
GREY = (102, 102, 102)
LIGHT = (238, 232, 216)   # panel fill
WHITE = (255, 255, 255)

# ------------------------------------------------------- 5x7 bitmap font
# Each glyph is 7 rows; each row is a 5-bit value, bit 4 = leftmost pixel.
# Standard 5x7 letterforms, typed by hand for this entry.
GLYPHS = {
    "A": (0x0E, 0x11, 0x11, 0x1F, 0x11, 0x11, 0x11),
    "B": (0x1E, 0x11, 0x11, 0x1E, 0x11, 0x11, 0x1E),
    "C": (0x0E, 0x11, 0x10, 0x10, 0x10, 0x11, 0x0E),
    "D": (0x1E, 0x11, 0x11, 0x11, 0x11, 0x11, 0x1E),
    "E": (0x1F, 0x10, 0x10, 0x1E, 0x10, 0x10, 0x1F),
    "F": (0x1F, 0x10, 0x10, 0x1E, 0x10, 0x10, 0x10),
    "G": (0x0E, 0x11, 0x10, 0x17, 0x11, 0x11, 0x0F),
    "H": (0x11, 0x11, 0x11, 0x1F, 0x11, 0x11, 0x11),
    "I": (0x0E, 0x04, 0x04, 0x04, 0x04, 0x04, 0x0E),
    "J": (0x07, 0x02, 0x02, 0x02, 0x02, 0x12, 0x0C),
    "K": (0x11, 0x12, 0x14, 0x18, 0x14, 0x12, 0x11),
    "L": (0x10, 0x10, 0x10, 0x10, 0x10, 0x10, 0x1F),
    "M": (0x11, 0x1B, 0x15, 0x15, 0x11, 0x11, 0x11),
    "N": (0x11, 0x19, 0x15, 0x13, 0x11, 0x11, 0x11),
    "O": (0x0E, 0x11, 0x11, 0x11, 0x11, 0x11, 0x0E),
    "P": (0x1E, 0x11, 0x11, 0x1E, 0x10, 0x10, 0x10),
    "Q": (0x0E, 0x11, 0x11, 0x11, 0x15, 0x12, 0x0D),
    "R": (0x1E, 0x11, 0x11, 0x1E, 0x14, 0x12, 0x11),
    "S": (0x0F, 0x10, 0x10, 0x0E, 0x01, 0x01, 0x1E),
    "T": (0x1F, 0x04, 0x04, 0x04, 0x04, 0x04, 0x04),
    "U": (0x11, 0x11, 0x11, 0x11, 0x11, 0x11, 0x0E),
    "V": (0x11, 0x11, 0x11, 0x11, 0x11, 0x0A, 0x04),
    "W": (0x11, 0x11, 0x11, 0x15, 0x15, 0x1B, 0x11),
    "X": (0x11, 0x11, 0x0A, 0x04, 0x0A, 0x11, 0x11),
    "Y": (0x11, 0x11, 0x0A, 0x04, 0x04, 0x04, 0x04),
    "Z": (0x1F, 0x01, 0x02, 0x04, 0x08, 0x10, 0x1F),
    "0": (0x0E, 0x11, 0x13, 0x15, 0x19, 0x11, 0x0E),
    "1": (0x04, 0x0C, 0x04, 0x04, 0x04, 0x04, 0x0E),
    "2": (0x0E, 0x11, 0x01, 0x06, 0x08, 0x10, 0x1F),
    "3": (0x1F, 0x02, 0x04, 0x02, 0x01, 0x11, 0x0E),
    "4": (0x02, 0x06, 0x0A, 0x12, 0x1F, 0x02, 0x02),
    "5": (0x1F, 0x10, 0x1E, 0x01, 0x01, 0x11, 0x0E),
    "6": (0x06, 0x08, 0x10, 0x1E, 0x11, 0x11, 0x0E),
    "7": (0x1F, 0x01, 0x02, 0x04, 0x08, 0x08, 0x08),
    "8": (0x0E, 0x11, 0x11, 0x0E, 0x11, 0x11, 0x0E),
    "9": (0x0E, 0x11, 0x11, 0x0F, 0x01, 0x02, 0x0C),
    " ": (0x00, 0x00, 0x00, 0x00, 0x00, 0x00, 0x00),
    ".": (0x00, 0x00, 0x00, 0x00, 0x00, 0x0C, 0x0C),
    ",": (0x00, 0x00, 0x00, 0x00, 0x0C, 0x04, 0x08),
    ":": (0x00, 0x0C, 0x0C, 0x00, 0x0C, 0x0C, 0x00),
    ";": (0x00, 0x0C, 0x0C, 0x00, 0x0C, 0x04, 0x08),
    "!": (0x04, 0x04, 0x04, 0x04, 0x04, 0x00, 0x04),
    "?": (0x0E, 0x11, 0x01, 0x02, 0x04, 0x00, 0x04),
    "-": (0x00, 0x00, 0x00, 0x0E, 0x00, 0x00, 0x00),
    "(": (0x02, 0x04, 0x08, 0x08, 0x08, 0x04, 0x02),
    ")": (0x08, 0x04, 0x02, 0x02, 0x02, 0x04, 0x08),
    "/": (0x01, 0x01, 0x02, 0x04, 0x08, 0x10, 0x10),
    "&": (0x0C, 0x12, 0x14, 0x08, 0x15, 0x12, 0x0D),
    "%": (0x19, 0x19, 0x02, 0x04, 0x08, 0x13, 0x13),
    "+": (0x00, 0x04, 0x04, 0x1F, 0x04, 0x04, 0x00),
    "=": (0x00, 0x00, 0x1F, 0x00, 0x1F, 0x00, 0x00),
    "*": (0x00, 0x04, 0x15, 0x0E, 0x15, 0x04, 0x00),
    "'": (0x04, 0x04, 0x08, 0x00, 0x00, 0x00, 0x00),
    "—": (0x00, 0x00, 0x00, 0x1F, 0x00, 0x00, 0x00),
}


class Canvas:
    """An RGB pixel buffer with simple drawing helpers."""

    def __init__(self, width, height, colour):
        self.width = width
        self.height = height
        self.pixels = bytearray(width * height * 3)
        r, g, b = colour
        for i in range(0, len(self.pixels), 3):
            self.pixels[i] = r
            self.pixels[i + 1] = g
            self.pixels[i + 2] = b

    def set_pixel(self, x, y, colour):
        if 0 <= x < self.width and 0 <= y < self.height:
            i = (y * self.width + x) * 3
            self.pixels[i] = colour[0]
            self.pixels[i + 1] = colour[1]
            self.pixels[i + 2] = colour[2]

    def rect(self, x, y, w, h, colour):
        for yy in range(y, y + h):
            for xx in range(x, x + w):
                self.set_pixel(xx, yy, colour)

    def border(self, x, y, w, h, colour, thickness=2):
        self.rect(x, y, w, thickness, colour)
        self.rect(x, y + h - thickness, w, thickness, colour)
        self.rect(x, y, thickness, h, colour)
        self.rect(x + w - thickness, y, thickness, h, colour)

    def line(self, x0, y0, x1, y1, colour, thickness=1):
        """Bresenham line, square brush of `thickness` pixels."""
        dx = abs(x1 - x0)
        dy = -abs(y1 - y0)
        sx = 1 if x0 < x1 else -1
        sy = 1 if y0 < y1 else -1
        err = dx + dy
        x, y = x0, y0
        half = thickness // 2
        while True:
            for oy in range(-half, half + 1):
                for ox in range(-half, half + 1):
                    self.set_pixel(x + ox, y + oy, colour)
            if x == x1 and y == y1:
                break
            e2 = 2 * err
            if e2 >= dy:
                err += dy
                x += sx
            if e2 <= dx:
                err += dx
                y += sy

    def disc(self, cx, cy, r, colour):
        """Filled circle."""
        for yy in range(cy - r, cy + r + 1):
            half = int(math.sqrt(max(0, r * r - (yy - cy) ** 2)))
            for xx in range(cx - half, cx + half + 1):
                self.set_pixel(xx, yy, colour)

    def text(self, x, y, s, scale, colour):
        """Draw upper-cased text; unknown chars become blanks."""
        cx = x
        for ch in s.upper():
            glyph = GLYPHS.get(ch, GLYPHS[" "])
            for row in range(7):
                bits = glyph[row]
                for col in range(5):
                    if bits & (1 << (4 - col)):
                        for dy in range(scale):
                            for dx in range(scale):
                                self.set_pixel(cx + col * scale + dx,
                                               y + row * scale + dy, colour)
            cx += 6 * scale
        return cx

    def text_width(self, s, scale):
        return len(s) * 6 * scale - scale

    def centred(self, y, s, scale, colour, x0=0, x1=None):
        if x1 is None:
            x1 = self.width
        w = self.text_width(s, scale)
        self.text(x0 + (x1 - x0 - w) // 2, y, s, scale, colour)

    def wrap(self, s, scale, max_width):
        """Greedy word wrap; returns a list of lines that fit max_width."""
        words = s.split(" ")
        lines = []
        current = ""
        for word in words:
            trial = word if not current else current + " " + word
            if self.text_width(trial, scale) <= max_width:
                current = trial
            else:
                if current:
                    lines.append(current)
                current = word
        if current:
            lines.append(current)
        return lines


# ------------------------------------------------------------------ content
SPAIN_BODY = (
    "38.7 MILLION VOTERS ELECT A NEW CONGRESS TODAY. 350 SEATS ARE AT "
    "STAKE; 176 WIN A MAJORITY. POLLS ARE OPEN 09:00 TO 20:00 CET, AND "
    "THE FIRST RESULTS ARE DUE AFTER 21:00 CET. FINAL POLLS PUT FEIJOO'S "
    "CENTRE-RIGHT PP AHEAD OF SANCHEZ'S PSOE, WITH VOX THIRD. SANCHEZ "
    "CALLED THE SNAP VOTE ON 5 OCTOBER AFTER HIS HOUSING DECREES WERE "
    "VOTED DOWN."
)

DAVIS_BODY = (
    "THE FINAL IS TODAY, 15:00 CET IN BOLOGNA. SPAIN BEAT GREAT BRITAIN "
    "2-0 ON SATURDAY: JODAR BEAT NORRIE 6-2, 7-5, THEN ALCARAZ BEAT "
    "FERY 6-2, 6-1. HOLDERS ITALY CHASE A FOURTH STRAIGHT TITLE. IT IS "
    "CAPTAIN DAVID FERRER'S LAST TIE IN CHARGE. EXPECTED SINGLES: JODAR "
    "V MUSETTI, THEN ALCARAZ V COBOLLI."
)

QATAR_BODY = (
    "THE 57-LAP RACE STARTS AT 19:00 LOCAL IN LUSAIL, ROUND 22 OF 23. "
    "RUSSELL TOOK POLE BY 0.128S FROM TEAM-MATE ANTONELLI; NORRIS IS "
    "THIRD. ANTONELLI LEADS THE DRIVERS' STANDINGS INTO THE PENULTIMATE "
    "ROUND OF THE SEASON. ABU DHABI HOSTS THE SEASON FINALE ON 6 DECEMBER."
)


def draw_ballot_box(cv, x, y):
    """Spanish flag above a ballot box with a ballot going in, x..x+252."""
    # flag: red-yellow-red, 200 x 60
    cv.rect(x + 30, y, 200, 15, RED)
    cv.rect(x + 30, y + 15, 200, 30, (252, 209, 22))
    cv.rect(x + 30, y + 45, 200, 15, RED)
    # ballot paper sliding into the slot
    cv.rect(x + 100, y + 64, 60, 50, WHITE)
    cv.border(x + 100, y + 64, 60, 50, INK, 2)
    # slot, then the box body
    cv.rect(x + 50, y + 114, 160, 8, INK)
    cv.rect(x + 40, y + 122, 180, 134, NAVY)
    cv.border(x + 40, y + 122, 180, 134, INK, 2)
    # white check mark on the box front
    cv.line(x + 70, y + 204, x + 102, y + 236, WHITE, 5)
    cv.line(x + 102, y + 236, x + 180, y + 160, WHITE, 5)
    cv.centred(y + 266, "VOTE TODAY", 2, NAVY, x, x + 252)


def draw_tennis_ball(cv, cx, cy, r):
    """Tennis ball with two white seams."""
    cv.disc(cx, cy, r, BALL)
    cv.disc(cx, cy, r, BALL)
    for side in (-1, 1):
        prev = None
        for deg in range(-55, 56, 5):
            a = math.radians(deg)
            px = cx + side * int(0.62 * r * math.cos(a))
            py = cy + int(0.78 * r * math.sin(a))
            if prev is not None:
                cv.line(prev[0], prev[1], px, py, WHITE, 3)
            prev = (px, py)


def draw_chequered_flag(cv, x, y):
    """Chequered flag on a pole, 64 x 48, waving to the right."""
    cv.line(x, y - 14, x, y + 62, INK, 3)
    sq = 16
    for row in range(3):
        for col in range(4):
            colour = INK if (row + col) % 2 == 0 else WHITE
            cv.rect(x + 3 + col * sq, y + row * sq, sq, sq, colour)
    cv.border(x + 3, y, 4 * sq, 3 * sq, INK, 2)


def draw_half_panel(cv, x, y, w, h, kicker, accent, head1, head2, body,
                    source, art):
    cv.rect(x, y, w, h, LIGHT)
    cv.border(x, y, w, h, INK, 2)
    cv.rect(x + 2, y + 2, w - 4, 8, accent)
    cv.text(x + 14, y + 22, kicker, 2, accent)
    art(cv, x, y)
    cv.text(x + 14, y + 48, head1, 3, INK)
    cv.text(x + 14, y + 72, head2, 3, INK)
    by = y + 108
    for line in cv.wrap(body, 2, w - 28):
        cv.text(x + 14, by, line, 2, INK)
        by += 17
    cv.rect(x + 14, y + h - 32, w - 28, 2, GREY)
    cv.text(x + 14, y + h - 24, "SOURCE: " + source, 2, GREY)


def draw_front_page(cv):
    margin = 24
    inner = WIDTH - 2 * margin  # 976

    # ---------------------------------------------------------- masthead
    mast_y, mast_h = margin, 128
    cv.rect(margin, mast_y, inner, mast_h, INK)
    cv.centred(mast_y + 14, "THE WORLD IN ONE PAGE", 2, (200, 200, 200),
               margin, margin + inner)
    cv.centred(mast_y + 44, "SUNDAY, 29 NOVEMBER 2026", 6, WHITE,
               margin, margin + inner)
    cv.rect(margin, mast_y + mast_h - 6, inner, 6, RED)

    # ---------------------------------------------------------- Spain panel
    px, py, pw, ph = margin, 170, inner, 330
    cv.rect(px, py, pw, ph, LIGHT)
    cv.border(px, py, pw, ph, INK, 2)
    cv.rect(px + 2, py + 2, pw - 4, 8, NAVY)
    cv.text(px + 14, py + 22, "SPAIN - ELECTION DAY", 2, NAVY)
    cv.text(px + 14, py + 48, "SPAIN VOTES IN", 4, INK)
    cv.text(px + 14, py + 78, "SNAP ELECTION", 4, INK)
    by = py + 112
    for line in cv.wrap(SPAIN_BODY, 2, 612):
        cv.text(px + 14, by, line, 2, INK)
        by += 17
    # numbers strip: three stat boxes
    stats = ["38.7M VOTERS", "350 SEATS", "176 TO WIN"]
    for i, stat in enumerate(stats):
        bx = px + 14 + i * 204
        cv.rect(bx, py + 252, 190, 48, WHITE)
        cv.border(bx, py + 252, 190, 48, INK, 2)
        cv.centred(py + 252 + 17, stat, 2, NAVY, bx, bx + 190)
    cv.text(px + 14, py + 310, "SOURCE: NEWSQUAWK - AL JAZEERA", 2, GREY)
    # ballot-box illustration on the right of the panel
    draw_ballot_box(cv, px + 660, py + 36)

    # ---------------------------------------------------------- half panels
    grid_y = py + ph + 14
    col_w = (inner - 16) // 2          # 480
    row_h = 316
    draw_half_panel(cv, margin, grid_y, col_w, row_h,
                    "SPORT - TENNIS", NAVY,
                    "ITALY V SPAIN IN", "DAVIS CUP FINAL",
                    DAVIS_BODY, "REUTERS",
                    lambda c, x, y: draw_tennis_ball(c, x + 412, y + 62, 42))
    draw_half_panel(cv, margin + col_w + 16, grid_y, col_w, row_h,
                    "SPORT - MOTOR RACING", TEAL,
                    "RUSSELL ON POLE FOR", "QATAR GP TONIGHT",
                    QATAR_BODY, "FORMULA1.COM",
                    lambda c, x, y: draw_chequered_flag(c, x + 396, y + 44))

    # ---------------------------------------------------------- footer strip
    foot_y = grid_y + row_h + 14
    foot_h = 108
    cv.rect(margin, foot_y, inner, foot_h, INK)
    cv.text(margin + 14, foot_y + 12, "TODAY, IN ONE LINE", 2,
            (220, 180, 60))
    fy = foot_y + 36
    summary = ("SPAIN VOTES. ITALY FACE SPAIN IN THE DAVIS CUP FINAL. "
               "RUSSELL LEADS THE QATAR GP GRID.")
    for line in cv.wrap(summary, 2, inner - 28):
        cv.text(margin + 14, fy, line, 2, WHITE)
        fy += 17

    # ---------------------------------------------------------- credit line
    credit = "SOURCES: REUTERS - AL JAZEERA - FORMULA1.COM - NEWSQUAWK"
    cv.centred(foot_y + foot_h + 12, credit, 2, GREY,
               margin, margin + inner)


# -------------------------------------------------------------- PNG writer
def _chunk(kind, data):
    out = struct.pack(">I", len(data)) + kind + data
    out += struct.pack(">I", zlib.crc32(kind + data) & 0xFFFFFFFF)
    return out


def write_png(cv, path):
    raw = bytearray()
    stride = WIDTH * 3
    for y in range(HEIGHT):
        raw.append(0)  # filter: none
        start = y * stride
        raw += cv.pixels[start:start + stride]
    png = b"\x89PNG\r\n\x1a\n"
    png += _chunk(b"IHDR", struct.pack(">IIBBBBB", WIDTH, HEIGHT, 8, 2, 0, 0, 0))
    png += _chunk(b"IDAT", zlib.compress(bytes(raw), 9))
    png += _chunk(b"IEND", b"")
    with open(path, "wb") as fh:
        fh.write(png)
    return len(png)


def main():
    out_dir = os.environ.get("MAKEFUN_OUTPUT_DIR", "/output")
    os.makedirs(out_dir, exist_ok=True)
    cv = Canvas(WIDTH, HEIGHT, PAPER)
    draw_front_page(cv)
    path = os.path.join(out_dir, "entry.png")
    size = write_png(cv, path)
    print("wrote %s (%d bytes, %dx%d)" % (path, size, WIDTH, HEIGHT))
    return 0


if __name__ == "__main__":
    sys.exit(main())
